"""Paiements entrants (PayDunya ou simulation).

Règles :
- un service n'est activé qu'après confirmation vérifiée côté serveur ;
- une même confirmation reçue plusieurs fois ne produit qu'un seul effet (idempotence).
La gestion des GPU (allocation, rémunération, retraits) relève entièrement de Y-GPU.
"""
import logging
from decimal import Decimal

import requests
from flask import current_app, url_for
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..db import Session
from ..models import Payment, PaymentEvent, Subscription, User
from ..utils import DomainError, NotFound, money, token, utcnow
from .common import audit, emit

log = logging.getLogger("yshops.payments")


# ------------------------------------------------------------------ prestataires
class SimulationProvider:
    """Prestataire de développement : la page de paiement simulée confirme côté serveur."""
    name = "simulation"

    def create(self, payment):
        payment.provider_token = f"sim_{token(12)}"
        return url_for("dashboard.payment_simulate", reference=payment.reference)

    def confirm(self, payment):
        return {"status": payment.raw.get("simulated_status", "pending"), "amount": payment.amount_due, "method": "simulation"}


class PayDunyaProvider:
    """API PayDunya « checkout-invoice » (à valider avec la documentation et le compte marchand)."""
    name = "paydunya"

    def _base(self):
        mode = current_app.config.get("PAYDUNYA_MODE", "test")
        return "https://app.paydunya.com/api/v1" if mode == "live" else "https://app.paydunya.com/sandbox-api/v1"

    def _headers(self):
        cfg = current_app.config
        if not (cfg.get("PAYDUNYA_MASTER_KEY") and cfg.get("PAYDUNYA_PRIVATE_KEY") and cfg.get("PAYDUNYA_TOKEN")):
            raise DomainError("Le paiement en ligne n'est pas configuré (clés PayDunya manquantes).")
        return {"Content-Type": "application/json", "PAYDUNYA-MASTER-KEY": cfg["PAYDUNYA_MASTER_KEY"],
                "PAYDUNYA-PRIVATE-KEY": cfg["PAYDUNYA_PRIVATE_KEY"], "PAYDUNYA-TOKEN": cfg["PAYDUNYA_TOKEN"]}

    def create(self, payment):
        base_url = current_app.config.get("PUBLIC_BASE_URL") or ""
        body = {
            "invoice": {"total_amount": int(payment.amount_due), "description": payment.description[:200]},
            "store": {"name": "Y-Shops"},
            "custom_data": {"reference": payment.reference},
            "actions": {
                "return_url": base_url + url_for("dashboard.payment_return", reference=payment.reference),
                "cancel_url": base_url + url_for("dashboard.payment_return", reference=payment.reference, cancelled=1),
                "callback_url": base_url + url_for("api.paydunya_ipn"),
            },
        }
        resp = requests.post(f"{self._base()}/checkout-invoice/create", json=body, headers=self._headers(), timeout=20)
        data = resp.json()
        if data.get("response_code") != "00":
            log.error("PayDunya create refusé : %s", data.get("response_text"))
            raise DomainError("Le prestataire de paiement a refusé la demande. Réessayez plus tard.")
        payment.provider_token = data["token"]
        return data["response_text"]

    def confirm(self, payment):
        resp = requests.get(f"{self._base()}/checkout-invoice/confirm/{payment.provider_token}", headers=self._headers(), timeout=20)
        data = resp.json()
        if data.get("response_code") != "00":
            return {"status": "pending"}
        invoice = data.get("invoice") or {}
        custom = data.get("custom_data") or {}
        if custom.get("reference") and custom["reference"] != payment.reference:
            return {"status": "mismatch"}
        return {"status": data.get("status", "pending"), "amount": money(invoice.get("total_amount", 0)),
                "method": (data.get("customer") or {}).get("payment_method", "") or "paydunya"}


def provider():
    return PayDunyaProvider() if current_app.config.get("PAYMENT_PROVIDER") == "paydunya" else SimulationProvider()


# ------------------------------------------------------------------ cycle de paiement
def start_payment(user, purpose, purpose_id, amount, description):
    amount = money(amount)
    if amount <= 0:
        raise DomainError("Montant invalide.")
    payment = Payment(user_id=user.id, reference=f"YSP-{utcnow():%y%m%d}-{token(4).upper().replace('-', 'X').replace('_', 'Y')}",
                      purpose=purpose, purpose_id=purpose_id, description=description, amount=amount,
                      gpu_credit_used=Decimal("0"), amount_due=amount, provider=provider().name,
                      currency=current_app.config.get("CURRENCY", "XOF"), raw={})
    Session.add(payment)
    Session.flush()
    payment.checkout_url = provider().create(payment)
    audit(user.id, "payment.started", "payment", payment.id, amount=str(amount), purpose=purpose)
    return payment


