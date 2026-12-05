import time
import uuid
from collections import defaultdict, deque
from functools import wraps
from threading import Lock

from flask import abort, flash, g, redirect, request, session, url_for

from ..services import shops as shop_service


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not g.get("user"):
            if request.path.startswith("/api/"):
                abort(401)
            flash("Connectez-vous pour accéder à votre espace.", "info")
            return redirect(url_for("auth.login", next=request.full_path if request.method == "GET" else None))
        return fn(*args, **kwargs)
    return wrapper


def admin_required(fn):
    @wraps(fn)
    @login_required
    def wrapper(*args, **kwargs):
        if not g.user.is_admin:
            abort(403)
        return fn(*args, **kwargs)
    return wrapper


def shop_access(*roles):
    """Charge g.shop / g.role et vérifie le rôle de l'utilisateur sur la boutique."""
    def decorator(fn):
        @wraps(fn)
        @login_required
        def wrapper(shop_id, *args, **kwargs):
            g.shop, g.role = shop_service.require(shop_id, g.user, *roles)
            return fn(shop_id, *args, **kwargs)
        return wrapper
    return decorator


def actor_key():
    if g.get("user"):
        return f"u:{g.user.id}"
    if "visitor" not in session:
        session["visitor"] = uuid.uuid4().hex
        session.permanent = True
    return f"v:{session['visitor']}"


def base_url():
    from flask import current_app
    return current_app.config.get("PUBLIC_BASE_URL") or request.url_root.rstrip("/")


class RateLimiter:
    """Limiteur mémoire simple (par processus) pour les formulaires sensibles."""

    def __init__(self, limit, window):
        self.limit, self.window = limit, window
        self.hits = defaultdict(deque)
        self.lock = Lock()

    def _recent(self, key, now):
        q = self.hits[key]
        while q and now - q[0] > self.window:
            q.popleft()
        return q

    def blocked(self, key):
        with self.lock:
            return len(self._recent(key, time.monotonic())) >= self.limit

    def hit(self, key):
        with self.lock:
            now = time.monotonic()
            self._recent(key, now).append(now)

    def check(self, key):
        """Compte une tentative et refuse au-delà de la limite."""
        with self.lock:
            now = time.monotonic()
            q = self._recent(key, now)
            if len(q) >= self.limit:
                abort(429)
            q.append(now)

    def reset(self, key):
        with self.lock:
            self.hits.pop(key, None)


# Inscriptions / réinitialisations : par IP.
auth_limiter = RateLimiter(limit=10, window=600)
# Connexion : seuls les échecs comptent. 10 par compte et par IP (anti force brute ciblée),
# 100 par IP tous comptes confondus (IP partagée : cybercafé, opérateur mobile).
login_account_limiter = RateLimiter(limit=10, window=900)
login_ip_limiter = RateLimiter(limit=100, window=900)


def client_ip():
    # Jamais X-Forwarded-For brut (falsifiable) : remote_addr est corrigé par ProxyFix
    # uniquement si TRUSTED_PROXY_COUNT > 0 (application derrière un proxy de confiance).
    return request.remote_addr or ""


def safe_next(target):
    if target and target.startswith("/") and not target.startswith("//"):
        return target
    return None
