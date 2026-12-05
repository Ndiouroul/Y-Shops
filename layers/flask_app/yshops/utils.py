import hashlib
import json
import re
import secrets
import unicodedata
import uuid
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP


class DomainError(ValueError):
    """Erreur métier présentée telle quelle à l'utilisateur."""

    status = 400


class NotFound(DomainError):
    status = 404


class Forbidden(DomainError):
    status = 403


class Conflict(DomainError):
    status = 409


def utcnow():
    # Datetimes naïfs en UTC : comportement identique SQLite / PostgreSQL.
    return datetime.now(timezone.utc).replace(tzinfo=None)


def new_id(prefix=""):
    return f"{prefix}{uuid.uuid4().hex[:16]}"


def token(nbytes=32):
    return secrets.token_urlsafe(nbytes)


def sha256(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def slugify(value, fallback="boutique"):
    value = unicodedata.normalize("NFKD", value or "").encode("ascii", "ignore").decode("ascii")
    value = re.sub(r"[^a-zA-Z0-9\s-]", "", value).strip().lower()
    value = re.sub(r"[\s_-]+", "-", value).strip("-")
    return value[:60] or fallback


def money(value):
    """Montant en FCFA, arrondi à 2 décimales (les sous-unités servent aux tarifs IA)."""
    if value is None or value == "":
        return Decimal("0")
    try:
        return Decimal(str(value).replace(" ", "").replace(",", ".")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except Exception:
        raise DomainError("Montant invalide.")


def positive_int(value, field="Quantité", minimum=0):
    try:
        number = int(str(value).strip())
    except Exception:
        raise DomainError(f"{field} invalide.")
    if number < minimum:
        raise DomainError(f"{field} doit être supérieur ou égal à {minimum}.")
    return number


def canonical_json(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)


def fcfa(value):
    try:
        amount = Decimal(value)
    except Exception:
        return f"{value} FCFA"
    if amount == amount.to_integral_value():
        text = f"{int(amount):,}".replace(",", " ")
    else:
        text = f"{amount:,.2f}".replace(",", " ").replace(".", ",")
    return f"{text} FCFA"


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def clean_email(value):
    email = (value or "").strip().lower()
    if not EMAIL_RE.match(email):
        raise DomainError("Adresse email invalide.")
    return email


def clean_phone(value, required=False):
    phone = re.sub(r"[^\d+]", "", value or "")
    if required and len(phone) < 8:
        raise DomainError("Numéro de téléphone invalide.")
    return phone
