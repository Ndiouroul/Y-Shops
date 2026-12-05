"""Fonctions transverses : audit, outbox d'événements, verrous de tâches."""
from flask import has_request_context, request
from sqlalchemy.exc import IntegrityError

from ..db import Session
from ..models import AuditLog, JobRun, OutboxEvent


def audit(user_id, action, entity_type="", entity_id="", **details):
    ip = ""
    if has_request_context():
        ip = request.remote_addr or ""
    Session.add(AuditLog(user_id=user_id, action=action, entity_type=entity_type,
                         entity_id=entity_id or "", details=details, ip=ip))


def emit(event_type, **payload):
    """Enregistre un événement métier dans l'outbox (publié vers Redpanda par le worker)."""
    Session.add(OutboxEvent(event_type=event_type, payload=payload))


def claim_job(key):
    """Retourne True si la tâche identifiée par `key` n'a jamais été exécutée."""
    session = Session()
    try:
        with session.begin_nested():
            session.add(JobRun(key=key))
            session.flush()
        return True
    except IntegrityError:
        return False
