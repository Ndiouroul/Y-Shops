"""Partage contractuel de produits entre boutiques (README §8)."""
from decimal import Decimal

from sqlalchemy import select

from ..db import Session
from ..models import Product, SharedListing, ShareRequest, Shop
from ..utils import DomainError, Forbidden, NotFound, money, utcnow
from . import packages
from .common import audit, emit
from .messaging import notify


def propose(from_shop, user, to_slug, product_ids, conditions, commission_pct):
    target = Session.scalar(select(Shop).where(Shop.slug == (to_slug or "").strip()))
    if not target:
        raise NotFound("Boutique destinataire introuvable (indiquez son identifiant public).")
    if target.id == from_shop.id:
        raise DomainError("Impossible de partager avec la même boutique.")
    if target.status == "archived":
        raise DomainError("La boutique destinataire est archivée.")
    ids = list(dict.fromkeys(product_ids or []))
    if not ids:
        raise DomainError("Sélectionnez au moins un produit.")
    products = Session.scalars(select(Product).where(Product.id.in_(ids), Product.shop_id == from_shop.id)).all()
    if len(products) != len(ids):
        raise DomainError("Produit invalide dans la sélection.")
    if any(p.status != "published" for p in products):
        raise DomainError("Seuls les produits publiés peuvent être partagés.")
    pct = money(commission_pct or 0)
    if pct < 0 or pct > 100:
        raise DomainError("Commission invalide.")
    req = ShareRequest(from_shop_id=from_shop.id, to_shop_id=target.id, product_ids=ids,
                       conditions=(conditions or "").strip()[:4000], commission_pct=pct, created_by=user.id)
    Session.add(req)
    Session.flush()
    notify(target.owner_id, "share", f"Demande de partage de « {from_shop.name} »",
           f"{len(ids)} produit(s) proposé(s). Consultez les conditions avant d'accepter.",
           link=f"/dashboard/boutiques/{target.id}/partages", channels=("inapp", "email"))
    audit(user.id, "share.proposed", "share", req.id, to=target.id, count=len(ids))
    return req


def preview(req):
    """Combien de produits le destinataire peut intégrer (capacité disponible)."""
    cap = packages.capacity(req.to_shop.owner_id)
    admissible = [pid for pid in req.product_ids
                  if (p := Session.get(Product, pid)) and p.status == "published"]
    accepted = admissible[:cap.free_products]
    return {"free": cap.free_products, "admissible": admissible, "accepted": accepted,
            "refused": [pid for pid in req.product_ids if pid not in accepted]}


def decide(req, user, accept):
    if req.status != "pending":
        raise DomainError("Cette demande a déjà été traitée.")
    if req.to_shop.owner_id != user.id:
        raise Forbidden("Seul le propriétaire de la boutique destinataire peut décider.")
    req.decided_by, req.decided_at = user.id, utcnow()
    if not accept:
        req.status = "rejected"
        notify(req.from_shop.owner_id, "share", f"Partage refusé par « {req.to_shop.name} »", "",
               link=f"/dashboard/boutiques/{req.from_shop_id}/partages")
        audit(user.id, "share.rejected", "share", req.id)
        return req
    plan = preview(req)
    if not plan["accepted"]:
        raise DomainError("Aucune capacité disponible : augmentez votre package pour intégrer ces produits.")
    for pid in plan["accepted"]:
        Session.add(SharedListing(share_id=req.id, product_id=pid, shop_id=req.to_shop_id))
    req.status, req.accepted_product_ids, req.activated_at = "accepted", plan["accepted"], utcnow()
    Session.flush()
    packages.enforce(req.to_shop.owner_id)
    notify(req.from_shop.owner_id, "share", f"Partage accepté par « {req.to_shop.name} »",
           f"{len(plan['accepted'])} produit(s) intégré(s)" + (f", {len(plan['refused'])} non intégré(s) faute de capacité." if plan["refused"] else "."),
           link=f"/dashboard/boutiques/{req.from_shop_id}/partages")
    emit("product.shared", share_id=req.id, from_shop=req.from_shop_id, to_shop=req.to_shop_id, count=len(plan["accepted"]))
    audit(user.id, "share.accepted", "share", req.id, accepted=len(plan["accepted"]))
    return req


def end(req, user):
    if user.id not in (req.from_shop.owner_id, req.to_shop.owner_id):
        raise Forbidden("Accès refusé.")
    if req.status != "accepted":
        raise DomainError("Seul un partage actif peut être terminé.")
    req.status, req.ended_at = "ended", utcnow()
    for listing in Session.scalars(select(SharedListing).where(SharedListing.share_id == req.id, SharedListing.active.is_(True))):
        listing.active, listing.ended_at = False, utcnow()
    Session.flush()
    packages.enforce(req.to_shop.owner_id)
    other = req.to_shop.owner_id if user.id == req.from_shop.owner_id else req.from_shop.owner_id
    notify(other, "share", "Partage de produits terminé", f"{req.from_shop.name} → {req.to_shop.name}")
    audit(user.id, "share.ended", "share", req.id)
    return req


def for_shop(shop_id):
    return Session.scalars(select(ShareRequest).where((ShareRequest.from_shop_id == shop_id) | (ShareRequest.to_shop_id == shop_id))
                           .order_by(ShareRequest.created_at.desc())).all()


def shared_into(shop_id):
    """Produits partagés visibles dans la boutique destinataire."""
    rows = Session.scalars(select(SharedListing).where(SharedListing.shop_id == shop_id, SharedListing.active.is_(True),
                                                       SharedListing.quota_hidden.is_(False))).all()
    return [r.product for r in rows if r.product and r.product.is_public and r.product.shop.is_public]


def price_with_commission(req, price):
    return (Decimal(price) * (1 + Decimal(req.commission_pct) / 100)).quantize(Decimal("1"))
