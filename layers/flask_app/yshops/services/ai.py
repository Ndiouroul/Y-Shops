"""Services IA facturés à l'usage (postpayés) via Workshop Cloud.

- Génération : 0,20 FCFA par mot effectivement généré.
- Validation : 50 FCFA par validation.
- Une tentative échouée n'est jamais facturée ; chaque requête a un identifiant
  unique pour éviter les doubles débits.
Sans WORKSHOP_URL, un moteur local de repli (règles + gabarits) est utilisé.
"""
import logging
import re
from decimal import Decimal

import requests
from flask import current_app
from sqlalchemy import func, select

from ..db import Session
from ..models import AIUsage, Payment
from ..utils import DomainError, money, new_id, utcnow
from .common import audit, emit

log = logging.getLogger("yshops.ai")
PRICE_PER_WORD = Decimal("0.20")
PRICE_VALIDATION = Decimal("50")


def _period(dt=None):
    return (dt or utcnow()).strftime("%Y-%m")


def count_words(text):
    return len(re.findall(r"\b[\w'’-]+\b", text or "", flags=re.UNICODE))


def _workshop(task, payload):
    cfg = current_app.config
    resp = requests.post(f"{cfg['WORKSHOP_URL']}/api/v1/tasks/{task}", json=payload,
                         headers={"Authorization": f"Bearer {cfg.get('WORKSHOP_TOKEN', '')}"}, timeout=60)
    resp.raise_for_status()
    return resp.json()


def _local_description(product):
    name = product.get("name", "Ce produit").strip()
    brand = product.get("brand", "").strip()
    category = product.get("category", "").strip()
    keywords = product.get("keywords", "").strip()
    parts = [f"Découvrez {name}{' de ' + brand if brand else ''}, "
             f"{'une référence de notre rayon ' + category.lower() if category else 'un article sélectionné avec soin'} "
             "pour répondre à vos besoins du quotidien."]
    if keywords:
        parts.append(f"Points forts : {keywords}.")
    parts.append("Qualité contrôlée, disponibilité confirmée par la boutique et conseils personnalisés sur demande.")
    parts.append("Commandez en toute simplicité et retirez votre achat en boutique ou faites-vous livrer.")
    return " ".join(parts)


def _record(user, shop_id, kind, request_id, words, cost, status, engine, result):
    usage = AIUsage(request_id=request_id, user_id=user.id, shop_id=shop_id, kind=kind, words=words,
                    cost=cost, status=status, engine=engine, result=result, statement_period=_period())
    Session.add(usage)
    Session.flush()
    if status == "succeeded":
        emit("gpu.job.completed", request_id=request_id, kind=kind, user_id=user.id, cost=str(cost))
    return usage


def generate_description(user, shop, product_fields, request_id=None):
    request_id = request_id or new_id("req_")
    existing = Session.scalar(select(AIUsage).where(AIUsage.request_id == request_id))
    if existing:
        return existing
    engine = "workshop" if current_app.config.get("WORKSHOP_URL") else "local"
    try:
        if engine == "workshop":
            data = _workshop("generate", {"request_id": request_id, "kind": "product_description",
                                          "input": product_fields, "lang": "fr"})
            text = (data.get("text") or "").strip()
        else:
            text = _local_description(product_fields)
        if not text:
            raise RuntimeError("réponse vide")
    except Exception as exc:
        log.warning("Échec génération IA %s : %s", request_id, exc)
        _record(user, shop.id if shop else None, "generation", request_id, 0, Decimal("0"), "failed", engine, {"error": str(exc)[:200]})
        raise DomainError("Le service de génération est momentanément indisponible. Aucun montant n'a été facturé.")
    words = count_words(text)
    cost = money(PRICE_PER_WORD * words)
    usage = _record(user, shop.id if shop else None, "generation", request_id, words, cost, "succeeded", engine, {"text": text})
    audit(user.id, "ai.generation", "ai_usage", usage.id, words=words)
    return usage


