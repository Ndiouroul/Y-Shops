"""Gestion d'une boutique : identité, apparence, produits, commandes, caisse, comptabilité, partages."""
import json
from datetime import timedelta

from flask import Blueprint, abort, flash, g, redirect, render_template, request, send_file, url_for
from sqlalchemy import select

from ..db import Session
from ..models import Anomaly, DailyClosure, LedgerEvent, Order, Product, Purchase, Sale, ShareRequest, StockMovement, Supplier
from ..services import accounting, ai, archives, orders, packages, sharing, shops, storage
from ..services import products as product_service
from ..theme import PRESETS, RADII, SURFACES, css_variables
from ..utils import DomainError, Forbidden, NotFound, utcnow
from .helpers import base_url, shop_access

bp = Blueprint("shop_admin", __name__, url_prefix="/dashboard/boutiques/<shop_id>")
MANAGERS = ("owner", "manager")


def _back(endpoint, **kw):
    return redirect(url_for(endpoint, shop_id=g.shop.id, **kw))


def _seller_since():
    """Un vendeur ne voit que la journée en cours, sauf autorisation du gérant."""
    if g.role != "seller":
        return None
    member = shops.membership(g.shop, g.user)
    if member and member.can_view_history:
        return None
    start, _ = accounting.local_day_bounds(accounting.local_today())
    return start


@bp.app_context_processor
def shop_ctx():
    shop = g.get("shop")
    return {"shop": shop, "role": g.get("role"), "has_local": packages.has_local_management(shop.owner_id) if shop else False}


# ------------------------------------------------------------------ vue d'ensemble
@bp.route("/")
@shop_access()
def overview(shop_id):
    today = accounting.local_today()
    rep = accounting.report(shop_id, today, today) if g.role != "seller" else None
    new_orders = orders.for_shop(shop_id, "new")[:5]
    low_stock = Session.scalars(select(Product).where(Product.shop_id == shop_id, Product.track_stock.is_(True),
                                                      Product.stock_quantity <= 3, Product.status != "archived")
                                .order_by(Product.stock_quantity).limit(6)).all()
    open_anomalies = Session.scalars(select(Anomaly).where(Anomaly.shop_id == shop_id, Anomaly.status == "open")).all() if g.role in MANAGERS + ("admin",) else []
    return render_template("shop/overview.html", rep=rep, new_orders=new_orders, low_stock=low_stock,
                           anomalies=open_anomalies, cap=packages.capacity(g.shop.owner_id),
                           counts={s: len(product_service.list_for_shop(shop_id, s)) for s in ("published", "draft", "rejected")})


# ------------------------------------------------------------------ paramètres & statut
@bp.route("/parametres", methods=["GET", "POST"])
@shop_access("owner", "manager")
def settings(shop_id):
    if request.method == "POST":
        action = request.form.get("form")
        if action == "status":
            if g.role != "owner":
                raise Forbidden("Seul le propriétaire peut changer le statut de la boutique.")
            shops.set_status(g.shop, g.user, request.form.get("status"))
            flash("Statut mis à jour.", "success")
        else:
            shops.update_shop(g.shop, g.user, request.form, request.files, base_url())
            flash("Informations enregistrées.", "success")
        return _back("shop_admin.settings")
    return render_template("shop/settings.html", kinds=shops.SHOP_KINDS, statuses=shops.STATUSES)


@bp.route("/apparence", methods=["GET", "POST"])
@shop_access("owner", "manager")
def appearance(shop_id):
    if request.method == "POST":
        if request.form.get("reset"):
            shops.update_theme(g.shop, g.user, {})
            flash("Couleurs Y-Shops par défaut rétablies.", "success")
        else:
            shops.update_theme(g.shop, g.user, request.form)
            flash("Apparence enregistrée : votre page boutique utilise désormais vos couleurs.", "success")
        return _back("shop_admin.appearance")
    return render_template("shop/appearance.html", presets=PRESETS, surfaces=SURFACES, radii=RADII,
                           theme=g.shop.theme or {}, css=css_variables(g.shop.theme))


@bp.route("/apparence/apercu", methods=["POST"])
@shop_access("owner", "manager")
def appearance_preview(shop_id):
    """Calcule côté serveur les variables CSS (mêmes règles que la page publique)."""
    from ..theme import clean_theme
    return {"ok": True, "css": css_variables(clean_theme(request.form))}


