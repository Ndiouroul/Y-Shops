"""Boutiques : création, identité visuelle, statut, QR code, personnel et permissions."""
import segno
from sqlalchemy import func, select

from ..db import Session
from ..models import Category, Shop, ShopMember, User
from ..theme import DEFAULT_THEME, clean_theme
from ..utils import DomainError, Forbidden, NotFound, clean_email, clean_phone, slugify, utcnow
from . import packages, storage
from .common import audit, emit

SHOP_KINDS = {"boutique": "Boutique", "fournisseur": "Fournisseur", "grossiste": "Grossiste", "revendeur": "Revendeur"}
STATUSES = {"active": "Active et publique", "hidden": "Temporairement masquée", "disabled": "Désactivée",
            "pending": "En attente de validation", "archived": "Archivée"}
POLICY_FIELDS = {
    "terms": "Conditions générales de vente",
    "delivery": "Conditions de livraison",
    "min_order": "Quantités minimales",
    "refund": "Remboursements",
    "cancellation": "Annulations",
    "returns": "Retours",
    "exclusions": "Exclusions",
}
ROLES = {"owner": "Propriétaire", "manager": "Gérant", "seller": "Vendeur"}


# ------------------------------------------------------------------ permissions
def _member_active():
    """Membre actif et non expiré (rôles temporaires, readme_cons §21)."""
    return (ShopMember.status == "active") & (ShopMember.expires_at.is_(None) | (ShopMember.expires_at > utcnow()))


def role_in(shop, user):
    if not user or not shop:
        return None
    if shop.owner_id == user.id:
        return "owner"
    member = Session.scalar(select(ShopMember).where(ShopMember.shop_id == shop.id, ShopMember.user_id == user.id,
                                                     _member_active()))
    if member:
        return member.role
    return "admin" if user.is_admin else None


def membership(shop, user):
    return Session.scalar(select(ShopMember).where(ShopMember.shop_id == shop.id, ShopMember.user_id == user.id,
                                                   _member_active()))


def require(shop_id, user, *roles):
    """Charge la boutique et vérifie que l'utilisateur a l'un des rôles demandés."""
    shop = Session.get(Shop, shop_id)
    if not shop:
        raise NotFound("Boutique introuvable.")
    role = role_in(shop, user)
    allowed = set(roles or ("owner", "manager", "seller"))
    if role == "admin" and "owner" in allowed:
        return shop, role
    if role not in allowed:
        raise Forbidden("Vous n'avez pas les droits nécessaires sur cette boutique.")
    return shop, role


def shops_for_user(user):
    owned = Session.scalars(select(Shop).where(Shop.owner_id == user.id).order_by(Shop.created_at)).all()
    member_rows = Session.execute(select(Shop, ShopMember.role).join(ShopMember, ShopMember.shop_id == Shop.id)
                                  .where(ShopMember.user_id == user.id, _member_active())).all()
    result = [(s, "owner") for s in owned]
    result += [(s, role) for s, role in member_rows if s.owner_id != user.id]
    return result


# ------------------------------------------------------------------ création / édition
def _unique_slug(name, exclude_id=None):
    base = slugify(name)
    slug, i = base, 2
    while True:
        q = select(Shop.id).where(Shop.slug == slug)
        if exclude_id:
            q = q.where(Shop.id != exclude_id)
        if not Session.scalar(q):
            return slug
        slug, i = f"{base}-{i}", i + 1


def generate_qr(shop, base_url):
    url = f"{base_url.rstrip('/')}/b/{shop.slug}"
    qr = segno.make(url, error="h")
    import io
    buf = io.BytesIO()
    qr.save(buf, kind="svg", scale=8, border=2, dark="#0b1f4d", light="#ffffff", xmldecl=False)
    shop.qr_code = storage.put_bytes(f"shops/{shop.id}/qr-{shop.slug}.svg", buf.getvalue(), "image/svg+xml")
    return shop.qr_code


