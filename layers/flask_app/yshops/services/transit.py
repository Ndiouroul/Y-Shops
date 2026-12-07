"""Livraisons Y-Transit (obligatoires pour toute livraison Cons).

Contrat : API partenaires v1 de Y-Transit (``/api/v1``), ``Authorization: Bearer <clé>``, ``Idempotency-Key``,
webhooks signés ``X-YTransit-Signature: t=<ts>,v1=<HMAC-SHA256(secret, ts + "." + corps)>``.

- la boutique ne choisit jamais le livreur : Y-Transit organise la livraison ;
- une commande ne crée jamais deux missions (clé ``yshops-<commande>``) ;
- les événements entrants sont authentifiés, dédupliqués et n'appliquent que des transitions valides ;
- localisation par commune (référentiel national) et adresse complète : aucune coordonnée GPS saisie.
Sans ``YTRANSIT_URL`` / ``YTRANSIT_API_KEY`` la livraison n'est pas proposée (retrait seulement).
"""
import hashlib
import hmac
import json
import logging
import time
from datetime import timedelta
from decimal import Decimal

import requests
from flask import current_app
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..db import Session
from ..models import Order, ShopMember, TransitEvent, TransitMission
from ..utils import DomainError, Forbidden, utcnow
from .common import emit
from .messaging import notify

log = logging.getLogger("yshops.transit")
STATUS_LABELS = {
    "pending": "En attente de transmission", "requested": "Demande reçue par Y-Transit",
    "searching_courier": "Recherche d'un livreur", "courier_assigned": "Livreur affecté",
    "courier_arriving": "Livreur en route vers la boutique", "at_pickup": "Livreur à la boutique",
    "picked_up": "Colis récupéré", "in_transit": "Livraison en cours", "at_destination": "Livreur à destination",
    "delivered": "Livrée", "delivery_failed": "Livraison échouée", "cancelled": "Mission annulée",
    "incident": "Incident", "failed_to_request": "Transmission impossible",
}
FINAL = ("delivered", "delivery_failed", "cancelled")
KNOWN = set(STATUS_LABELS) - {"pending", "failed_to_request"}
MAX_ATTEMPTS = 8
SIGNATURE_TOLERANCE = 300


class TransitUnavailable(Exception):
    """Erreur réseau ou serveur : nouvel essai plus tard (sans doublon grâce à l'idempotence)."""


def configured():
    cfg = current_app.config
    return bool(cfg.get("YTRANSIT_URL") and cfg.get("YTRANSIT_API_KEY"))


def _call(method, path, payload=None, idempotency_key=None):
    cfg = current_app.config
    headers = {"Authorization": f"Bearer {cfg['YTRANSIT_API_KEY']}", "Accept": "application/json"}
    if idempotency_key:
        headers["Idempotency-Key"] = idempotency_key
    try:
        resp = requests.request(method, f"{cfg['YTRANSIT_URL']}/api/v1{path}", json=payload, headers=headers,
                                timeout=float(cfg.get("YTRANSIT_TIMEOUT", 10)))
    except requests.RequestException as exc:
        raise TransitUnavailable(f"réseau : {type(exc).__name__}")
    try:
        data = resp.json()
    except ValueError:
        data = {}
    if resp.status_code >= 500 or resp.status_code == 429:
        raise TransitUnavailable(f"HTTP {resp.status_code}")
    if resp.status_code >= 400:
        err = (data.get("error") or {}) if isinstance(data, dict) else {}
        exc = DomainError(f"Y-Transit : {err.get('message') or 'requête refusée'} (HTTP {resp.status_code}).")
        exc.status = resp.status_code
        raise exc
    return data.get("data") if isinstance(data, dict) and "data" in data else data


# ------------------------------------------------------------------ destination saisie par le client
def check_destination(shop, form):
    """Commune (référentiel national) + adresse complète ; renvoie (adresse, code commune)."""
    from ..socle import senegal
    if not configured():
        raise DomainError("La livraison n'est pas encore disponible : choisissez le retrait en boutique.")
    if not shop.commune_code:
        raise DomainError("Cette boutique n'a pas encore renseigné sa commune : livraison indisponible.")
    found = senegal.resolve(form.get("region"), form.get("department"), form.get("commune_code"))
    if not found:
        raise DomainError("Choisissez la région, le département et la commune de livraison.")
    address = (form.get("address") or "").strip()
    if len(address) < 8:
        raise DomainError("Indiquez l'adresse complète de livraison (quartier, rue, numéro, repère).")
    return address[:255], found[3]


