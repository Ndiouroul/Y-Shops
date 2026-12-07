"""Demandes de commande des clients sur les pages publiques des boutiques."""
from decimal import Decimal

from sqlalchemy import select

from ..db import Session
from ..models import Order, Product, SharedListing, ShopMember
from ..utils import DomainError, NotFound, clean_email, clean_phone, positive_int, token, utcnow
from . import accounting
from .common import audit, emit
from .messaging import notify

STATUSES = {"new": "Nouvelle", "confirmed": "Confirmée", "completed": "Terminée", "rejected": "Refusée", "cancelled": "Annulée"}


def _product_available_in(shop, product_id):
    product = Session.get(Product, product_id)
    if not product or not product.is_public:
        raise NotFound("Produit indisponible.")
    if product.shop_id == shop.id:
        return product, None
    listing = Session.scalar(select(SharedListing).where(SharedListing.shop_id == shop.id, SharedListing.product_id == product.id,
                                                         SharedListing.active.is_(True), SharedListing.quota_hidden.is_(False)))
    if not listing:
        raise NotFound("Produit indisponible dans cette boutique.")
    return product, listing


def place(shop, form, customer=None):
    if not shop.is_public:
        raise DomainError("Cette boutique ne prend pas de commandes actuellement.")
    product, listing = _product_available_in(shop, form.get("product_id"))
    qty = positive_int(form.get("quantity") or 1, "Quantité", 1)
    if qty < product.min_order_qty:
        raise DomainError(f"Quantité minimale de commande : {product.min_order_qty}.")
    if product.track_stock and qty > product.stock_quantity:
        raise DomainError(f"Stock disponible insuffisant ({product.stock_quantity}).")
    if not form.get("accept_policies"):
        raise DomainError("Veuillez prendre connaissance et accepter les conditions de la boutique.")
    name = (form.get("customer_name") or "").strip()
    if len(name) < 2:
        raise DomainError("Indiquez votre nom.")
    phone = clean_phone(form.get("customer_phone"), required=True)
    email = (form.get("customer_email") or "").strip()
    mode = form.get("delivery_mode") or "pickup"
    if mode not in ("pickup", "delivery"):
        raise DomainError("Mode de retrait invalide.")
    address, commune_code = "", ""
    if mode == "delivery":  # livraison obligatoirement organisée par Y-Transit
        from . import transit
        address, commune_code = transit.check_destination(shop, form)
    unit = Decimal(product.price)
    order = Order(number=f"C{utcnow():%y%m%d}-{token(3).upper()[:5]}", shop_id=shop.id, product_id=product.id,
                  quantity=qty, unit_price=unit, total=unit * qty, customer_user_id=customer.id if customer else None,
                  customer_name=name[:120], customer_phone=phone, customer_email=clean_email(email) if email else "",
                  delivery_mode=mode, address=address[:255], commune_code=commune_code, message=(form.get("message") or "").strip()[:2000],
                  policies_accepted=True)
    Session.add(order)
    Session.flush()
    recipients = {shop.owner_id} | set(Session.scalars(select(ShopMember.user_id).where(
        ShopMember.shop_id == shop.id, ShopMember.status == "active")).all())
    for uid in filter(None, recipients):
        notify(uid, "order", f"Nouvelle commande {order.number} — {shop.name}",
               f"{qty} × {product.name} pour {name} ({phone}).", link=f"/dashboard/boutiques/{shop.id}/commandes",
               channels=("inapp", "email"))
    if listing:
        notify(product.shop.owner_id, "order", f"Commande d'un produit partagé ({shop.name})",
               f"{qty} × {product.name}", link=f"/dashboard/boutiques/{product.shop_id}/partages")
    emit("order.created", order_id=order.id, shop_id=shop.id, total=str(order.total))
    return order


def update_status(shop, user, role, order, action, payment_method="cash"):
    if order.shop_id != shop.id:
        raise NotFound("Commande introuvable.")
    transitions = {"confirm": ("new", "confirmed"), "reject": ("new", "rejected"),
                   "cancel": ("confirmed", "cancelled"), "complete": ("confirmed", "completed")}
    if action not in transitions:
        raise DomainError("Action invalide.")
    expected, target = transitions[action]
    if order.status != expected:
        raise DomainError(f"Transition impossible depuis le statut « {STATUSES[order.status]} ».")
    if action == "complete" and order.product.shop_id == shop.id and accounting.packages.has_local_management(shop.owner_id):
        sale, _ = accounting.record_sale(shop, user, role, [{"product_id": order.product_id, "quantity": order.quantity}],
                                         payment_method, customer_name=order.customer_name, customer_phone=order.customer_phone,
                                         idempotency_key=f"order:{order.id}", order_id=order.id)
        order.sale_id = sale.id
    if order.delivery_mode == "delivery":
        from . import transit
        if action == "confirm":
            transit.request_for(order)  # Y-Transit organise la livraison (une seule mission par commande)
        elif action in ("reject", "cancel"):
            transit.cancel_for(order, f"Commande {STATUSES[target].lower()} par la boutique")
    order.status = target
    if order.customer_user_id:
        notify(order.customer_user_id, "order", f"Commande {order.number} : {STATUSES[target].lower()}", shop.name)
    audit(user.id, f"order.{action}", "order", order.id)
    return order


def for_shop(shop_id, status=None):
    q = select(Order).where(Order.shop_id == shop_id)
    if status:
        q = q.where(Order.status == status)
    return Session.scalars(q.order_by(Order.created_at.desc())).all()