def _apply_basic_fields(shop, form):
    name = (form.get("name") or "").strip()
    if len(name) < 2:
        raise DomainError("Le nom de la boutique est obligatoire (2 caractères minimum).")
    description = (form.get("description") or "").strip()
    if len(description) < 10:
        raise DomainError("Décrivez votre boutique en quelques mots (10 caractères minimum).")
    kind = form.get("kind") or shop.kind or "boutique"
    if kind not in SHOP_KINDS:
        raise DomainError("Type de boutique invalide.")
    email = (form.get("email") or "").strip()
    shop.name = name[:120]
    shop.kind = kind
    shop.tagline = (form.get("tagline") or "").strip()[:160]
    shop.description = description[:5000]
    from ..socle import senegal
    found = senegal.resolve(form.get("region"), form.get("department"), form.get("commune_code"))
    if not found:
        raise DomainError("Choisissez la région, le département et la commune de la boutique.")
    address = (form.get("address") or "").strip()
    if len(address) < 8:
        raise DomainError("Indiquez l'adresse complète de la boutique (quartier, rue, numéro, repère).")
    shop.region, shop.department, commune_name, shop.commune_code = found
    shop.city = commune_name[:80]
    shop.address = address[:200]
    shop.phone = clean_phone(form.get("phone"))
    shop.whatsapp = clean_phone(form.get("whatsapp"))
    shop.email = clean_email(email) if email else ""


def create_shop(user, form, files, base_url):
    packages.check_can_add_shop(user.id)
    shop = Shop(owner_id=user.id, theme=dict(DEFAULT_THEME), policies={})
    _apply_basic_fields(shop, form)
    shop.slug = _unique_slug(shop.name)
    Session.add(shop)
    Session.flush()
    if files:
        if files.get("logo"):
            shop.logo = storage.save_upload(files["logo"], f"shops/{shop.id}")
        if files.get("cover"):
            shop.cover = storage.save_upload(files["cover"], f"shops/{shop.id}")
    generate_qr(shop, base_url)
    for cat in ("Nouveautés", "Meilleures ventes"):
        Session.add(Category(shop_id=shop.id, name=cat, slug=slugify(cat)))
    audit(user.id, "shop.created", "shop", shop.id, name=shop.name)
    emit("shop.created", shop_id=shop.id, owner_id=user.id)
    from .messaging import notify
    notify(user.id, "commerce", f"Boutique « {shop.name} » créée",
           "Votre QR code est prêt. Personnalisez les couleurs de votre page et ajoutez vos produits.",
           link=f"/dashboard/boutiques/{shop.id}")
    return shop


def update_shop(shop, user, form, files, base_url):
    old_slug = shop.slug
    _apply_basic_fields(shop, form)
    new_slug = slugify(form.get("slug") or shop.slug)
    if new_slug != old_slug:
        shop.slug = _unique_slug(new_slug, exclude_id=shop.id)
        generate_qr(shop, base_url)
    if files:
        if files.get("logo"):
            shop.logo = storage.save_upload(files["logo"], f"shops/{shop.id}")
        if files.get("cover"):
            shop.cover = storage.save_upload(files["cover"], f"shops/{shop.id}")
    if form.get("remove_cover"):
        shop.cover = None
    audit(user.id, "shop.updated", "shop", shop.id)
    return shop


def update_theme(shop, user, form):
    if shop.status == "archived":
        raise DomainError("Une boutique archivée ne peut pas être modifiée.")
    shop.theme = clean_theme(form)
    audit(user.id, "shop.theme_updated", "shop", shop.id, **shop.theme)
    return shop


def update_policies(shop, user, form):
    shop.policies = {key: (form.get(key) or "").strip()[:4000] for key in POLICY_FIELDS}
    audit(user.id, "shop.policies_updated", "shop", shop.id)
    return shop


def set_status(shop, user, status):
    if status not in ("active", "hidden", "disabled"):
        raise DomainError("Statut invalide.")
    if shop.status == "archived":
        raise DomainError("Restaurez d'abord la boutique depuis ses archives.")
    if status in ("active", "hidden") and shop.status == "disabled":
        packages.check_can_add_shop(shop.owner_id)
    shop.status = status
    Session.flush()
    packages.enforce(shop.owner_id)
    audit(user.id, "shop.status", "shop", shop.id, status=status)
    return shop


