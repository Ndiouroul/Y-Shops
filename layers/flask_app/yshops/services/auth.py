"""Identité : inscription avec vérification email, connexion, récupération du mot de passe."""
import logging
import re
from datetime import timedelta

from sqlalchemy import func, or_, select
from werkzeug.security import check_password_hash, generate_password_hash

from ..db import Session
from ..models import PasswordReset, ShopMember, SignupRequest, User
from ..utils import DomainError, clean_email, clean_phone, sha256, token, utcnow
from . import mailer
from .common import audit, emit

log = logging.getLogger(__name__)

ACCOUNT_TYPES = {
    "merchant": "Commerçant",
    "supplier": "Fournisseur",
    "wholesaler": "Grossiste",
    "reseller": "Revendeur",
}
SIGNUP_TTL = timedelta(hours=24)
RESET_TTL = timedelta(hours=1)
PSEUDO_RE = re.compile(r"^[A-Za-z0-9_.-]{3,40}$")


def _validate_password(pwd, pwd2):
    if len(pwd or "") < 8:
        raise DomainError("Le mot de passe doit contenir au moins 8 caractères.")
    if not re.search(r"[A-Za-z]", pwd) or not re.search(r"\d", pwd):
        raise DomainError("Le mot de passe doit contenir des lettres et des chiffres.")
    if pwd != pwd2:
        raise DomainError("Les mots de passe ne correspondent pas.")


def _user_by_login(identifier):
    ident = (identifier or "").strip().lower()
    return Session.scalar(select(User).where(or_(func.lower(User.email) == ident, func.lower(User.pseudo) == ident)))


def request_signup(email, pseudo, account_type, base_url):
    email = clean_email(email)
    pseudo = (pseudo or "").strip()
    if not PSEUDO_RE.match(pseudo):
        raise DomainError("Le pseudo doit contenir 3 à 40 caractères (lettres, chiffres, . _ -).")
    if account_type not in ACCOUNT_TYPES:
        raise DomainError("Type de compte invalide.")
    if Session.scalar(select(User).where(func.lower(User.email) == email)):
        raise DomainError("Un compte existe déjà avec cet email.")
    if Session.scalar(select(User).where(func.lower(User.pseudo) == pseudo.lower())):
        raise DomainError("Ce pseudo est déjà utilisé.")

    raw = token()
    # Une seule demande en attente par email : on la renouvelle.
    req = Session.scalar(select(SignupRequest).where(SignupRequest.email == email, SignupRequest.status == "pending"))
    if not req:
        req = SignupRequest(email=email)
        Session.add(req)
    req.pseudo, req.account_type = pseudo, account_type
    req.token_hash = sha256(raw)
    req.expires_at = utcnow() + SIGNUP_TTL
    Session.flush()
    link = f"{base_url.rstrip('/')}/inscription/confirmation/{raw}"
    mailer.send_email(email, "Confirmez votre inscription sur Y-Shops", "signup",
                      pseudo=pseudo, link=link, text=f"Confirmez votre inscription : {link}")
    return req, raw


RESEND_COOLDOWN = timedelta(minutes=2)


def _resend_signup(req, base_url):
    """Nouveau lien pour une inscription encore en attente (lien expiré ou jamais reçu). Silencieux ;
    au plus un envoi toutes les 2 minutes par demande ; l'ancien lien cesse de fonctionner."""
    if req is None or req.status != "pending":
        return False
    if Session.scalar(select(User.id).where(func.lower(User.email) == req.email.lower())):
        return False  # compte déjà créé entre-temps
    if req.expires_at and req.expires_at - SIGNUP_TTL > utcnow() - RESEND_COOLDOWN:
        return False
    raw = token()
    req.token_hash = sha256(raw)
    req.expires_at = utcnow() + SIGNUP_TTL
    Session.flush()
    link = f"{base_url.rstrip('/')}/inscription/confirmation/{raw}"
    mailer.send_email(req.email, "Confirmez votre inscription sur Y-Shops", "signup",
                      pseudo=req.pseudo, link=link, text=f"Confirmez votre inscription : {link}")
    return True


