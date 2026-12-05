"""Produits : création, verrouillage d'édition, historique, validation et publication."""
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import select

from ..db import Session
from ..models import Category, Product, ProductRevision, Shop
from ..utils import Conflict, DomainError, NotFound, money, positive_int, utcnow
from . import packages, storage
from .common import audit, emit

LOCK_TTL = timedelta(minutes=10)
MAX_IMAGES = 6
STATUSES = {
    "draft": "Brouillon", "rejected": "Refusé", "published": "Publié", "hidden": "Masqué",
    "disabled": "Désactivé", "archived": "Archivé",
}
EDITABLE_FIELDS = ("name", "sku", "brand", "description", "price", "cost_price", "category_id",
                   "track_stock", "min_order_qty")


def get(product_id, shop_id=None):
    product = Session.get(Product, product_id)
    if not product or (shop_id and product.shop_id != shop_id):
        raise NotFound("Produit introuvable.")
    return product


def _clean(shop, form):
    name = (form.get("name") or "").strip()
    if len(name) < 2:
        raise DomainError("Le nom du produit est obligatoire.")
    price = money(form.get("price"))
    if price < 0:
        raise DomainError("Le prix doit être positif.")
    cost = money(form.get("cost_price") or 0)
    if cost < 0:
        raise DomainError("Le coût d'achat doit être positif.")
    category_id = form.get("category_id") or None
    if category_id:
        cat = Session.get(Category, category_id)
        if not cat or cat.shop_id != shop.id:
            raise DomainError("Catégorie invalide.")
    return {
        "name": name[:160],
        "sku": (form.get("sku") or "").strip()[:60],
        "brand": (form.get("brand") or "").strip()[:80],
        "description": (form.get("description") or "").strip()[:8000],
        "price": price,
        "cost_price": cost,
        "category_id": category_id,
        "track_stock": form.get("track_stock") in ("1", "on", "true", True),
        "min_order_qty": positive_int(form.get("min_order_qty") or 1, "Quantité minimale", 1),
    }


def _save_images(product, files):
    images = list(product.images or [])
    for f in files or []:
        if f and getattr(f, "filename", ""):
            if len(images) >= MAX_IMAGES:
                raise DomainError(f"{MAX_IMAGES} images maximum par produit.")
            images.append(storage.save_upload(f, f"products/{product.shop_id}/{product.id}"))
    product.images = images


def create(shop, user, form, files=None):
    if shop.status == "archived":
        raise DomainError("Boutique archivée : opérations figées.")
    data = _clean(shop, form)
    initial_stock = positive_int(form.get("stock_quantity") or 0, "Stock initial")
    product = Product(shop_id=shop.id, status="draft", **data)
    Session.add(product)
    Session.flush()
    _save_images(product, files)
    Session.add(ProductRevision(product_id=product.id, user_id=user.id, version=1,
                                changes={"created": {k: str(v) for k, v in data.items()}}))
    if initial_stock and product.track_stock:
        from .accounting import adjust_stock
        adjust_stock(shop, user, product, initial_stock, "Stock initial")
    audit(user.id, "product.created", "product", product.id)
    emit("product.created", product_id=product.id, shop_id=shop.id)
    return product


