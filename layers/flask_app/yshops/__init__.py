"""Y-Shops — application Flask (backend + rendu des pages)."""
import logging
import os

from flask import Flask, flash, g, jsonify, redirect, render_template, request, session, url_for
from flask_wtf.csrf import CSRFError, CSRFProtect
from werkzeug.middleware.proxy_fix import ProxyFix

from .config import Config
from .db import Session, create_all, init_engine, startup_lock
from .utils import DomainError

csrf = CSRFProtect()

# Scripts : uniquement ceux servis par Y-Shops (aucun script tiers ni inline).
# Styles inline autorisés : les couleurs de chaque boutique sont injectées en variables CSS.
CSP = "; ".join([
    "default-src 'self'",
    "script-src 'self'",
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com https://cdnjs.cloudflare.com",
    "font-src 'self' data: https://fonts.gstatic.com https://cdnjs.cloudflare.com",
    "img-src 'self' data: blob:",
    "media-src 'self' blob:",
    "connect-src 'self'",
    "object-src 'none'",
    "base-uri 'self'",
    "frame-ancestors 'self'",
    "form-action 'self' https://*.paydunya.com",
])


def _check_production(config):
    """Refuse de démarrer en production avec une configuration dangereuse."""
    if config["ENV"] != "production":
        return
    problems = []
    key = config.get("SECRET_KEY") or ""
    if key == "dev-only-change-me" or len(key) < 32:
        problems.append("SECRET_KEY doit contenir au moins 32 caractères aléatoires")
    if config.get("SEED_DEMO"):
        problems.append("SEED_DEMO doit être désactivé (compte de démonstration au mot de passe connu)")
    if config.get("PAYMENT_PROVIDER") == "simulation":
        problems.append("PAYMENT_PROVIDER=simulation permet d'activer un package sans payer")
    if config.get("ADMIN_PASSWORD") and len(config["ADMIN_PASSWORD"]) < 12:
        problems.append("DASH_PWD doit contenir au moins 12 caractères")
    if problems:
        raise RuntimeError("Configuration de production refusée : " + " ; ".join(problems) + ".")


def create_app(**overrides):
    cfg = Config(**overrides)
    base = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    app = Flask(__name__, template_folder=os.path.join(base, "templates"), static_folder=os.path.join(base, "static"))
    app.config.update(cfg.as_dict())
    proxies = app.config.get("TRUSTED_PROXY_COUNT", 0)
    if proxies > 0:
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=proxies, x_proto=proxies, x_host=proxies)
    os.makedirs(app.config["STORAGE_PATH"], exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    _check_production(app.config)

    init_engine(app.config["DATABASE_URL"], app.config.get("DB_ECHO", False))
    csrf.init_app(app)
    # Socle Cons : identifiants de requête et journaux JSON, métriques (§27), versions des clients (§24).
    from .socle import observability, versioning
    observability.install(app, "y-shops", os.getenv("REDIS_URL"), prefix="yshops")
    versioning.install(app)

    from .web import filters
    filters.register(app)

    from .web.admin import bp as admin_bp
    from .web.api import bp as api_bp
    from .web.auth import bp as auth_bp
    from .web.dashboard import bp as dashboard_bp
    from .web.public import bp as public_bp
    from .web.shop_admin import bp as shop_admin_bp
    for blueprint in (public_bp, auth_bp, dashboard_bp, shop_admin_bp, admin_bp, api_bp):
        app.register_blueprint(blueprint)
    csrf.exempt(api_bp)

    from .models import User

    @app.before_request
    def load_user():
        g.user = None
        uid = session.get("uid")
        if uid:
            user = Session.get(User, uid)
            if user and user.status == "active" and session.get("pwd") == user.password_hash[-16:]:
                g.user = user
            else:
                session.clear()
        from .socle import regional
        langs = regional.available(app.config.get("LANGUAGES"))
        g.lang = regional.negotiate(request.headers.get("Accept-Language"), langs,
                                    getattr(g.user, "language", None) or session.get("lang"))
        g.tz = getattr(g.user, "timezone", None) or app.config.get("TIMEZONE", "Africa/Dakar")

    @app.after_request
    def commit_and_secure(response):
        if response.status_code < 400:
            Session.commit()
        else:
            Session.rollback()
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(self), microphone=(), geolocation=(), payment=()")
        response.headers.setdefault("Content-Security-Policy", CSP)
        if request.is_secure:
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        return response

    @app.teardown_appcontext
    def remove_session(exc=None):
        if exc:
            Session.rollback()
        Session.remove()

    def wants_json():
        return request.path.startswith("/api/") or request.accept_mimetypes.best == "application/json" \
            or request.headers.get("X-Requested-With") == "XMLHttpRequest"

    @app.errorhandler(DomainError)
    def domain_error(exc):
        Session.rollback()
        if wants_json():
            return jsonify({"ok": False, "error": {"message": str(exc)}}), exc.status
        if request.method == "GET":
            if exc.status == 404:
                return render_template("errors/error.html", code=404, message=str(exc)), 404
            if exc.status == 403:
                return render_template("errors/error.html", code=403, message=str(exc)), 403
        flash(str(exc), "error")
        target = request.referrer if request.referrer and request.referrer.startswith(request.host_url) else url_for("public.home")
        return redirect(target)

    @app.errorhandler(CSRFError)
    def csrf_error(exc):
        Session.rollback()
        if wants_json():
            return jsonify({"ok": False, "error": {"message": "Session expirée, rechargez la page."}}), 400
        flash("Votre session a expiré. Merci de recommencer.", "error")
        return redirect(request.referrer or url_for("public.home"))

    for code, message in ((404, "Page introuvable."), (403, "Accès refusé."), (413, "Fichier trop volumineux."),
                          (429, "Trop de tentatives, réessayez plus tard."), (500, "Une erreur interne est survenue.")):
        def handler(exc, code=code, message=message):
            Session.rollback()
            if wants_json():
                return jsonify({"ok": False, "error": {"message": message}}), code
            return render_template("errors/error.html", code=code, message=message), code
        app.register_error_handler(code, handler)

    from .cli import register_cli
    register_cli(app)

    with app.app_context(), startup_lock():
        create_all()
        from .services import platform
        platform.upgrade()  # colonnes ajoutées aux tables existantes (§24), sous le verrou de démarrage
        from .services import auth as auth_service
        # Compte système « dashwood » : le propriétaire défini par l'environnement est promu une seule fois.
        from .socle import sysaccount
        from .models import User as _User
        with sysaccount.creating():
            sysaccount.promote(Session, _User, auth_service.ensure_admin(app.config))
        if app.config.get("SEED_DEMO") and not app.config.get("TESTING"):
            from .seed import seed_demo
            seed_demo()
        Session.commit()
        Session.remove()
    # Formulaires AJAX (connexion, inscription…) : réponses JSON sans rechargement ; enregistré en dernier pour
    # passer avant les en-têtes de sécurité, qui s'appliquent donc aussi aux réponses JSON.
    from .socle import ajaxforms
    ajaxforms.init_app(app)
    # Compte système « dashwood » : jamais créé à la main, invisible pour les autres utilisateurs.
    from .socle import sysaccount
    from .models import User as _SysUser
    from .utils import DomainError as _SysError
    sysaccount.install(app, _SysUser, _SysError)
    return app