def complete_payment(payment, event_key, method="", raw=None):
    """Idempotent : la même confirmation (event_key) n'est jamais traitée deux fois."""
    session = Session()
    try:
        with session.begin_nested():
            session.add(PaymentEvent(payment_id=payment.id, event_key=event_key, status="completed", payload=raw or {}))
            session.flush()
    except IntegrityError:
        return payment
    Session.execute(select(Payment.id).where(Payment.id == payment.id).with_for_update())
    Session.refresh(payment)
    if payment.status == "completed":
        return payment
    if payment.status not in ("pending",):
        log.warning("Confirmation reçue pour le paiement %s au statut %s", payment.reference, payment.status)
        return payment
    payment.status, payment.confirmed_at, payment.method = "completed", utcnow(), method or payment.method
    payment.receipt_number = f"FAC-{payment.confirmed_at:%Y%m}-{payment.id[-6:].upper()}"
    _fulfill(payment)
    user = Session.get(User, payment.user_id)
    from . import mailer
    from .messaging import notify
    mailer.send_email(user.email, f"Reçu de paiement {payment.receipt_number}", "receipt", kind="payment",
                      number=payment.receipt_number, amount=payment.amount, due=payment.amount_due, user=user, label=payment.description, date=payment.confirmed_at,
                      text=f"Paiement de {payment.amount} FCFA confirmé.")
    notify(user.id, "finance", "Paiement confirmé", f"{payment.description} — {payment.amount} FCFA.",
           link="/dashboard/paiements")
    emit("payment.confirmed", payment_id=payment.id, reference=payment.reference, amount=str(payment.amount))
    audit(user.id, "payment.completed", "payment", payment.id)
    return payment


def fail_payment(payment, event_key, reason="cancelled"):
    session = Session()
    try:
        with session.begin_nested():
            session.add(PaymentEvent(payment_id=payment.id, event_key=event_key, status=reason, payload={}))
            session.flush()
    except IntegrityError:
        return payment
    if payment.status != "pending":
        return payment
    payment.status = "failed" if reason == "failed" else "cancelled"
    if payment.purpose == "subscription":
        sub = Session.get(Subscription, payment.purpose_id)
        if sub and sub.status == "pending_payment":
            sub.status = "cancelled"
    from .messaging import notify
    notify(payment.user_id, "finance", "Paiement non abouti",
           f"{payment.description} : le paiement n'a pas été confirmé. Aucun service n'a été activé ; vous pouvez réessayer.",
           link="/dashboard/abonnements")
    emit("payment.failed", payment_id=payment.id)
    return payment


def _fulfill(payment):
    if payment.purpose == "subscription":
        from .packages import activate_subscription
        sub = Session.get(Subscription, payment.purpose_id)
        if sub:
            sub.payment_id = payment.id
            activate_subscription(sub)
    elif payment.purpose == "ai_statement":
        from .ai import mark_statement_paid
        mark_statement_paid(payment.user_id, payment.purpose_id, payment.id)


def verify_with_provider(payment):
    """Interroge le prestataire (source fiable) et applique le résultat."""
    if payment.status != "pending":
        return payment
    prov = PayDunyaProvider() if payment.provider == "paydunya" else SimulationProvider()
    result = prov.confirm(payment)
    status = result.get("status")
    if status == "completed":
        if money(result.get("amount", 0)) != money(payment.amount_due):
            log.error("Montant incohérent pour %s", payment.reference)
            return payment
        complete_payment(payment, f"{prov.name}:{payment.provider_token}:completed", method=result.get("method", ""), raw=result)
    elif status in ("cancelled", "failed"):
        fail_payment(payment, f"{prov.name}:{payment.provider_token}:{status}", reason=status)
    return payment


def get_for_user(reference, user):
    payment = Session.scalar(select(Payment).where(Payment.reference == reference))
    # Même réponse si le paiement n'existe pas ou appartient à un autre : aucune énumération possible.
    if not payment or (payment.user_id != user.id and not user.is_admin):
        raise NotFound("Paiement introuvable.")
    return payment


def payments_for(user_id):
    return Session.scalars(select(Payment).where(Payment.user_id == user_id).order_by(Payment.created_at.desc())).all()