@bp.route("/politiques", methods=["GET", "POST"])
@shop_access("owner", "manager")
def policies(shop_id):
    if request.method == "POST":
        shops.update_policies(g.shop, g.user, request.form)
        flash("Politiques commerciales enregistrées.", "success")
        return _back("shop_admin.policies")
    return render_template("shop/policies.html", fields=shops.POLICY_FIELDS)


@bp.route("/qr")
@shop_access()
def qr(shop_id):
    if not g.shop.qr_code:
        shops.generate_qr(g.shop, base_url())
    data = storage.get_bytes(g.shop.qr_code)
    if data is None:
        shops.generate_qr(g.shop, base_url())
        data = storage.get_bytes(g.shop.qr_code)
    import io
    return send_file(io.BytesIO(data), mimetype="image/svg+xml", as_attachment=bool(request.args.get("download")),
                     download_name=f"qr-{g.shop.slug}.svg")


# ------------------------------------------------------------------ personnel
@bp.route("/personnel", methods=["GET", "POST"])
@shop_access("owner", "manager")
def staff(shop_id):
    if request.method == "POST":
        if g.role != "owner" and request.form.get("role") == "manager":
            raise Forbidden("Seul le propriétaire peut nommer un gérant.")
        if request.form.get("member_id"):
            shops.update_member(g.shop, g.user, request.form["member_id"], request.form)
            flash("Membre mis à jour.", "success")
        else:
            m = shops.invite_member(g.shop, g.user, request.form)
            flash("Membre ajouté." if m.status == "active" else "Invitation envoyée : l'accès sera activé à la création du compte.", "success")
        return _back("shop_admin.staff")
    return render_template("shop/staff.html", members=shops.members(g.shop), roles=shops.ROLES, now=utcnow())


# ------------------------------------------------------------------ catégories & produits
@bp.route("/produits")
@shop_access()
def products(shop_id):
    status = request.args.get("statut") or None
    return render_template("shop/products.html", items=product_service.list_for_shop(shop_id, status), status=status,
                           statuses=product_service.STATUSES, cap=packages.capacity(g.shop.owner_id),
                           categories=shops.categories(shop_id))


@bp.route("/categories", methods=["POST"])
@shop_access("owner", "manager")
def add_category(shop_id):
    shops.add_category(g.shop, request.form.get("name"))
    flash("Catégorie ajoutée.", "success")
    return redirect(request.referrer or url_for("shop_admin.products", shop_id=shop_id))


@bp.route("/produits/nouveau", methods=["GET", "POST"])
@shop_access("owner", "manager")
def product_new(shop_id):
    if request.method == "POST":
        product = product_service.create(g.shop, g.user, request.form, request.files.getlist("images"))
        if request.form.get("publish"):
            ok, issues = product_service.publish(g.shop, g.user, product)
            if ok:
                flash("Produit publié.", "success")
            else:
                flash("Produit enregistré mais non publié : " + " ".join(i["message"] for i in issues if i["severity"] == "error"), "error")
        else:
            flash("Produit enregistré en brouillon.", "success")
        return redirect(url_for("shop_admin.product_edit", shop_id=shop_id, product_id=product.id))
    return render_template("shop/product_form.html", product=None, categories=shops.categories(shop_id))


@bp.route("/produits/<product_id>", methods=["GET", "POST"])
@shop_access()
def product_edit(shop_id, product_id):
    product = product_service.get(product_id, shop_id)
    can_edit = g.role in MANAGERS + ("admin",)
    if request.method == "POST":
        if not can_edit:
            raise Forbidden("Seuls le propriétaire et le gérant peuvent modifier un produit.")
        changes = product_service.update(g.shop, g.user, product, request.form, request.files.getlist("images"))
        flash("Modifications enregistrées." if changes else "Aucune modification.", "success")
        return redirect(url_for("shop_admin.product_edit", shop_id=shop_id, product_id=product.id))
    lock_error = None
    if can_edit and product.status != "archived":
        try:
            product_service.acquire_lock(product, g.user)
        except DomainError as exc:
            lock_error = str(exc)
    moves = Session.scalars(select(StockMovement).where(StockMovement.product_id == product.id)
                            .order_by(StockMovement.created_at.desc()).limit(15)).all()
    return render_template("shop/product_form.html", product=product, categories=shops.categories(shop_id),
                           can_edit=can_edit and not lock_error, lock_error=lock_error,
                           revisions=product_service.revisions(product)[:15], moves=moves)


