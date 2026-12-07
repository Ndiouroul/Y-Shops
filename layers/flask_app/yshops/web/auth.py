from flask import Blueprint, abort, flash, g, redirect, render_template, request, session, url_for

from ..services import auth as auth_service
from ..utils import DomainError
from .helpers import auth_limiter, base_url, client_ip, login_account_limiter, login_ip_limiter, safe_next

bp = Blueprint("auth", __name__)


def _login_session(user):
    session.clear()
    session.permanent = True
    session["uid"] = user.id
    session["pwd"] = user.password_hash[-16:]


@bp.route("/connexion", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for("dashboard.home"))
    if request.method == "POST":
        ip = client_ip()
        account_key = f"{ip}:{(request.form.get('identifier') or '').strip().lower()[:120]}"
        if login_ip_limiter.blocked(ip) or login_account_limiter.blocked(account_key):
            abort(429)
        try:
            user = auth_service.authenticate(request.form.get("identifier"), request.form.get("password"))
        except DomainError:
            login_ip_limiter.hit(ip)
            login_account_limiter.hit(account_key)
            raise
        login_account_limiter.reset(account_key)
        _login_session(user)
        flash(f"Bienvenue, {user.first_name or user.pseudo} !", "success")
        return redirect(safe_next(request.form.get("next")) or url_for("dashboard.home"))
    return render_template("auth/login.html", next=request.args.get("next", ""))


@bp.route("/deconnexion", methods=["POST"])
def logout():
    session.clear()
    flash("Vous êtes déconnecté.", "info")
    return redirect(url_for("public.home"))


@bp.route("/inscription", methods=["GET", "POST"])
def signup():
    if g.user:
        return redirect(url_for("dashboard.home"))
    if request.method == "POST":
        auth_limiter.check(f"signup:{client_ip()}")
        req, _ = auth_service.request_signup(request.form.get("email"), request.form.get("pseudo"),
                                             request.form.get("account_type", "merchant"), base_url())
        return render_template("auth/check_email.html", email=req.email)
    return render_template("auth/signup.html", account_types=auth_service.ACCOUNT_TYPES)


@bp.route("/inscription/confirmation/<token>", methods=["GET", "POST"])
def signup_confirm(token):
    try:
        req = auth_service.get_signup(token)
    except DomainError as exc:
        return render_template("auth/link_invalid.html", message=str(exc), resend_token=token), 400
    if request.method == "POST":
        user = auth_service.complete_signup(token, request.form)
        _login_session(user)
        flash("Votre compte est activé. Bienvenue sur Y-Shops !", "success")
        return redirect(url_for("dashboard.home"))
    return render_template("auth/complete.html", req=req, account_types=auth_service.ACCOUNT_TYPES)


RESEND_MESSAGE = ("Si une inscription attend sa confirmation pour cette adresse, un nouveau lien vient d'y être "
                  "envoyé. Pensez à vérifier les courriers indésirables.")


@bp.route("/inscription/confirmation/<token>/nouveau-lien", methods=["POST"])
def signup_resend_token(token):
    """Lien expiré : un nouveau lien est envoyé à l'adresse de la demande d'inscription."""
    auth_limiter.check(f"resend:{client_ip()}")
    auth_service.resend_signup_from_token(token, base_url())
    flash(RESEND_MESSAGE, "info")
    return redirect(url_for("auth.login"))


@bp.route("/inscription/renvoyer", methods=["GET", "POST"])
def signup_resend():
    """« Je n'ai pas reçu mon lien de confirmation » : nouvel envoi à partir de l'adresse email."""
    if request.method == "POST":
        auth_limiter.check(f"resend:{client_ip()}")
        auth_service.resend_signup_by_email(request.form.get("email"), base_url())
        flash(RESEND_MESSAGE, "info")
        return redirect(url_for("auth.login"))
    return render_template("auth/activation_resend.html")


@bp.route("/mot-de-passe/oublie", methods=["GET", "POST"])
def forgot():
    if request.method == "POST":
        auth_limiter.check(f"reset:{client_ip()}")
        auth_service.request_password_reset(request.form.get("identifier"), base_url())
        return render_template("auth/check_email.html", reset=True)
    return render_template("auth/forgot.html")


@bp.route("/mot-de-passe/reinitialiser/<token>", methods=["GET", "POST"])
def reset(token):
    try:
        auth_service.get_reset(token)
    except DomainError as exc:
        return render_template("auth/link_invalid.html", message=str(exc)), 400
    if request.method == "POST":
        auth_service.reset_password(token, request.form.get("password"), request.form.get("password2"))
        session.clear()
        flash("Mot de passe modifié. Vous pouvez vous connecter.", "success")
        return redirect(url_for("auth.login"))
    return render_template("auth/reset.html")
