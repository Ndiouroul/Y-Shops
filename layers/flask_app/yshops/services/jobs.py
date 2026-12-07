"""Tâches planifiées (worker `python -m yshops.worker` ou `flask --app main_flask yshops tick`)."""
import logging
from datetime import timedelta

from sqlalchemy import select

from ..db import Session
from ..models import OutboxEvent
from ..utils import utcnow
from . import accounting, ai, packages
from .common import claim_job

log = logging.getLogger("yshops.jobs")


def tick(now=None):
    """Exécution idempotente : peut tourner chaque minute sans effet double."""
    now = now or utcnow()
    report = {"expirations": packages.process_expirations(now)}
    Session.commit()

    yesterday = accounting.local_today() - timedelta(days=1)
    if claim_job(f"daily_closure:{yesterday.isoformat()}"):
        report["closures"] = accounting.close_all_shops(yesterday)
        Session.commit()

    first_of_month = now.replace(day=1)
    previous_period = (first_of_month - timedelta(days=1)).strftime("%Y-%m")
    if claim_job(f"ai_statements:{previous_period}"):
        report["ai_statements"] = ai.monthly_statements(previous_period)
        Session.commit()

    report["ai_validations"] = _safe(ai.advance_pending)
    Session.commit()
    from . import transit
    report["transit"] = _safe(transit.process_pending)
    Session.commit()
    report["published_events"] = publish_outbox()
    Session.commit()
    # Socle Cons : sauvegardes chiffrées (§26), relations ArangoDB (§35).
    from . import graph, platform
    report["backups"] = _safe(platform.scheduled)
    Session.commit()
    report["graph"] = _safe(graph.sync)
    return report


def _safe(fn):
    """Une étape en échec n'empêche pas les suivantes (journalisée, nouvel essai au tick suivant)."""
    try:
        return fn()
    except Exception as exc:
        Session.rollback()
        log.exception("Étape %s en échec", getattr(fn, "__qualname__", fn))
        return f"erreur : {type(exc).__name__}"


_producer = None


def _kafka():
    global _producer
    from flask import current_app
    brokers = current_app.config.get("KAFKA_BROKERS")
    if not brokers:
        return None
    if _producer is None:
        try:
            from confluent_kafka import Producer
            _producer = Producer({"bootstrap.servers": brokers, "enable.idempotence": True})
        except Exception as exc:  # bibliothèque absente ou broker injoignable
            log.info("Redpanda indisponible : %s", exc)
            return None
    return _producer


def publish_outbox(batch=200):
    """Publie les événements de l'outbox vers Redpanda (topic = préfixe du type)."""
    import json
    producer = _kafka()
    events = Session.scalars(select(OutboxEvent).where(OutboxEvent.published_at.is_(None))
                             .order_by(OutboxEvent.created_at).limit(batch)).all()
    if not events:
        return 0
    if producer is None:
        return 0
    from types import SimpleNamespace
    from ..socle import events as cons_events
    for ev in events:
        ev.attempts += 1
        try:
            topic = "yshops." + ev.event_type.split(".")[0]
            payload = ev.payload or {}
            env = cons_events.envelope(SimpleNamespace(
                id=ev.id, event_type=ev.event_type, occurred_at=ev.created_at, payload=payload, seq=None,
                correlation_id=payload.get("correlation_id"),
                entity_id=payload.get("entity_id") or payload.get("product_id") or payload.get("shop_id")
                or payload.get("order_id") or payload.get("request_id")), "y-shops")
            producer.produce(topic, key=ev.id, value=json.dumps(env, default=str))
            ev.published_at = utcnow()
        except Exception as exc:
            log.warning("Publication %s échouée : %s", ev.id, exc)
    producer.flush(10)
    return sum(1 for e in events if e.published_at)
