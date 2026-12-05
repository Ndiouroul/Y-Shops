"""Administration de la plateforme : utilisateurs, modération, retraits GPU, mise en avant."""
from datetime import timedelta

from flask import Blueprint, flash, g, redirect, render_template, request, url_for
from sqlalchemy import func, or_, select

from ..db import Session
from ..models import AuditLog, Payment, Product, Shop, Subscription, User, Withdrawal
from ..services import payments
from ..services import products as product_service
from ..services.common import audit
from ..utils import DomainError, NotFound, utcnow
from .helpers import admin_required

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.route("/")
@admin_required
def home():
    def count(model, *where):
        return Session.scalar(select(func.count()).select_from(model).where(*where)) or 0
    revenue = Session.scalar(select(func.coalesce(func.sum(Payment.amount), 0)).where(Payment.status == "completed"))
    stats = {
        "users": count(User), "shops": count(Shop), "active_shops": count(Shop, Shop.status == "active"),
        "products": count(Product, Product.status == "published"),
        "subs": count(Subscription, Subscription.status == "active"), "revenue": revenue,
        "withdrawals": count(Withdrawal, Withdrawal.status.in_(("requested", "verifying", "transferring"))),
    }
    logs = Session.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(25)).all()
    return render_template("admin/home.html", stats=stats, logs=logs)


@bp.route("/utilisateurs", methods=["GET", "POST"])
@admin_required
def users():
    if request.method == "POST":
        user = Session.get(User, request.form.get("user_id"))
        if not user or user.id == g.user.id:
            raise DomainError("Action impossible.")
        action = request.form.get("action")
        if action == "suspend":
            user.status = "suspended"
        elif action == "activate":
            user.status = "active"
        elif action == "credit_gpu":
            payments.credit_contribution(user.id, request.form.get("amount"), request.form.get("reference") or f"admin-{utcnow():%Y%m%d%H%M%S}",
                                         source="admin", admin=g.user.id)
        audit(g.user.id, f"admin.user.{action}", "user", user.id)
        flash("Action effectuée.", "success")
        return redirect(url_for("admin.users", q=request.args.get("q", "")))
    q = (request.args.get("q") or "").strip().lower()
    query = select(User).order_by(User.created_at.desc()).limit(200)
    if q:
        query = query.where(or_(func.lower(User.email).like(f"%{q}%"), func.lower(User.pseudo).like(f"%{q}%")))
    return render_template("admin/users.html", users=Session.scalars(query).all(), q=q)


@bp.route("/moderation", methods=["GET", "POST"])
@admin_required
def moderation():
    if request.method == "POST":
        if request.form.get("shop_id"):
            shop = Session.get(Shop, request.form["shop_id"])
            if not shop:
                raise NotFound("Boutique introuvable.")
            days = int(request.form.get("days") or 0)
            shop.featured_until = utcnow() + timedelta(days=days) if days > 0 else None
            audit(g.user.id, "admin.shop.featured", "shop", shop.id, days=days)
        else:
            product = Session.get(Product, request.form.get("product_id"))
            if not product:
                raise NotFound("Produit introuvable.")
            product_service.moderate(g.user, product, request.form.get("action"), request.form.get("reason", ""))
        flash("Modération enregistrée.", "success")
        return redirect(url_for("admin.moderation"))
    recent = Session.scalars(select(Product).where(Product.status.in_(("published", "disabled")))
                             .order_by(Product.published_at.desc()).limit(100)).all()
    shops = Session.scalars(select(Shop).where(Shop.status == "active").order_by(Shop.created_at.desc()).limit(100)).all()
    return render_template("admin/moderation.html", products=recent, shops=shops, now=utcnow())


@bp.route("/retraits", methods=["GET", "POST"])
@admin_required
def withdrawals():
    if request.method == "POST":
        wd = Session.get(Withdrawal, request.form.get("withdrawal_id"))
        if not wd:
            raise NotFound("Demande introuvable.")
        payments.process_withdrawal(g.user, wd, request.form.get("status"), request.form.get("note", ""))
        flash("Retrait mis à jour.", "success")
        return redirect(url_for("admin.withdrawals"))
    items = Session.scalars(select(Withdrawal).order_by(Withdrawal.created_at.desc()).limit(200)).all()
    return render_template("admin/withdrawals.html", items=items, statuses=payments.WITHDRAWAL_STATUSES, methods=payments.WITHDRAWAL_METHODS)


@bp.route("/paiements")
@admin_required
def all_payments():
    items = Session.scalars(select(Payment).order_by(Payment.created_at.desc()).limit(300)).all()
    return render_template("admin/payments.html", items=items)
