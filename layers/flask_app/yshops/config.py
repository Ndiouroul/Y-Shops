"""Configuration centrale de Y-Shops (lue depuis les variables d'environnement)."""
import os


def _bool(name, default=False):
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


class Config:
    def __init__(self, **overrides):
        base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        self.ENV = os.getenv("APP_ENV", "development")
        self.SECRET_KEY = os.getenv("SECRET_KEY") or "dev-only-change-me"
        self.STORAGE_PATH = os.getenv("STORAGE_PATH") or os.path.join(base_dir, "storage")
        # PostgreSQL en production (docker-compose), SQLite en développement local.
        dsn = os.getenv("POSTGRES_DSN") or os.getenv("DATABASE_URL")
        self.DATABASE_URL = dsn or "sqlite:///" + os.path.join(self.STORAGE_PATH, "yshops.sqlite3")
        self.DB_ECHO = _bool("POSTGRES_ECHO")

        self.PUBLIC_BASE_URL = (os.getenv("PUBLIC_BASE_URL") or "").rstrip("/")
        self.TIMEZONE = os.getenv("APP_TIMEZONE", "Africa/Dakar")
        self.CURRENCY = os.getenv("APP_CURRENCY", "XOF")

        # Mail (Cons Mail : si non configuré, les emails sont journalisés)
        # Livraisons : obligatoirement par Y-Transit (API partenaires v1). Non raccordé = retrait seulement.
        self.YTRANSIT_URL = (os.getenv("YTRANSIT_URL") or "").rstrip("/")
        self.YTRANSIT_API_KEY = os.getenv("YTRANSIT_API_KEY", "")
        self.YTRANSIT_WEBHOOK_SECRET = os.getenv("YTRANSIT_WEBHOOK_SECRET", "")
        self.YTRANSIT_TIMEOUT = float(os.getenv("YTRANSIT_TIMEOUT_SECONDS", "10") or 10)
        self.MAIL_SERVER = os.getenv("MAIL_SERVER", "")
        self.MAIL_PORT = int(os.getenv("MAIL_PORT", "587"))
        self.MAIL_USERNAME = os.getenv("MAIL_USERNAME", "")
        self.MAIL_PASSWORD = os.getenv("MAIL_PASSWORD", "")
        self.MAIL_DEFAULT_SENDER = os.getenv("MAIL_DEFAULT_SENDER", "") or self.MAIL_USERNAME
        self.MAIL_USE_TLS = _bool("MAIL_USE_TLS", True)
        self.MAIL_USE_SSL = _bool("MAIL_USE_SSL", False)

        # Paiements : "simulation" (dev) ou "paydunya"
        self.PAYMENT_PROVIDER = os.getenv("PAYMENT_PROVIDER", "simulation")
        self.PAYDUNYA_MODE = os.getenv("PAYDUNYA_MODE", "test")  # test | live
        self.PAYDUNYA_MASTER_KEY = os.getenv("PAYDUNYA_MASTER_KEY", "")
        self.PAYDUNYA_PRIVATE_KEY = os.getenv("PAYDUNYA_PRIVATE_KEY", "")
        self.PAYDUNYA_TOKEN = os.getenv("PAYDUNYA_TOKEN", "")

        # Serveur GPU Cons Y-GPU (readme_cons §11) : validation des produits (texte + images) et rédaction des
        # descriptions par le modèle de conversation propre à Y-Shops. Sans Y-GPU : moteur local de repli.
        self.YGPU_ENABLED = _bool("YGPU_ENABLED", False)
        self.YGPU_BASE_URL = (os.getenv("YGPU_BASE_URL") or "").rstrip("/")
        self.YGPU_API_KEY = os.getenv("YGPU_API_KEY", "")
        self.YGPU_CALLBACK_SECRET = os.getenv("YGPU_CALLBACK_SECRET", "")
        self.YGPU_MEDIA_BASE_URL = (os.getenv("YGPU_MEDIA_BASE_URL") or "").rstrip("/")
        self.YGPU_VALIDATION_TIMEOUT = float(os.getenv("YGPU_VALIDATION_TIMEOUT", "30") or 30)
        self.YGPU_CONVERSATION_TIMEOUT = float(os.getenv("YGPU_CONVERSATION_TIMEOUT", "60") or 60)
        self.YGPU_USER_AGENT = "Y-Shops/1"
        # Socle Cons : versions minimales des clients (§24), langues proposées (§33).
        self.MIN_CLIENT_VERSIONS = os.getenv("MIN_CLIENT_VERSIONS", "")
        self.LANGUAGES = os.getenv("LANGUAGES", "fr,en")
        # Relations ArangoDB (§35) : vide = projection désactivée (tests, développement sans ArangoDB).
        self.ARANGO_URL = (os.getenv("ARANGO_URL") or "").rstrip("/")
        self.ARANGO_DB = os.getenv("ARANGO_DB", "yshops")
        self.ARANGO_USER = os.getenv("ARANGO_USER", "root")
        self.ARANGO_PASSWORD = os.getenv("ARANGO_PASSWORD", "")
        # Jeton des appels serveur à serveur (métriques, tâches internes)
        self.SERVICE_TOKEN = os.getenv("YSHOPS_SERVICE_TOKEN", "")

        self.KAFKA_BROKERS = os.getenv("KAFKA_BROKERS", "")

        # Compte administrateur initial
        self.ADMIN_USER = os.getenv("DASH_USER", "")
        self.ADMIN_PASSWORD = os.getenv("DASH_PWD", "")
        self.ADMIN_EMAIL = os.getenv("DASH_EMAIL", "")
        self.ADMIN_PHONE = os.getenv("DASH_PHONE", "")
        self.ADMIN_NAME = os.getenv("DASH_NOM", "")

        self.SEED_DEMO = _bool("SEED_DEMO", self.ENV == "development")
        # Nombre de proxys de confiance devant l'application (0 = exposée directement).
        self.TRUSTED_PROXY_COUNT = int(os.getenv("TRUSTED_PROXY_COUNT", "0") or 0)
        self.TESTING = False
        self.MAX_CONTENT_LENGTH = 16 * 1024 * 1024
        self.SESSION_COOKIE_HTTPONLY = True
        self.SESSION_COOKIE_SAMESITE = "Lax"
        self.SESSION_COOKIE_SECURE = _bool("SESSION_COOKIE_SECURE", self.ENV == "production")
        self.WTF_CSRF_TIME_LIMIT = None

        for key, value in overrides.items():
            setattr(self, key, value)

    def as_dict(self):
        return {k: v for k, v in self.__dict__.items() if k.isupper()}