@bp.route("/produits/<product_id>/action", methods=["POST"])
@shop_access("owner", "manager")
def product_action(shop_id, product_id):
    product = product_service.get(product_id, shop_id)
    action = request.form.get("action")
    if action == "publish":
        ok, issues = product_service.publish(g.shop, g.user, product)
        flash("Produit publié." if ok else "Publication refusée : " + " ".join(i["message"] for i in issues if i["severity"] == "error"),
              "success" if ok else "error")
    elif action in ("hidden", "archived", "draft"):
        product_service.set_status(g.shop, g.user, product, action)
        flash("Statut du produit mis à jour.", "success")
    elif action == "unlock":
        product_service.release_lock(product, g.user)
        return _back("shop_admin.products")
    elif action == "ai_validate":
        usage = ai.validate_product_ai(g.user, g.shop, product, request.form.get("request_id"))
        if usage.status == "pending":
            flash("Analyse IA lancée : le résultat apparaîtra sur la fiche (facturée seulement une fois terminée, "
                  f"{ai.PRICE_VALIDATION} FCFA).", "success")
        else:
            flash(f"Validation IA effectuée ({ai.PRICE_VALIDATION} FCFA).", "success")
    elif action == "stock":
        accounting.require_local(g.shop)
        delta = int(request.form.get("delta") or 0)
        accounting.adjust_stock(g.shop, g.user, product, delta, request.form.get("reason") or "Correction d'inventaire")
        flash("Stock mis à jour.", "success")
    else:
        raise DomainError("Action inconnue.")
    return redirect(url_for("shop_admin.product_edit", shop_id=shop_id, product_id=product_id))


@bp.route("/ia/description", methods=["POST"])
@shop_access("owner", "manager")
def ai_description(shop_id):
    fields = {k: request.form.get(k, "") for k in ("name", "brand", "category", "keywords")}
    if len(fields["name"].strip()) < 2:
        raise DomainError("Indiquez d'abord le nom du produit.")
    usage = ai.generate_description(g.user, g.shop, fields, request.form.get("request_id"))
    return {"ok": True, "text": usage.result.get("text", ""), "words": usage.words, "cost": str(usage.cost)}


# ------------------------------------------------------------------ commandes
@bp.route("/commandes", methods=["GET", "POST"])
@shop_access()
def orders_page(shop_id):
    if request.method == "POST":
        order = Session.get(Order, request.form.get("order_id"))
        if not order:
            raise NotFound("Commande introuvable.")
        orders.update_status(g.shop, g.user, g.role, order, request.form.get("action"), request.form.get("payment_method", "cash"))
        flash("Commande mise à jour.", "success")
        return _back("shop_admin.orders_page")
    status = request.args.get("statut") or None
    from ..services import transit
    items = orders.for_shop(shop_id, status)
    return render_template("shop/orders.html", items=items, status=status, statuses=orders.STATUSES,
                           methods=accounting.METHODS, missions=transit.missions_for(items),
                           transit_labels=transit.STATUS_LABELS)


# ------------------------------------------------------------------ caisse & ventes
@bp.route("/caisse", methods=["GET", "POST"])
@shop_access()
def pos(shop_id):
    if request.method == "POST":
        try:
            items = json.loads(request.form.get("items") or "[]")
        except ValueError:
            raise DomainError("Panier invalide.")
        sale, created = accounting.record_sale(g.shop, g.user, g.role, items, request.form.get("payment_method"),
                                               request.form.get("amount_paid"), request.form.get("discount") or 0,
                                               request.form.get("customer_name", ""), request.form.get("customer_phone", ""),
                                               idempotency_key=request.form.get("idempotency_key") or None)
        flash(f"Vente enregistrée : {sale.total} FCFA." if created else "Cette vente avait déjà été enregistrée.", "success")
        return _back("shop_admin.pos")
    sellable = [p for p in product_service.list_for_shop(shop_id) if p.status not in ("archived", "disabled")]
    since = _seller_since() or accounting.local_day_bounds(accounting.local_today())[0]
    today_sales = Session.scalars(select(Sale).where(Sale.shop_id == shop_id, Sale.created_at >= since)
                                  .order_by(Sale.created_at.desc())).all()
    if g.role == "seller":
        today_sales = [s for s in today_sales if s.seller_id == g.user.id]
    return render_template("shop/pos.html", sellable=sellable, today_sales=today_sales, methods=accounting.METHODS)


