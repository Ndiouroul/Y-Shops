"""Espace utilisateur : tableau de bord, profil, abonnements, paiements, IA, GPU, messagerie."""
from decimal import Decimal

from flask import Blueprint, abort, current_app, flash, g, redirect, render_template, request, url_for
from sqlalchemy import func, select

from ..db import Session
from ..models import Order, Product, User, Withdrawal
from ..services import ai, auth as auth_service, messaging, packages, payments, shops
from ..utils import DomainError, NotFound, utcnow
from .helpers import base_url, login_required

bp = Blueprint("dashboard", __name__, url_prefix="/dashboard")


@bp.route("/")
@login_required
def home():
    my = shops.shops_for_user(g.user)
    cap = packages.capacity(g.user.id)
    shop_ids = [s.id for s, _ in my]
    stats = {"orders_new": 0, "products": 0, "published": 0}
    if shop_ids:
        stats["orders_new"] = Session.scalar(select(func.count()).select_from(Order).where(Order.shop_id.in_(shop_ids), Order.status == "new"))
        stats["products"] = Session.scalar(select(func.count()).select_from(Product).where(Product.shop_id.in_(shop_ids)))
        stats["published"] = Session.scalar(select(func.count()).select_from(Product).where(Product.shop_id.in_(shop_ids), Product.status == "published"))
    expiring = [s for s in packages.active_subscriptions(g.user.id) if s.expires_at and (s.expires_at - utcnow()).days < 3]
    return render_template("dashboard/home.html", my_shops=my, cap=cap, stats=stats, expiring=expiring,
                           notifications=messaging.list_notifications(g.user.id, 6),
                           wallet=payments.wallet_balance(g.user.id), ai_month=ai.statement(g.user.id))


# ------------------------------------------------------------------ profil
@bp.route("/profil", methods=["GET", "POST"])
@login_required
def profile():
    if request.method == "POST":
        if request.form.get("form") == "password":
            auth_service.change_password(g.user, request.form.get("current"), request.form.get("password"), request.form.get("password2"))
            from flask import session
            session["pwd"] = g.user.password_hash[-16:]
            flash("Mot de passe modifié.", "success")
        else:
            auth_service.update_profile(g.user, request.form)
            flash("Profil mis à jour.", "success")
        return redirect(url_for("dashboard.profile"))
    return render_template("dashboard/profile.html", account_types=auth_service.ACCOUNT_TYPES)


# ------------------------------------------------------------------ notifications & messages
@bp.route("/notifications", methods=["GET", "POST"])
@login_required
def notifications():
    if request.method == "POST":
        messaging.mark_all_read(g.user.id)
        return redirect(url_for("dashboard.notifications"))
    return render_template("dashboard/notifications.html", items=messaging.list_notifications(g.user.id, 200),
                           categories=messaging.CATEGORIES)


@bp.route("/messages")
@login_required
def messages():
    return render_template("dashboard/messages.html", conversations=messaging.list_conversations(g.user.id))


@bp.route("/messages/nouveau", methods=["GET", "POST"])
@login_required
def new_message():
    if request.method == "POST":
        target = (request.form.get("to") or "").strip().lower()
        recipient = None
        if target.startswith("boutique:"):
            shop = shops.get_by_slug(target.split(":", 1)[1])
            recipient = shop.owner if shop else None
        else:
            recipient = Session.scalar(select(User).where((func.lower(User.pseudo) == target) | (func.lower(User.email) == target)))
        if not recipient:
            raise NotFound("Destinataire introuvable (pseudo, email ou boutique:identifiant).")
        conv = messaging.start_conversation(g.user, [recipient.id], request.form.get("subject"), request.form.get("body"),
                                            request.form.get("context_type", ""), request.form.get("context_id", ""))
        return redirect(url_for("dashboard.conversation", conv_id=conv.id))
    return render_template("dashboard/message_new.html", to=request.args.get("to", ""), subject=request.args.get("sujet", ""))


@bp.route("/messages/<conv_id>", methods=["GET", "POST"])
@login_required
def conversation(conv_id):
    if request.method == "POST":
        messaging.post_message(g.user, conv_id, request.form.get("body"))
        return redirect(url_for("dashboard.conversation", conv_id=conv_id) + "#bas")
    conv, items = messaging.open_conversation(g.user.id, conv_id)
    return render_template("dashboard/conversation.html", conv=conv, items=items)


# ------------------------------------------------------------------ boutiques (liste / création)
@bp.route("/boutiques")
@login_required
def shops_list():
    return render_template("dashboard/shops.html", my_shops=shops.shops_for_user(g.user), cap=packages.capacity(g.user.id),
                           statuses=shops.STATUSES, kinds=shops.SHOP_KINDS)


@bp.route("/boutiques/nouvelle", methods=["GET", "POST"])
@login_required
def shop_new():
    if request.method == "POST":
        shop = shops.create_shop(g.user, request.form, request.files, base_url())
        flash("Boutique créée ! Personnalisez maintenant ses couleurs.", "success")
        return redirect(url_for("shop_admin.appearance", shop_id=shop.id))
    return render_template("dashboard/shop_new.html", kinds=shops.SHOP_KINDS, cap=packages.capacity(g.user.id))