def resend_signup_from_token(raw_token, base_url):
    """Depuis un lien expiré : le nouveau lien part à l'adresse de la demande, jamais ailleurs."""
    req = Session.scalar(select(SignupRequest).where(SignupRequest.token_hash == sha256(raw_token or "")))
    return _resend_signup(req, base_url)


def resend_signup_by_email(email, base_url):
    """« Je n'ai pas reçu mon lien » : nouvel envoi si une inscription attend sa confirmation pour cette adresse."""
    email = clean_email(email)
    req = Session.scalar(select(SignupRequest).where(SignupRequest.email == email, SignupRequest.status == "pending"))
    return _resend_signup(req, base_url)


def get_signup(raw_token):
    req = Session.scalar(select(SignupRequest).where(SignupRequest.token_hash == sha256(raw_token or "")))
    if not req:
        raise DomainError("Lien de confirmation invalide.")
    if req.status != "pending":
        raise DomainError("Cette inscription a déjà été finalisée.")
    if req.expires_at < utcnow():
        raise DomainError("Ce lien a expiré. Demandez-en un nouveau ci-dessous.")
    return req


def complete_signup(raw_token, form):
    req = get_signup(raw_token)
    first = (form.get("first_name") or "").strip()
    last = (form.get("last_name") or "").strip()
    if not first or not last:
        raise DomainError("Le nom et le prénom sont obligatoires.")
    phone = clean_phone(form.get("phone"), required=True)
    _validate_password(form.get("password"), form.get("password2"))
    if Session.scalar(select(User).where(func.lower(User.pseudo) == req.pseudo.lower())):
        raise DomainError("Ce pseudo vient d'être pris. Recommencez avec un autre pseudo.")
    user = User(email=req.email, pseudo=req.pseudo, first_name=first[:80], last_name=last[:80], phone=phone,
                account_type=req.account_type, password_hash=generate_password_hash(form["password"]),
                email_verified_at=utcnow())
    Session.add(user)
    req.status, req.completed_at = "completed", utcnow()
    Session.flush()
    attach_invitations(user)
    audit(user.id, "user.created", "user", user.id)
    emit("user.created", user_id=user.id, account_type=user.account_type)
    return user


def attach_invitations(user):
    """Active les invitations de personnel envoyées à cet email."""
    for m in Session.scalars(select(ShopMember).where(ShopMember.invite_email == user.email,
                                                      ShopMember.status == "invited")):
        m.user_id, m.status = user.id, "active"


def authenticate(identifier, password):
    """Connexion par nom d'utilisateur (pseudo) uniquement ; l'email ne sert qu'aux liens de validation."""
    user = Session.scalar(select(User).where(func.lower(User.pseudo) == (identifier or "").strip().lower()))
    if not user or not check_password_hash(user.password_hash, password or ""):
        audit(user.id if user else None, "auth.failed", "user", user.id if user else "", login=(identifier or "")[:60])
        raise DomainError("Identifiants incorrects.")
    if user.status != "active":
        raise DomainError("Ce compte est suspendu. Contactez le support Y-Shops.")
    user.last_login_at = utcnow()
    attach_invitations(user)
    audit(user.id, "auth.login", "user", user.id)
    return user


def request_password_reset(identifier, base_url):
    """Toujours silencieux pour ne pas révéler l'existence d'un compte."""
    user = _user_by_login(identifier)
    if not user:
        return None
    raw = token()
    Session.add(PasswordReset(user_id=user.id, token_hash=sha256(raw), expires_at=utcnow() + RESET_TTL))
    link = f"{base_url.rstrip('/')}/mot-de-passe/reinitialiser/{raw}"
    mailer.send_email(user.email, "Réinitialisation de votre mot de passe Y-Shops", "reset",
                      pseudo=user.pseudo, link=link, text=f"Réinitialisez votre mot de passe : {link}")
    return raw