@bp.route("/ventes", methods=["GET", "POST"])
@shop_access()
def sales(shop_id):
    if request.method == "POST":
        sale = Session.get(Sale, request.form.get("sale_id"))
        if not sale or sale.shop_id != shop_id:
            raise NotFound("Vente introuvable.")
        if request.form.get("action") == "collect":
            accounting.collect_receivable(g.shop, g.user, sale, request.form.get("amount"), request.form.get("method"))
            flash("Encaissement enregistré.", "success")
        elif request.form.get("action") == "cancel":
            if g.role not in MANAGERS + ("admin",):
                raise Forbidden("Seuls le propriétaire et le gérant peuvent annuler une vente.")
            accounting.cancel_sale(g.shop, g.user, sale, request.form.get("reason"))
            flash("Vente annulée par contre-passation.", "success")
        return _back("shop_admin.sales")
    q = select(Sale).where(Sale.shop_id == shop_id)
    since = _seller_since()
    if since:
        q = q.where(Sale.created_at >= since)
    if g.role == "seller":
        q = q.where(Sale.seller_id == g.user.id)
    if request.args.get("credit"):
        q = q.where(Sale.payment_status != "paid", Sale.status == "completed")
    return render_template("shop/sales.html", items=Session.scalars(q.order_by(Sale.created_at.desc()).limit(300)).all(),
                           methods=accounting.METHODS, restricted=bool(since))


# ------------------------------------------------------------------ achats, fournisseurs, dépenses
@bp.route("/achats", methods=["GET", "POST"])
@shop_access("owner", "manager")
def purchases(shop_id):
    if request.method == "POST":
        form = request.form.get("form")
        if form == "supplier":
            accounting.add_supplier(g.shop, request.form)
            flash("Fournisseur ajouté.", "success")
        elif form == "new":
            purchase = accounting.new_invoice(g.shop, g.user)
            return redirect(url_for("shop_admin.purchase_detail", shop_id=shop_id, purchase_id=purchase.id))
        elif form == "pay":
            purchase = Session.get(Purchase, request.form.get("purchase_id"))
            if not purchase or purchase.shop_id != shop_id:
                raise NotFound("Achat introuvable.")
            accounting.pay_supplier(g.shop, g.user, purchase, request.form.get("amount"), request.form.get("method"))
            flash("Règlement enregistré.", "success")
        else:
            items = []
            for pid, label, qty, cost in zip(request.form.getlist("product_id"), request.form.getlist("label"),
                                             request.form.getlist("quantity"), request.form.getlist("unit_cost")):
                if (pid or label.strip()) and qty:
                    items.append({"product_id": pid or None, "label": label, "quantity": qty, "unit_cost": cost})
            accounting.record_purchase(g.shop, g.user, request.form.get("supplier_id") or None, items,
                                       request.form.get("amount_paid"), request.form.get("method", "cash"),
                                       request.form.get("note"), request.files.getlist("invoices"))
            flash("Achat enregistré, stock mis à jour.", "success")
        return _back("shop_admin.purchases")
    suppliers = Session.scalars(select(Supplier).where(Supplier.shop_id == shop_id).order_by(Supplier.name)).all()
    supplier_filter = request.args.get("fournisseur")
    q = select(Purchase).where(Purchase.shop_id == shop_id)
    if supplier_filter:
        q = q.where(Purchase.supplier_id == supplier_filter)
    product_filter = request.args.get("produit")
    items = Session.scalars(q.order_by(Purchase.created_at.desc()).limit(200)).all()
    if product_filter:
        items = [p for p in items if any(i.get("product_id") == product_filter for i in p.items)]
    return render_template("shop/purchases.html", items=items, suppliers=suppliers, methods=accounting.METHODS,
                           products=product_service.list_for_shop(shop_id), supplier_filter=supplier_filter, product_filter=product_filter)


