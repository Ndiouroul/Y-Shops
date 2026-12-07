"""Pages publiques : accueil, recherche, tarifs, pages boutiques personnalisées, commandes."""
from flask import Blueprint, abort, current_app, g, redirect, render_template, request, send_file, url_for
from sqlalchemy import select

from ..db import Session
from ..models import Product
from ..services import discovery, orders, packages, sharing, shops, storage
from ..services import products as product_service
from ..services.shops import POLICY_FIELDS, SHOP_KINDS
from ..utils import slugify
from .helpers import actor_key

bp = Blueprint("public", __name__)


@bp.route("/")
def home():
    return render_template("public/home.html", featured=discovery.featured_shops(6),
                           products=product_service.public_products(limit=8), tiers=packages.catalog(5))


@bp.route("/recherche")
def search():
    q, kind, city, sort = (request.args.get(k, "") for k in ("q", "type", "ville", "tri"))
    results = discovery.search(q, kind if kind in SHOP_KINDS else "", city, sort)
    return render_template("public/search.html", results=results, q=q, kind=kind, city=city, sort=sort,
                           cities=discovery.cities(), kinds=SHOP_KINDS)


@bp.route("/boutiques")
def shops_index():
    return redirect(url_for("public.search", **request.args))


@bp.route("/tendances")
def trends():
    return render_template("public/trends.html", rankings=discovery.rankings(), products=discovery.popular_products())


@bp.route("/tarifs")
def pricing():
    need_shops = request.args.get("boutiques", type=int)
    need_products = request.args.get("produits", type=int)
    recommendation, error = None, None
    if need_shops or need_products:
        try:
            recommendation = packages.recommend(need_shops or 1, need_products or 0)
        except Exception as exc:
            error = str(exc)
    return render_template("public/pricing.html", tiers=packages.catalog(8), recommendation=recommendation, error=error,
                           need_shops=need_shops, need_products=need_products, local_price=packages.LOCAL_PRICE)


@bp.route("/scanner")
def scanner():
    code = (request.args.get("code") or "").strip()
    if code:
        # Accepte un code seul ou un lien complet /b/<code> ou /boutique/<code>.
        slug = slugify(code.rstrip("/").rsplit("/", 1)[-1])[:80]
        shop = shops.get_by_slug(slug) if slug else None
        if shop and shop.is_public:
            return redirect(url_for("public.shop_page", slug=shop.slug))
    return render_template("public/scanner.html", code=code[:80])


@bp.route("/b/<slug>")
def short_link(slug):
    return redirect(url_for("public.shop_page", slug=slug), code=301)


def _load_public_shop(slug):
    shop = shops.get_by_slug(slug)
    if not shop:
        abort(404)
    role = shops.role_in(shop, g.user) if g.user else None
    if not shop.is_public and role is None:
        abort(404)
    return shop, role


@bp.route("/boutique/<slug>")
def shop_page(slug):
    shop, role = _load_public_shop(slug)
    category_id = request.args.get("categorie") or None
    own = product_service.public_products(shop_id=shop.id, category_id=category_id)
    shared = [] if category_id else sharing.shared_into(shop.id)
    if role is None:
        discovery.record_shop_view(shop)
    cats = [c for c in shops.categories(shop.id)
            if Session.scalar(select(Product.id).where(Product.category_id == c.id, Product.status == "published").limit(1))]
    return render_template("public/shop.html", shop=shop, products=own, shared=shared, categories=cats,
                           category_id=category_id, state=discovery.actor_state(shop.id, actor_key()),
                           preview=not shop.is_public, role=role, policy_fields=POLICY_FIELDS)


@bp.route("/boutique/<slug>/produit/<product_id>")
def product_page(slug, product_id):
    shop, role = _load_public_shop(slug)
    product = Session.get(Product, product_id)
    if not product:
        abort(404)
    is_own = product.shop_id == shop.id
    if not is_own and product not in sharing.shared_into(shop.id):
        abort(404)
    if not product.is_public and role is None:
        abort(404)
    if role is None:
        discovery.record_product_view(product)
    related = [p for p in product_service.public_products(shop_id=shop.id, category_id=product.category_id, limit=5) if p.id != product.id][:4]
    return render_template("public/product.html", shop=shop, product=product, related=related, shared_from=None if is_own else product.shop,
                           policy_fields=POLICY_FIELDS, role=role)


@bp.route("/boutique/<slug>/commander", methods=["POST"])
def order(slug):
    shop, _ = _load_public_shop(slug)
    placed = orders.place(shop, request.form, g.user)
    return render_template("public/order_done.html", shop=shop, order=placed)


@bp.route("/media/t/<path:key>")
def media_signed(key):
    """Accès temporaire à UN fichier pour le serveur GPU (readme_cons §11.5) : lien signé, expirant, sans session."""
    from ..socle import medialink
    if ".." in key or not medialink.check(current_app.config["SECRET_KEY"], key, request.args.get("exp"),
                                          request.args.get("sig")):
        abort(404)
    stream, mimetype = storage.open_stream(key)
    if stream is None:
        abort(404)
    response = send_file(stream, mimetype=mimetype)
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["Content-Security-Policy"] = "default-src 'none'"
    return response


@bp.route("/metrics")
def metrics():
    """Métriques Prometheus (readme_cons §27) : jeton de service obligatoire (YSHOPS_SERVICE_TOKEN)."""
    import hmac
    from flask import Response
    from ..services import platform
    expected = current_app.config.get("SERVICE_TOKEN") or ""
    given = (request.headers.get("Authorization") or "").removeprefix("Bearer ").strip()
    if not expected or not hmac.compare_digest(given, expected):
        abort(404)
    return Response(platform.metrics(), mimetype="text/plain; version=0.0.4")


@bp.route("/media/<path:key>")
def media(key):
    if key.startswith(("invoices/", "proofs/", "archives/")):
        abort(404)  # documents privés : servis uniquement via l'espace boutique
    stream, mimetype = storage.open_stream(key)
    if stream is None:
        abort(404)
    response = send_file(stream, mimetype=mimetype, max_age=86400)
    response.headers["Content-Security-Policy"] = "default-src 'none'; style-src 'unsafe-inline'; img-src data:"
    return response
