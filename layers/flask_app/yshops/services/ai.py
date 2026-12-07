"""Services IA facturés à l'usage (postpayés) via le serveur GPU Cons Y-GPU (readme_cons §11).

- Génération : 0,20 FCFA par mot effectivement généré, par le modèle de conversation **propre à Y-Shops**
  (Qwen3.5-0.8B spécialisable par entraînement complet sur le domaine du commerce).
- Validation : 50 FCFA par validation, par le modèle multimodal de validation (cohérence texte + photos, lues par
  lien signé temporaire) ; analyse asynchrone suivie par le worker, facturée seulement une fois terminée.
- Une tentative échouée n'est jamais facturée ; chaque requête a un identifiant unique (pas de double débit).
Sans Y-GPU (non configuré), un moteur local de repli (règles + gabarits) est utilisé.
"""
import json
import logging
import re
from decimal import Decimal

from flask import current_app
from sqlalchemy import func, select

from ..db import Session
from ..models import AIUsage, Payment, Product
from ..socle import ai_review, ygpu_client
from ..utils import DomainError, money, new_id, utcnow
from .common import audit, emit

log = logging.getLogger("yshops.ai")
PRICE_PER_WORD = Decimal("0.20")
PRICE_VALIDATION = Decimal("50")
BLOCKING = ("CRITICAL", "HIGH")


def _period(dt=None):
    return (dt or utcnow()).strftime("%Y-%m")


def count_words(text):
    return len(re.findall(r"\b[\w'’-]+\b", text or "", flags=re.UNICODE))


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


def _record(user_id, shop_id, kind, request_id, words, cost, status, engine, result):
    usage = AIUsage(request_id=request_id, user_id=user_id, shop_id=shop_id, kind=kind, words=words,
                    cost=cost, status=status, engine=engine, result=result, statement_period=_period())
    Session.add(usage)
    Session.flush()
    if status == "succeeded":
        emit("gpu.job.completed", request_id=request_id, kind=kind, user_id=user_id, cost=str(cost))
    return usage


def generate_description(user, shop, product_fields, request_id=None):
    request_id = request_id or new_id("req_")
    existing = Session.scalar(select(AIUsage).where(AIUsage.request_id == request_id))
    if existing:
        return existing
    engine = "ygpu" if ygpu_client.enabled() else "local"
    try:
        text = ""
        if engine == "ygpu":
            facts = {k: str(product_fields.get(k) or "")[:300] for k in ("name", "brand", "category", "keywords")}
            prompt = ("Rédige en français une description commerciale de 50 à 110 mots pour ce produit d'une boutique "
                      "Y-Shops. N'invente ni caractéristique, ni garantie, ni origine, ni promotion non déclarées. "
                      "Réponds uniquement par la description.\n" + json.dumps(facts, ensure_ascii=False))
            try:
                data = ygpu_client.converse(f"gen-{request_id}", prompt, context={"task": "product_description"},
                                            user=user.id, idempotency=request_id)
                text = str(data.get("reply") or "").strip()[:2000]
            except (ygpu_client.YGPUUnavailable, ygpu_client.YGPURefused) as exc:
                log.info("Génération Y-GPU indisponible (%s) : moteur local", exc)
                engine = "local"
        if engine == "local":
            text = _local_description(product_fields)
        if not text:
            raise RuntimeError("réponse vide")
    except Exception as exc:
        log.warning("Échec génération IA %s : %s", request_id, exc)
        _record(user.id, shop.id if shop else None, "generation", request_id, 0, Decimal("0"), "failed", engine,
                {"error": str(exc)[:200]})
        raise DomainError("Le service de génération est momentanément indisponible. Aucun montant n'a été facturé.")
    words = count_words(text)
    cost = money(PRICE_PER_WORD * words)
    usage = _record(user.id, shop.id if shop else None, "generation", request_id, words, cost, "succeeded", engine,
                    {"text": text})
    audit(user.id, "ai.generation", "ai_usage", usage.id, words=words)
    return usage


# ------------------------------------------------------------------ validation (Y-GPU, asynchrone)
def _entity(product):
    def build():
        entity = {"type": "product", "id": product.id, "version": product.version or 1,
                  "texts": [product.name or "", product.description or ""],
                  "data": {"name": product.name, "brand": product.brand, "price": str(product.price),
                           "category": product.category.name if getattr(product, "category", None) else "",
                           "description": product.description},
                  "images": ai_review.media(product.images or [])}
        context = {"operation": "UPDATE" if product.published_at else "CREATE", "task": "coherence",
                   "domain": "commerce", "project": "y-shops"}
        return entity, context
    return build