@bp.route("/achats/<purchase_id>", methods=["GET", "POST"])
@shop_access("owner", "manager")
def purchase_detail(shop_id, purchase_id):
    """Facture d'achat structurée : vide au départ, remplie par boutons et fenêtres modales, puis enregistrée."""
    purchase = Session.get(Purchase, purchase_id)
    if not purchase or purchase.shop_id != shop_id:
        raise NotFound("Facture introuvable.")
    if request.method == "POST":
        action, f = request.form.get("action"), request.form
        if action == "supplier":
            sup = accounting.invoice_supplier(g.shop, purchase, f)
            flash(f"Fournisseur : {sup.name}.", "success")
        elif action == "details":
            accounting.invoice_details(g.shop, purchase, f)
            flash("Informations enregistrées.", "success")
        elif action == "line":
            accounting.invoice_add_line(g.shop, purchase, f)
            flash("Produit ajouté à la facture.", "success")
        elif action == "remove_line":
            accounting.invoice_remove_line(g.shop, purchase, f.get("index", -1))
        elif action == "document":
            accounting.invoice_attach(g.shop, purchase, request.files.get("document"))
            flash("Pièce jointe ajoutée.", "success")
        elif action == "validate":
            accounting.invoice_validate(g.shop, g.user, purchase, f.get("amount_paid"), f.get("method", "cash"))
            flash("Facture enregistrée : stock chargé et comptabilité mise à jour.", "success")
        elif action == "cancel":
            accounting.invoice_cancel(g.shop, purchase)
            flash("Facture annulée.", "success")
        elif action == "pay":
            accounting.pay_supplier(g.shop, g.user, purchase, f.get("amount"), f.get("method"))
            flash("Règlement enregistré.", "success")
        return redirect(url_for("shop_admin.purchase_detail", shop_id=shop_id, purchase_id=purchase.id))
    suppliers = Session.scalars(select(Supplier).where(Supplier.shop_id == shop_id).order_by(Supplier.name)).all()
    return render_template("shop/purchase.html", p=purchase, suppliers=suppliers, methods=accounting.METHODS,
                           products=product_service.list_for_shop(shop_id), units=accounting.PURCHASE_UNITS)


@bp.route("/achats/<purchase_id>/facture/<int:index>")
@shop_access("owner", "manager")
def invoice_file(shop_id, purchase_id, index):
    purchase = Session.get(Purchase, purchase_id)
    if not purchase or purchase.shop_id != shop_id or index >= len(purchase.invoice_files or []):
        abort(404)
    stream, mimetype = storage.open_stream(purchase.invoice_files[index])
    if stream is None:
        abort(404)
    return send_file(stream, mimetype=mimetype)


@bp.route("/tresorerie", methods=["GET", "POST"])
@shop_access("owner", "manager")
def treasury(shop_id):
    if request.method == "POST":
        form = request.form.get("form")
        if form == "expense":
            accounting.record_expense(g.shop, g.user, request.form.get("label"), request.form.get("amount"),
                                      request.form.get("method"), request.form.get("category", ""))
            flash("Dépense enregistrée.", "success")
        elif form == "owner":
            accounting.owner_movement(g.shop, g.user, request.form.get("kind"), request.form.get("amount"),
                                      request.form.get("method"), request.form.get("note"), request.files.get("proof"))
            flash("Mouvement du propriétaire enregistré.", "success")
        elif form == "transfer":
            accounting.transfer(g.shop, g.user, request.form.get("source"), request.form.get("target"), request.form.get("amount"))
            flash("Transfert enregistré.", "success")
        return _back("shop_admin.treasury")
    return render_template("shop/treasury.html", balances=accounting.balances(shop_id), accounts=accounting.ACCOUNTS,
                           methods=accounting.METHODS,
                           events=[e for e in accounting.recent_events(shop_id, limit=60)
                                   if e.event_type in ("expense", "owner_withdrawal", "owner_contribution", "transfer")])


# ------------------------------------------------------------------ comptabilité
@bp.route("/comptabilite", methods=["GET", "POST"])
@shop_access("owner", "manager")
def ledger(shop_id):
    if request.method == "POST":
        action = request.form.get("action")
        if action == "close":
            accounting.require_local(g.shop)
            day = accounting.parse_day(request.form.get("day"), accounting.local_today())
            closure, created = accounting.daily_close(g.shop, day, request.form.get("declared_cash"), g.user.id)
            flash(("Clôture effectuée" if created else "Cette journée était déjà clôturée") +
                  (" — anomalie détectée, consultez les anomalies." if closure.status == "anomaly" else "."),
                  "error" if closure.status == "anomaly" else "success")
        elif action == "verify":
            problems = accounting.run_integrity_check(g.shop, g.user)
            flash("Journal intègre : chaîne d'empreintes et signatures vérifiées." if not problems
                  else f"{len(problems)} problème(s) détecté(s) : une anomalie a été créée.", "success" if not problems else "error")
        elif action == "reverse":
            ev = Session.get(LedgerEvent, request.form.get("event_id"))
            accounting.reverse_event(g.shop, g.user, ev, (request.form.get("reason") or "").strip() or "Correction")
            flash("Écriture de correction enregistrée.", "success")
        return _back("shop_admin.ledger")
    closures = Session.scalars(select(DailyClosure).where(DailyClosure.shop_id == shop_id).order_by(DailyClosure.day.desc()).limit(30)).all()
    return render_template("shop/ledger.html", events=accounting.recent_events(shop_id, limit=150), balances=accounting.balances(shop_id),
                           accounts=accounting.ACCOUNTS, closures=closures, labels=accounting.EVENT_LABELS,
                           verify_closure=accounting.verify_closure, today=accounting.local_today())