# ------------------------------------------------------------------ abonnements
@bp.route("/abonnements")
@login_required
def subscriptions():
    need_shops = request.args.get("boutiques", type=int)
    need_products = request.args.get("produits", type=int)
    rec = None
    if need_shops or need_products:
        rec = packages.recommend(need_shops or 1, need_products or 0)
    return render_template("dashboard/subscriptions.html", cap=packages.capacity(g.user.id), tiers=packages.catalog(8),
                           subs=packages.subscriptions_for(g.user.id), rec=rec, need_shops=need_shops,
                           need_products=need_products, wallet=payments.wallet_balance(g.user.id),
                           local_price=packages.LOCAL_PRICE)


@bp.route("/abonnements/souscrire", methods=["POST"])
@login_required
def subscribe():
    kind = request.form.get("kind")
    sub = packages.create_subscription(g.user, kind, request.form.get("tier", type=int), request.form.get("renew_id") or None)
    description = f"{'Renouvellement' if sub.renews_id else 'Souscription'} — {sub.name} (30 jours)"
    payment = payments.start_payment(g.user, "subscription", sub.id, sub.price, description,
                                     use_gpu_credit=request.form.get("use_gpu_credit") == "1")
    sub.payment_id = payment.id
    if payment.status == "completed":
        flash(f"{sub.name} activé grâce à votre rémunération GPU.", "success")
        return redirect(url_for("dashboard.subscriptions"))
    Session.commit()
    return redirect(payment.checkout_url)


# ------------------------------------------------------------------ paiements
@bp.route("/paiements")
@login_required
def payments_list():
    return render_template("dashboard/payments.html", items=payments.payments_for(g.user.id))


@bp.route("/paiement/<reference>/simuler", methods=["GET", "POST"])
@login_required
def payment_simulate(reference):
    if current_app.config.get("PAYMENT_PROVIDER") != "simulation":
        abort(404)
    payment = payments.get_for_user(reference, g.user)
    if request.method == "POST":
        outcome = request.form.get("outcome")
        if outcome == "success":
            payments.complete_payment(payment, f"simulation:{payment.provider_token}:completed",
                                      method=request.form.get("method", "Wave (simulé)"))
            flash("Paiement confirmé.", "success")
        else:
            payments.fail_payment(payment, f"simulation:{payment.provider_token}:cancelled")
            flash("Paiement annulé : aucun service n'a été activé.", "info")
        return redirect(url_for("dashboard.payments_list"))
    return render_template("dashboard/payment_simulate.html", payment=payment)


@bp.route("/paiement/<reference>/retour")
@login_required
def payment_return(reference):
    payment = payments.get_for_user(reference, g.user)
    try:
        payments.verify_with_provider(payment)  # jamais de confiance dans la seule redirection
    except Exception:
        current_app.logger.exception("Vérification du paiement %s impossible", reference)
    if payment.status == "completed":
        flash("Paiement confirmé par le prestataire.", "success")
    elif payment.status == "pending":
        flash("Paiement en attente de confirmation du prestataire. Vous serez notifié.", "info")
    else:
        flash("Le paiement n'a pas abouti.", "error")
    return redirect(url_for("dashboard.payments_list"))


# ------------------------------------------------------------------ IA
@bp.route("/ia", methods=["GET", "POST"])
@login_required
def ai_page():
    period = request.args.get("periode") or None
    if request.method == "POST":
        period = request.form.get("period")
        st = ai.statement(g.user.id, period)
        if st["paid"] or st["total"] <= 0:
            raise DomainError("Rien à régler pour cette période.")
        payment = payments.start_payment(g.user, "ai_statement", period, st["total"], f"Relevé services IA {period}",
                                         use_gpu_credit=True)
        if payment.status == "completed":
            flash("Relevé réglé avec votre rémunération GPU.", "success")
            return redirect(url_for("dashboard.ai_page", periode=period))
        Session.commit()
        return redirect(payment.checkout_url)
    return render_template("dashboard/ai.html", st=ai.statement(g.user.id, period), periods=ai.periods(g.user.id),
                           history=ai.usage_history(g.user.id, 50), price_word=ai.PRICE_PER_WORD, price_val=ai.PRICE_VALIDATION)


# ------------------------------------------------------------------ GPU
@bp.route("/gpu", methods=["GET", "POST"])
@login_required
def gpu():
    if request.method == "POST":
        if request.form.get("confirm_phone") != "1":
            raise DomainError("Confirmez votre numéro de téléphone.")
        wd = payments.request_withdrawal(g.user, request.form.get("amount"), request.form.get("phone"), request.form.get("method"))
        flash(f"Demande de retrait de {wd.amount} FCFA enregistrée.", "success")
        return redirect(url_for("dashboard.gpu"))
    withdrawals = Session.scalars(select(Withdrawal).where(Withdrawal.user_id == g.user.id).order_by(Withdrawal.created_at.desc())).all()
    history = payments.wallet_history(g.user.id)
    earned = sum((Decimal(e.amount) for e in history if e.kind == "contribution"), Decimal("0"))
    return render_template("dashboard/gpu.html", balance=payments.wallet_balance(g.user.id), history=history, earned=earned,
                           withdrawals=withdrawals, methods=payments.WITHDRAWAL_METHODS, statuses=payments.WITHDRAWAL_STATUSES,
                           minimum=payments.MIN_WITHDRAWAL)