# ------------------------------------------------------------------ verrou d'édition
def acquire_lock(product, user):
    now = utcnow()
    if product.locked_by and product.locked_by != user.id and product.locked_until and product.locked_until > now:
        minutes = max(1, int((product.locked_until - now).total_seconds() // 60))
        raise Conflict(f"Ce produit est en cours de modification par un autre utilisateur (verrou ~{minutes} min).")
    product.locked_by, product.locked_until = user.id, now + LOCK_TTL
    return product


def release_lock(product, user):
    if product.locked_by == user.id:
        product.locked_by, product.locked_until = None, None


def update(shop, user, product, form, files=None):
    """Mise à jour protégée : verrou + contrôle de version (pas d'écrasement silencieux)."""
    if shop.status == "archived":
        raise DomainError("Boutique archivée : opérations figées.")
    expected = form.get("version")
    if expected is None or int(expected) != product.version:
        raise Conflict("Le produit a été modifié entre-temps sur un autre appareil. Rechargez la page pour voir la dernière version.")
    acquire_lock(product, user)
    data = _clean(shop, form)
    changes = {}
    for field in EDITABLE_FIELDS:
        old, new = getattr(product, field), data[field]
        if isinstance(old, Decimal) or isinstance(new, Decimal):
            differs = Decimal(str(old or 0)) != Decimal(str(new or 0))
        else:
            differs = old != new
        if differs:
            changes[field] = {"avant": str(old), "après": str(new)}
            setattr(product, field, new)
    removed = [img for img in (product.images or []) if form.get(f"remove_image_{img}")]
    if removed:
        product.images = [i for i in product.images if i not in removed]
        changes["images_retirées"] = removed
    before = len(product.images or [])
    _save_images(product, files)
    if len(product.images or []) != before:
        changes["images_ajoutées"] = len(product.images) - before
    if changes:
        product.version += 1
        Session.add(ProductRevision(product_id=product.id, user_id=user.id, version=product.version, changes=changes))
        if product.status == "published" and any(k in changes for k in ("name", "description", "price", "images_ajoutées")):
            issues = validate(product)
            if any(i["severity"] == "error" for i in issues):
                product.status = "rejected"
                product.validation = {"issues": issues, "at": utcnow().isoformat(), "engine": "règles"}
        emit("product.updated", product_id=product.id, shop_id=shop.id, version=product.version)
    release_lock(product, user)
    audit(user.id, "product.updated", "product", product.id, fields=list(changes))
    return changes


def revisions(product):
    return Session.scalars(select(ProductRevision).where(ProductRevision.product_id == product.id)
                           .order_by(ProductRevision.version.desc())).all()


# ------------------------------------------------------------------ validation & publication
def validate(product):
    """Contrôles déterministes avant publication. Chaque refus donne une raison claire."""
    issues = []

    def add(code, severity, message):
        issues.append({"code": code, "severity": severity, "message": message})

    if len((product.name or "").strip()) < 3:
        add("NAME", "error", "Le nom du produit est trop court.")
    if Decimal(str(product.price or 0)) <= 0:
        add("PRICE", "error", "Indiquez un prix supérieur à zéro.")
    desc = (product.description or "").strip()
    if len(desc) < 20:
        add("DESCRIPTION", "error", "La description doit contenir au moins 20 caractères pour être publiée.")
    if not product.images:
        add("IMAGE", "error", "Ajoutez au moins une photo du produit.")
    if desc and desc.upper() == desc and len(desc) > 30:
        add("CAPS", "warning", "Évitez d'écrire la description entièrement en majuscules.")
    if product.track_stock and product.stock_quantity <= 0:
        add("STOCK", "warning", "Le stock est épuisé : le produit sera affiché comme indisponible.")
    banned = ("contrefaçon", "replica", "arme", "drogue")
    text = f"{product.name} {desc}".lower()
    if any(word in text for word in banned):
        add("CONTENT", "error", "Le contenu semble enfreindre la politique de publication de Y-Shops.")
    return issues


def publish(shop, user, product):
    if shop.status == "archived":
        raise DomainError("Boutique archivée : opérations figées.")
    if product.status == "disabled":
        raise DomainError("Ce produit a été désactivé par la modération Y-Shops.")
    issues = validate(product)
    product.validation = {"issues": issues, "at": utcnow().isoformat(), "engine": "règles"}
    if any(i["severity"] == "error" for i in issues):
        product.status = "rejected"
        audit(user.id, "product.rejected", "product", product.id)
        return False, issues
    if product.status != "published" or product.quota_hidden:
        packages.check_can_publish(shop.owner_id)
    product.status, product.quota_hidden = "published", False
    product.published_at = product.published_at or utcnow()
    Session.flush()
    packages.enforce(shop.owner_id)
    audit(user.id, "product.published", "product", product.id)
    emit("product.published", product_id=product.id, shop_id=shop.id)
    return True, issues


def set_status(shop, user, product, status):
    if status not in ("hidden", "archived", "draft"):
        raise DomainError("Action invalide.")
    product.status = status
    Session.flush()
    packages.enforce(shop.owner_id)
    audit(user.id, f"product.{status}", "product", product.id)


def moderate(admin, product, action, reason=""):
    if action == "disable":
        product.status = "disabled"
        product.validation = {"issues": [{"code": "MODERATION", "severity": "error",
                                          "message": reason or "Désactivé par la modération."}],
                              "at": utcnow().isoformat(), "engine": "modération"}
    elif action == "restore":
        product.status = "draft"
    else:
        raise DomainError("Action invalide.")
    Session.flush()
    shop = Session.get(Shop, product.shop_id)
    packages.enforce(shop.owner_id)
    from .messaging import notify
    notify(shop.owner_id, "admin", f"Produit « {product.name} » {'désactivé' if action == 'disable' else 'réactivé'} par la modération",
           reason, link=f"/dashboard/boutiques/{shop.id}/produits/{product.id}")
    audit(admin.id, f"product.moderation.{action}", "product", product.id, reason=reason)


def list_for_shop(shop_id, status=None):
    q = select(Product).where(Product.shop_id == shop_id)
    if status:
        q = q.where(Product.status == status)
    return Session.scalars(q.order_by(Product.created_at.desc())).all()


def public_products(shop_id=None, category_id=None, limit=None):
    q = (select(Product).join(Shop, Shop.id == Product.shop_id)
         .where(Product.status == "published", Product.quota_hidden.is_(False),
                Shop.status == "active", Shop.quota_suspended.is_(False)))
    if shop_id:
        q = q.where(Product.shop_id == shop_id)
    if category_id:
        q = q.where(Product.category_id == category_id)
    q = q.order_by(Product.published_at.desc())
    if limit:
        q = q.limit(limit)
    return Session.scalars(q).all()