def _payload(order):
    shop = order.shop
    return {"external_reference": order.number,
            "pickup": {"name": shop.name[:120], "address": shop.address, "commune_code": shop.commune_code,
                       "contact_name": shop.name[:120], "contact_phone": shop.phone or shop.whatsapp},
            "dropoff": {"address": order.address, "commune_code": order.commune_code,
                        "contact_name": order.customer_name, "contact_phone": order.customer_phone,
                        "instructions": (order.message or "")[:300]},
            "parcel": {"count": 1, "weight_kg": 2, "description": f"Commande Y-Shops {order.number}"},
            "metadata": {"source": "y-shops", "order_id": order.id, "shop_id": shop.id}}


# ------------------------------------------------------------------ demande de mission
def request_for(order):
    """Crée (une seule fois) la mission puis tente la transmission ; en cas d'échec réseau, nouvel essai."""
    mission = Session.scalar(select(TransitMission).where(TransitMission.order_id == order.id))
    if mission is None:
        try:
            with Session.begin_nested():
                mission = TransitMission(order_id=order.id, shop_id=order.shop_id,
                                         idempotency_key=f"yshops-{order.id}")
                Session.add(mission)
                Session.flush()
        except IntegrityError:
            mission = Session.scalar(select(TransitMission).where(TransitMission.order_id == order.id))
        emit("delivery.requested", order_id=order.id, number=order.number)
    if not mission.external_id and configured():
        send(mission)
    return mission


def send(mission):
    if mission.external_id or mission.status in ("failed_to_request", "cancelled"):
        return mission
    order = Session.get(Order, mission.order_id)
    mission.attempts += 1
    try:
        data = _call("POST", "/deliveries", _payload(order), mission.idempotency_key)
    except TransitUnavailable as exc:
        mission.last_error = str(exc)[:255]
        if mission.attempts >= MAX_ATTEMPTS:
            mission.status = "failed_to_request"
            _alert(order, "Y-Transit injoignable : livraison non transmise.")
        else:
            mission.next_attempt_at = utcnow() + timedelta(minutes=min(30, 2 ** mission.attempts))
        return mission
    except DomainError as exc:
        mission.status, mission.last_error = "failed_to_request", str(exc)[:255]
        _alert(order, f"Livraison refusée par Y-Transit : {exc}")
        return mission
    _absorb(mission, data)
    mission.last_error, mission.next_attempt_at = "", None
    return mission


def _absorb(mission, data):
    if not isinstance(data, dict):
        return None
    if data.get("id") and not mission.external_id:
        mission.external_id = str(data["id"])[:40]
    mission.external_number = str(data.get("number") or mission.external_number)[:30]
    mission.pickup_code = str(data.get("pickup_code") or mission.pickup_code)[:12]
    mission.delivery_code = str(data.get("delivery_code") or mission.delivery_code)[:12]
    if data.get("fee") not in (None, ""):
        try:
            mission.fee = Decimal(str(data["fee"]))
        except ArithmeticError:
            pass
    status = data.get("status")
    if status in KNOWN and status != mission.status and not (mission.status in FINAL and status != "delivered"):
        mission.status = status
        order = Session.get(Order, mission.order_id)
        if status in ("delivered", "delivery_failed", "incident"):
            _alert(order, f"Livraison {order.number} : {STATUS_LABELS[status].lower()}.")
        if order.customer_user_id:
            notify(order.customer_user_id, "order", f"Commande {order.number} : {STATUS_LABELS[status].lower()}",
                   order.shop.name)
        return status
    return None


def _alert(order, title):
    ids = {order.shop.owner_id} | set(Session.scalars(select(ShopMember.user_id).where(
        ShopMember.shop_id == order.shop_id, ShopMember.status == "active")))
    for uid in filter(None, ids):
        notify(uid, "order", title, order.shop.name, link=f"/dashboard/boutiques/{order.shop_id}/commandes")