# ------------------------------------------------------------------ personnel
def _expiry(form):
    """Date de fin facultative d'un rôle (champ « expires_on », AAAA-MM-JJ) : fin de journée, dans le futur."""
    raw = (form.get("expires_on") or "").strip()
    if not raw:
        return None
    from datetime import datetime, time
    try:
        day = datetime.strptime(raw, "%Y-%m-%d").date()
    except ValueError:
        raise DomainError("Date d'expiration invalide.")
    end = datetime.combine(day, time(23, 59, 59))
    if end <= utcnow():
        raise DomainError("La date d'expiration doit être dans le futur.")
    return end


def invite_member(shop, user, form):
    email = clean_email(form.get("email"))
    role = form.get("role")
    if role not in ("manager", "seller"):
        raise DomainError("Rôle invalide.")
    if email == (shop.owner.email if shop.owner else ""):
        raise DomainError("Le propriétaire a déjà tous les droits.")
    existing = Session.scalar(select(ShopMember).where(ShopMember.shop_id == shop.id, ShopMember.invite_email == email))
    target = Session.scalar(select(User).where(func.lower(User.email) == email))
    member = existing or ShopMember(shop_id=shop.id, invite_email=email)
    member.role = role
    member.display_name = (form.get("name") or "").strip()[:120] or (target.display_name if target else email)
    member.can_view_history = bool(form.get("can_view_history"))
    member.expires_at = _expiry(form)
    if target:
        member.user_id, member.status = target.id, "active"
    else:
        member.user_id, member.status = None, "invited"
    if not existing:
        Session.add(member)
    Session.flush()
    from .messaging import notify
    from . import mailer
    if target:
        notify(target.id, "commerce", f"Vous êtes {ROLES[role].lower()} de « {shop.name} »",
               "Cette boutique apparaît maintenant dans votre tableau de bord.", link=f"/dashboard/boutiques/{shop.id}")
    else:
        mailer.send_email(email, f"Invitation à rejoindre {shop.name} sur Y-Shops", "notification",
                          title=f"{shop.name} vous invite en tant que {ROLES[role].lower()}",
                          body="Créez votre compte Y-Shops avec cette adresse email pour accéder à la boutique.",
                          link="/inscription", text="Créez votre compte Y-Shops pour rejoindre la boutique.")
    audit(user.id, "shop.member_invited", "shop", shop.id, email=email, role=role)
    return member


def update_member(shop, user, member_id, form):
    member = Session.get(ShopMember, member_id)
    if not member or member.shop_id != shop.id:
        raise NotFound("Membre introuvable.")
    if form.get("remove"):
        member.status = "removed"
    else:
        if form.get("role") in ("manager", "seller"):
            member.role = form["role"]
        member.can_view_history = bool(form.get("can_view_history"))
        member.expires_at = _expiry(form)
        if member.status == "removed":
            member.status = "active" if member.user_id else "invited"
    audit(user.id, "shop.member_updated", "shop", shop.id, member=member.id, status=member.status)
    return member


def members(shop):
    return Session.scalars(select(ShopMember).where(ShopMember.shop_id == shop.id, ShopMember.status != "removed")
                           .order_by(ShopMember.created_at)).all()


# ------------------------------------------------------------------ catégories
def add_category(shop, name):
    name = (name or "").strip()
    if len(name) < 2:
        raise DomainError("Nom de catégorie trop court.")
    slug = slugify(name, "categorie")
    if Session.scalar(select(Category).where(Category.shop_id == shop.id, Category.slug == slug)):
        raise DomainError("Cette catégorie existe déjà.")
    cat = Category(shop_id=shop.id, name=name[:80], slug=slug)
    Session.add(cat)
    return cat


def categories(shop_id):
    return Session.scalars(select(Category).where(Category.shop_id == shop_id).order_by(Category.name)).all()


def get_by_slug(slug):
    return Session.scalar(select(Shop).where(Shop.slug == slug))


def touch(shop):
    shop.updated_at = utcnow()
