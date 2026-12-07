"""API REST v1 (JSON) — format commun Cons : {"ok": bool, "data"|"error"}.

Les routes publiques sont en lecture. Les routes d'écriture exigent soit la session
(applications web/mobile, en-tête X-CSRFToken), soit un jeton de service
(appels serveur à serveur sur le réseau privé OpenCore).
"""
import hmac
from functools import wraps

from flask import Blueprint, abort, current_app, g, jsonify, request
from flask_wtf.csrf import validate_csrf
from sqlalchemy import select

from ..db import Session
from ..models import Payment
from ..services import accounting, discovery, packages, payments, shops
from ..services import products as product_service
from ..utils import DomainError, NotFound
from .helpers import actor_key

bp = Blueprint("api", __name__, url_prefix="/api/v1")


def ok(data=None, status=200):
    return jsonify({"ok": True, "data": data}), status


def session_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not g.get("user"):
            return jsonify({"ok": False, "error": {"message": "Authentification requise."}}), 401
        check_csrf()
        return fn(*args, **kwargs)
    return wrapper


def service_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        expected = current_app.config.get("SERVICE_TOKEN")
        given = (request.headers.get("Authorization") or "").removeprefix("Bearer ").strip()
        if not expected or not hmac.compare_digest(given, expected):
            abort(403)
        return fn(*args, **kwargs)
    return wrapper


def check_csrf():
    try:
        validate_csrf(request.headers.get("X-CSRFToken") or request.form.get("csrf_token"))
    except Exception:
        raise DomainError("Jeton CSRF invalide : rechargez la page.")


def shop_json(s):
    return {"id": s.id, "slug": s.slug, "name": s.name, "kind": s.kind, "city": s.city, "tagline": s.tagline,
            "likes": s.likes_count, "followers": s.followers_count, "rating": s.rating_avg, "theme": s.theme,
            "url": f"/boutique/{s.slug}"}


def product_json(p):
    return {"id": p.id, "shop_id": p.shop_id, "name": p.name, "price": str(p.price), "currency": "XOF",
            "description": p.description, "images": [f"/media/{i}" for i in p.images or []],
            "in_stock": (p.stock_quantity > 0) if p.track_stock else True, "min_order_qty": p.min_order_qty}


@bp.route("/health")
def health():
    Session.execute(select(1))
    return ok({"status": "ok", "service": "yshops-backend"})


@bp.route("/packages")
def package_catalog():
    return ok([{"tier": t.tier, "name": t.name, "shops": t.shops, "products": t.products, "price": str(t.price)}
               for t in packages.catalog(8)])


@bp.route("/packages/recommend")
def package_recommend():
    t = packages.recommend(request.args.get("shops", 1, type=int), request.args.get("products", 0, type=int))
    return ok({"tier": t.tier, "name": t.name, "shops": t.shops, "products": t.products, "price": str(t.price)})


@bp.route("/search")
def search():
    res = discovery.search(request.args.get("q", ""), request.args.get("type", ""), request.args.get("ville", ""),
                           request.args.get("tri", "pertinence"), limit=min(request.args.get("limit", 30, type=int), 100))
    return ok({"shops": [shop_json(s) for s in res["shops"]], "products": [product_json(p) for p in res["products"]]})


@bp.route("/shops/<slug>")
def shop_detail(slug):
    shop = shops.get_by_slug(slug)
    if not shop or not shop.is_public:
        raise NotFound("Boutique introuvable.")
    return ok({**shop_json(shop), "products": [product_json(p) for p in product_service.public_products(shop_id=shop.id)]})


@bp.route("/shops/<shop_id>/reaction", methods=["POST"])
def reaction(shop_id):
    check_csrf()
    payload = request.get_json(silent=True) or {}
    return ok(discovery.toggle_reaction(shop_id, actor_key(), payload.get("kind")))


@bp.route("/shops/<shop_id>/rating", methods=["POST"])
def rating(shop_id):
    check_csrf()
    payload = request.get_json(silent=True) or {}
    return ok(discovery.rate(shop_id, actor_key(), payload.get("score")))


@bp.route("/shops/<shop_id>/sales", methods=["POST"])
@session_required
def sync_sale(shop_id):
    """Synchronisation d'une vente saisie hors ligne (mobile/desktop) — idempotente."""
    shop, role = shops.require(shop_id, g.user)
    payload = request.get_json(silent=True) or {}
    key = request.headers.get("Idempotency-Key") or payload.get("idempotency_key")
    if not key:
        raise DomainError("En-tête Idempotency-Key obligatoire.")
    sale, created = accounting.record_sale(shop, g.user, role, payload.get("items") or [], payload.get("payment_method", "cash"),
                                           payload.get("amount_paid"), payload.get("discount") or 0,
                                           payload.get("customer_name", ""), payload.get("customer_phone", ""),
                                           idempotency_key=f"sync:{shop.id}:{key}")
    return ok({"sale_id": sale.id, "total": str(sale.total), "created": created}, 201 if created else 200)


@bp.route("/payments/paydunya/ipn", methods=["POST"])
def paydunya_ipn():
    """Notification PayDunya : on ne lui fait pas confiance, on re-vérifie auprès de l'API."""
    token = request.form.get("data[invoice][token]") or (request.get_json(silent=True) or {}).get("data", {}).get("invoice", {}).get("token")
    if not token:
        return ok({"ignored": True})
    payment = Session.scalar(select(Payment).where(Payment.provider_token == token))
    if not payment:
        return ok({"ignored": True})
    payments.verify_with_provider(payment)
    return ok({"status": payment.status})


@bp.post("/webhooks/ytransit")
def ytransit_webhook():
    """Événements de livraison signés par Y-Transit (HMAC, horodatage, dédoublonnage)."""
    from ..services import transit
    from ..utils import Forbidden
    try:
        result = transit.handle_webhook(request.get_data(), request.headers.get("X-YTransit-Signature"))
    except Forbidden as exc:
        Session.rollback()
        return jsonify({"ok": False, "error": {"message": str(exc)}}), 403
    except DomainError as exc:
        Session.rollback()
        return jsonify({"ok": False, "error": {"message": str(exc)}}), 400
    Session.commit()
    return ok({"result": result})