def mission_of(order):
    return Session.scalar(select(TransitMission).where(TransitMission.order_id == order.id))


def missions_for(orders):
    ids = [o.id for o in orders]
    if not ids:
        return {}
    return {m.order_id: m for m in Session.scalars(select(TransitMission).where(TransitMission.order_id.in_(ids)))}


def cancel_for(order, reason):
    mission = mission_of(order)
    if not mission or mission.status in FINAL:
        return None
    if mission.status in ("picked_up", "in_transit", "at_destination"):
        raise DomainError("Le livreur a déjà récupéré le colis : contactez l'exploitation Y-Transit.")
    if mission.external_id:
        try:
            _call("POST", f"/deliveries/{mission.external_id}/cancel", {"reason": reason[:200]})
        except TransitUnavailable:
            raise DomainError("Y-Transit injoignable : annulation impossible pour le moment.")
    mission.status = "cancelled"
    return mission


# ------------------------------------------------------------------ webhooks Y-Transit
def verify_signature(raw_body, header):
    secret = current_app.config.get("YTRANSIT_WEBHOOK_SECRET") or ""
    if not secret:
        raise Forbidden("Webhooks Y-Transit non configurés.")
    parts = dict(p.split("=", 1) for p in (header or "").split(",") if "=" in p)
    try:
        ts = int(parts.get("t", ""))
    except ValueError:
        raise Forbidden("Signature invalide.")
    if abs(time.time() - ts) > SIGNATURE_TOLERANCE:
        raise Forbidden("Signature expirée.")
    expected = hmac.new(secret.encode(), f"{ts}.".encode() + raw_body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, parts.get("v1", "")):
        raise Forbidden("Signature invalide.")


def handle_webhook(raw_body, header):
    verify_signature(raw_body, header)
    try:
        event = json.loads(raw_body)
        event_id = str(event["id"])[:64]
        delivery = event["data"]["delivery"]
        external_id = str(delivery["id"])[:40]
        status = str(delivery.get("status") or "")[:24]
    except (ValueError, KeyError, TypeError):
        raise DomainError("Événement mal formé.")
    try:
        with Session.begin_nested():
            ev = TransitEvent(event_id=event_id, external_id=external_id, status=status)
            Session.add(ev)
            Session.flush()
    except IntegrityError:
        return "duplicate"
    mission = Session.scalar(select(TransitMission).where(TransitMission.external_id == external_id))
    if mission is None and delivery.get("external_reference"):
        order = Session.scalar(select(Order).where(Order.number == str(delivery["external_reference"])[:20]))
        mission = mission_of(order) if order else None
    if mission is None or status not in KNOWN:
        return "ignored"
    ev.applied = _absorb(mission, delivery) is not None
    return "applied" if ev.applied else "noop"


# ------------------------------------------------------------------ reprise (tâche de fond)
def process_pending():
    """Nouvelles tentatives de transmission et réconciliation des missions silencieuses. Jamais de recréation."""
    if not configured():
        return {"sent": 0, "reconciled": 0}
    now, sent, reconciled = utcnow(), 0, 0
    for m in Session.scalars(select(TransitMission).where(
            TransitMission.external_id.is_(None), TransitMission.status == "pending",
            (TransitMission.next_attempt_at.is_(None)) | (TransitMission.next_attempt_at <= now)).limit(20)):
        send(m)
        sent += 1
    stale = now - timedelta(minutes=15)
    for m in Session.scalars(select(TransitMission).where(
            TransitMission.external_id.is_not(None), TransitMission.status.notin_(FINAL),
            (TransitMission.last_reconciled_at.is_(None)) | (TransitMission.last_reconciled_at <= stale)).limit(20)):
        m.last_reconciled_at = now
        try:
            _absorb(m, _call("GET", f"/deliveries/{m.external_id}"))
            reconciled += 1
        except (TransitUnavailable, DomainError) as exc:
            log.info("Réconciliation %s reportée : %s", m.id, exc)
    return {"sent": sent, "reconciled": reconciled}