@bp.route("/comptabilite/anomalies", methods=["GET", "POST"])
@shop_access("owner", "manager")
def anomalies(shop_id):
    if request.method == "POST":
        accounting.resolve_anomaly(g.shop, g.user, request.form.get("anomaly_id"), request.form.get("status"), request.form.get("resolution"))
        flash("Anomalie mise à jour.", "success")
        return _back("shop_admin.anomalies")
    items = Session.scalars(select(Anomaly).where(Anomaly.shop_id == shop_id).order_by(Anomaly.created_at.desc())).all()
    return render_template("shop/anomalies.html", items=items)


@bp.route("/rapports")
@shop_access("owner", "manager")
def reports(shop_id):
    today = accounting.local_today()
    preset = request.args.get("periode", "semaine")
    if preset == "jour":
        start, end = today, today
    elif preset == "mois":
        start, end = today.replace(day=1), today
    elif preset == "perso":
        start = accounting.parse_day(request.args.get("du"), today - timedelta(days=6))
        end = accounting.parse_day(request.args.get("au"), today)
    else:
        start, end = today - timedelta(days=6), today
    if end < start or (end - start).days > 366:
        raise DomainError("Période invalide (366 jours maximum).")
    return render_template("shop/reports.html", rep=accounting.report(shop_id, start, end), start=start, end=end, preset=preset,
                           accounts=accounting.ACCOUNTS)


# ------------------------------------------------------------------ partages
@bp.route("/partages", methods=["GET", "POST"])
@shop_access("owner", "manager")
def shares(shop_id):
    if request.method == "POST":
        action = request.form.get("action")
        if action == "propose":
            sharing.propose(g.shop, g.user, request.form.get("to_slug"), request.form.getlist("product_ids"),
                            request.form.get("conditions"), request.form.get("commission_pct"))
            flash("Demande de partage envoyée.", "success")
        else:
            req = Session.get(ShareRequest, request.form.get("share_id"))
            if not req or shop_id not in (req.from_shop_id, req.to_shop_id):
                raise NotFound("Partage introuvable.")
            if action in ("accept", "reject"):
                sharing.decide(req, g.user, action == "accept")
                flash("Décision enregistrée.", "success")
            elif action == "end":
                sharing.end(req, g.user)
                flash("Partage terminé (historique conservé).", "success")
        return _back("shop_admin.shares")
    reqs = sharing.for_shop(shop_id)
    previews = {r.id: sharing.preview(r) for r in reqs if r.status == "pending" and r.to_shop_id == shop_id}
    products = {p.id: p for p in Session.scalars(select(Product).where(Product.id.in_({pid for r in reqs for pid in r.product_ids}))).all()} if reqs else {}
    return render_template("shop/shares.html", reqs=reqs, previews=previews, products_by_id=products,
                           mine=product_service.list_for_shop(shop_id, "published"))


# ------------------------------------------------------------------ archivage
@bp.route("/archivage", methods=["GET", "POST"])
@shop_access("owner")
def archive(shop_id):
    if request.method == "POST":
        if request.form.get("action") == "restore":
            _, rows = archives.restore(g.shop, g.user)
            flash("Boutique restaurée après vérification de l'intégrité de l'archive.", "success")
        else:
            if request.form.get("confirm_name", "").strip() != g.shop.name:
                raise DomainError("Saisissez exactement le nom de la boutique pour confirmer.")
            archives.archive(g.shop, g.user, request.form.get("reason", ""))
            flash("Boutique archivée : toutes les données sont conservées et vérifiables.", "success")
        return _back("shop_admin.archive")
    return render_template("shop/archive.html")