def validate_product_ai(user, shop, product, request_id=None):
    """Validation approfondie facturée (cohérence image/description, contenu)."""
    from .products import validate
    request_id = request_id or new_id("req_")
    existing = Session.scalar(select(AIUsage).where(AIUsage.request_id == request_id))
    if existing:
        return existing
    engine = "workshop" if current_app.config.get("WORKSHOP_URL") else "local"
    try:
        if engine == "workshop":
            data = _workshop("validate", {"request_id": request_id, "kind": "product",
                                          "input": {"name": product.name, "description": product.description,
                                                    "price": str(product.price), "images": product.images}})
            issues = data.get("issues") or []
        else:
            issues = validate(product)
            words = count_words(product.description)
            if product.images and words and words < 8:
                issues.append({"code": "COHERENCE", "severity": "warning",
                               "message": "Description trop succincte pour vérifier la cohérence avec les photos."})
    except Exception as exc:
        log.warning("Échec validation IA %s : %s", request_id, exc)
        _record(user, shop.id, "validation", request_id, 0, Decimal("0"), "failed", engine, {"error": str(exc)[:200]})
        raise DomainError("Le service de validation est momentanément indisponible. Aucun montant n'a été facturé.")
    product.validation = {"issues": issues, "at": utcnow().isoformat(), "engine": f"IA ({engine})"}
    usage = _record(user, shop.id, "validation", request_id, 0, PRICE_VALIDATION, "succeeded", engine, {"issues": issues})
    audit(user.id, "ai.validation", "product", product.id)
    return usage


def statement(user_id, period=None):
    period = period or _period()
    rows = Session.execute(select(AIUsage.kind, func.count(), func.coalesce(func.sum(AIUsage.words), 0),
                                  func.coalesce(func.sum(AIUsage.cost), 0))
                           .where(AIUsage.user_id == user_id, AIUsage.statement_period == period, AIUsage.status == "succeeded")
                           .group_by(AIUsage.kind)).all()
    data = {"period": period, "generation": {"count": 0, "words": 0, "cost": Decimal("0")},
            "validation": {"count": 0, "cost": Decimal("0")}}
    for kind, n, words, cost in rows:
        data[kind] = {"count": n, "words": int(words), "cost": Decimal(cost).quantize(Decimal("0.01"))}
    data["total"] = data["generation"]["cost"] + data["validation"]["cost"]
    paid = Session.scalar(select(Payment).where(Payment.user_id == user_id, Payment.purpose == "ai_statement",
                                                Payment.purpose_id == period, Payment.status == "completed"))
    data["paid"] = bool(paid)
    return data


def periods(user_id):
    return [p for (p,) in Session.execute(select(AIUsage.statement_period).where(AIUsage.user_id == user_id)
                                          .group_by(AIUsage.statement_period).order_by(AIUsage.statement_period.desc()))]


def usage_history(user_id, limit=100):
    return Session.scalars(select(AIUsage).where(AIUsage.user_id == user_id).order_by(AIUsage.created_at.desc()).limit(limit)).all()


def mark_statement_paid(user_id, period, payment_id):
    audit(user_id, "ai.statement_paid", "statement", period, payment_id=payment_id)


def monthly_statements(previous_period):
    """Notifie chaque utilisateur de son relevé IA du mois écoulé."""
    from .messaging import notify
    users = [u for (u,) in Session.execute(select(AIUsage.user_id).where(AIUsage.statement_period == previous_period,
                                                                         AIUsage.status == "succeeded").group_by(AIUsage.user_id))]
    for uid in users:
        st = statement(uid, previous_period)
        notify(uid, "finance", f"Relevé IA {previous_period} : {st['total']} FCFA",
               f"{st['generation']['words']} mots générés, {st['validation']['count']} validation(s).",
               link=f"/dashboard/ia?periode={previous_period}", channels=("inapp", "email"),
               dedup_key=f"ai-statement:{uid}:{previous_period}")
    return len(users)