def get_reset(raw_token):
    reset = Session.scalar(select(PasswordReset).where(PasswordReset.token_hash == sha256(raw_token or "")))
    if not reset or reset.used_at or reset.expires_at < utcnow():
        raise DomainError("Lien de réinitialisation invalide ou expiré.")
    return reset


def reset_password(raw_token, pwd, pwd2):
    reset = get_reset(raw_token)
    _validate_password(pwd, pwd2)
    user = Session.get(User, reset.user_id)
    user.password_hash = generate_password_hash(pwd)
    reset.used_at = utcnow()
    audit(user.id, "auth.password_reset", "user", user.id)
    from .messaging import notify
    notify(user.id, "security", "Votre mot de passe a été modifié",
           "Si vous n'êtes pas à l'origine de ce changement, contactez immédiatement le support.",
           channels=("inapp", "email"))
    return user


def change_password(user, current, pwd, pwd2):
    if not check_password_hash(user.password_hash, current or ""):
        raise DomainError("Mot de passe actuel incorrect.")
    _validate_password(pwd, pwd2)
    user.password_hash = generate_password_hash(pwd)
    audit(user.id, "auth.password_changed", "user", user.id)


def update_profile(user, form):
    first = (form.get("first_name") or "").strip()
    last = (form.get("last_name") or "").strip()
    if not first or not last:
        raise DomainError("Le nom et le prénom sont obligatoires.")
    phone = clean_phone(form.get("phone"), required=True)
    if phone != user.phone:
        user.phone_verified = False
    user.first_name, user.last_name, user.phone = first[:80], last[:80], phone
    if form.get("account_type") in ACCOUNT_TYPES:
        user.account_type = form["account_type"]


def ensure_admin(cfg):
    """Crée le compte administrateur défini dans l'environnement (DASH_*)."""
    if not cfg.get("ADMIN_USER") or not cfg.get("ADMIN_PASSWORD") or not cfg.get("ADMIN_EMAIL"):
        return None
    by_email = _user_by_login(cfg["ADMIN_EMAIL"])
    by_pseudo = _user_by_login(cfg["ADMIN_USER"])
    if by_email:
        # Seul le compte possédant l'email administrateur (vérifié à l'inscription) est promu.
        if not by_email.is_admin:
            by_email.is_admin = True
        return by_email
    if by_pseudo:
        # Pseudo déjà pris par un autre email : on ne promeut jamais ce compte.
        log.warning("Pseudo administrateur déjà utilisé par un autre compte : administrateur non créé.")
        return None
    names = (cfg.get("ADMIN_NAME") or "Administrateur").split(" ", 1)
    user = User(email=cfg["ADMIN_EMAIL"].lower(), pseudo=cfg["ADMIN_USER"], first_name=names[0],
                last_name=names[1] if len(names) > 1 else "", phone=clean_phone(cfg.get("ADMIN_PHONE")),
                password_hash=generate_password_hash(cfg["ADMIN_PASSWORD"]), is_admin=True,
                email_verified_at=utcnow())
    Session.add(user)
    return user


TIMEZONES = ("Africa/Dakar", "Africa/Abidjan", "Africa/Bamako", "Africa/Conakry", "Africa/Nouakchott",
             "Africa/Banjul", "Africa/Lagos", "Africa/Casablanca", "Europe/Paris", "Europe/London",
             "America/New_York", "UTC")


def set_regional(user, language, timezone, languages_config):
    """Langue et fuseau préférés (readme_cons §33) ; stockage interne toujours en UTC."""
    from ..socle import regional
    if language not in regional.available(languages_config):
        raise DomainError("Langue non disponible.")
    if timezone not in TIMEZONES:
        raise DomainError("Fuseau horaire non pris en charge.")
    before = {"language": user.language, "timezone": user.timezone}
    user.language, user.timezone = language, timezone
    audit(user.id, "account.regional_updated", "user", user.id, before=before,
          after={"language": language, "timezone": timezone})