def _issues_from(result):
    """Constatations de l'IA → points affichés sur la fiche (avis : la publication reste régie par les règles)."""
    issues = []
    for f in (result.get("findings") or [])[:20]:
        sev = str(f.get("severity") or "MEDIUM").upper()
        issues.append({"code": f"IA_{f.get('category') or 'AUTRE'}", "severity": "error" if sev in BLOCKING else "warning",
                       "message": f.get("description") or "Point signalé par l'analyse IA."})
    if str(result.get("coherence") or "").upper() == "INCOHERENT" and not any(i["severity"] == "error" for i in issues):
        issues.append({"code": "IA_COHERENCE", "severity": "error",
                       "message": "L'analyse IA juge la fiche incohérente avec ses photos ou sa description."})
    return issues


def _apply(usage, product, review):
    """Termine une validation : résultat sur la fiche, facturation, notification."""
    from .products import validate
    res = review.get("result") or {}
    issues = validate(product) + _issues_from(res)
    product.validation = {"issues": issues, "at": utcnow().isoformat(), "engine": "IA (Y-GPU)",
                          "coherence": res.get("coherence"), "confidence": res.get("confidence")}
    usage.status, usage.cost = "succeeded", PRICE_VALIDATION
    usage.result = {"issues": issues, "review": review}
    emit("gpu.job.completed", request_id=usage.request_id, kind="validation", user_id=usage.user_id,
         cost=str(PRICE_VALIDATION))
    audit(usage.user_id, "ai.validation", "product", product.id, coherence=res.get("coherence"))


def validate_product_ai(user, shop, product, request_id=None):
    """Validation approfondie facturée (cohérence image/description, contenu). Renvoie l'usage : « succeeded »
    (résultat immédiat ou moteur local) ou « pending » (analyse en cours chez Y-GPU, terminée par le worker)."""
    from .products import validate
    request_id = request_id or new_id("req_")
    existing = Session.scalar(select(AIUsage).where(AIUsage.request_id == request_id))
    if existing:
        return existing
    if not ygpu_client.enabled():
        issues = validate(product)
        words = count_words(product.description)
        if product.images and words and words < 8:
            issues.append({"code": "COHERENCE", "severity": "warning",
                           "message": "Description trop succincte pour vérifier la cohérence avec les photos."})
        product.validation = {"issues": issues, "at": utcnow().isoformat(), "engine": "IA (local)"}
        usage = _record(user.id, shop.id, "validation", request_id, 0, PRICE_VALIDATION, "succeeded", "local",
                        {"issues": issues})
        audit(user.id, "ai.validation", "product", product.id)
        return usage
    review = ai_review.advance({}, _entity(product), request_id)
    if review.get("state") in ("unavailable", "refused"):
        log.warning("Validation Y-GPU %s impossible : %s", request_id, review.get("error"))
        _record(user.id, shop.id, "validation", request_id, 0, Decimal("0"), "failed", "ygpu",
                {"error": review.get("error", "")[:200]})
        raise DomainError("Le service de validation est momentanément indisponible. Aucun montant n'a été facturé.")
    usage = _record(user.id, shop.id, "validation", request_id, 0, Decimal("0"), "pending", "ygpu",
                    {"review": review, "product_id": product.id})
    if review["state"] == "done":
        _apply(usage, product, review)
    else:
        product.validation = {**(product.validation or {}), "pending": request_id, "engine": "IA (Y-GPU, en cours)"}
    return usage


def advance_pending(limit=20):
    """Worker : suit les validations en cours chez Y-GPU ; facture uniquement celles qui aboutissent."""
    done = 0
    rows = Session.scalars(select(AIUsage).where(AIUsage.kind == "validation", AIUsage.status == "pending")
                           .order_by(AIUsage.created_at).limit(limit)).all()
    for usage in rows:
        result = dict(usage.result or {})
        product = Session.get(Product, result.get("product_id") or "")
        review = ai_review.advance(result.get("review") or {}, _entity(product) if product else lambda: ({}, {}),
                                   usage.request_id)
        result["review"] = review
        usage.result = result
        if product is None or review["state"] in ("refused", "disabled"):
            usage.status, usage.cost = "failed", Decimal("0")
            if product is not None and (product.validation or {}).get("pending") == usage.request_id:
                product.validation = {k: v for k, v in product.validation.items() if k != "pending"}
        elif review["state"] == "done":
            _apply(usage, product, review)
            from .messaging import notify
            notify(usage.user_id, "commerce", f"Validation IA terminée : {product.name}",
                   ai_review.summary(review), link=f"/dashboard/boutiques/{product.shop_id}/produits/{product.id}")
        done += 1
    return done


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
