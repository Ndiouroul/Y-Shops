"""Archivage (fermeture définitive) et restauration vérifiée d'une boutique (README §18)."""
import gzip
import json
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, Numeric, select

from ..db import Session
from ..models import (Anomaly, Category, DailyClosure, JournalLine, LedgerEvent, Order, Product, ProductRevision, Purchase,
                      Sale, Shop, ShopMember, StockLot, StockMovement, Supplier)
from ..utils import DomainError, sha256, utcnow
from . import accounting, packages, storage
from .common import audit, emit

# Ordre d'insertion respectant les clés étrangères
MODELS = [Shop, Category, Supplier, Product, ProductRevision, ShopMember, LedgerEvent, JournalLine, Sale, Purchase, StockLot,
          StockMovement, DailyClosure, Anomaly, Order]


def _serialize(obj):
    row = {}
    for col in obj.__table__.columns:
        value = getattr(obj, col.key)
        if isinstance(value, (datetime, date)):
            value = value.isoformat()
        elif isinstance(value, Decimal):
            value = str(value)
        row[col.key] = value
    return row


def _deserialize(model, row):
    data = {}
    for col in model.__table__.columns:
        if col.key not in row:
            continue
        value = row[col.key]
        if value is not None:
            if isinstance(col.type, DateTime):
                value = datetime.fromisoformat(value)
            elif isinstance(col.type, Date):
                value = date.fromisoformat(value)
            elif isinstance(col.type, Numeric):
                value = Decimal(value)
        data[col.key] = value
    return model(**data)


def _rows(model, shop_id):
    if model is Shop:
        return [Session.get(Shop, shop_id)]
    if model is JournalLine:
        return Session.scalars(select(JournalLine).where(JournalLine.shop_id == shop_id)).all()
    if model is ProductRevision:
        return Session.scalars(select(ProductRevision).join(Product, Product.id == ProductRevision.product_id)
                               .where(Product.shop_id == shop_id)).all()
    return Session.scalars(select(model).where(model.shop_id == shop_id)).all()


def archive(shop, user, reason=""):
    if shop.owner_id != user.id and not user.is_admin:
        raise DomainError("Seul le propriétaire peut fermer définitivement la boutique.")
    if shop.status == "archived":
        raise DomainError("Boutique déjà archivée.")
    problems = accounting.verify_chain(shop.id)
    if problems:
        raise DomainError("Le journal comptable présente des incohérences : traitez-les avant l'archivage.")
    # Clôture du jour pour figer les opérations
    if Session.scalar(select(LedgerEvent.id).where(LedgerEvent.shop_id == shop.id).limit(1)):
        accounting.daily_close(shop, accounting.local_today(), actor_id=user.id)
    shop.status, shop.archived_at = "archived", utcnow()
    Session.flush()
    snapshot = {"version": 1, "archived_at": shop.archived_at.isoformat(), "reason": reason, "shop_id": shop.id,
                "tables": {m.__tablename__: [_serialize(o) for o in _rows(m, shop.id)] for m in MODELS}}
    raw = json.dumps(snapshot, ensure_ascii=False, sort_keys=True).encode()
    data = gzip.compress(raw, mtime=0)
    shop.archive_hash = sha256(data.decode("latin-1"))
    shop.archive_path = storage.put_bytes(f"archives/{shop.id}/{shop.archived_at:%Y%m%d%H%M%S}.json.gz", data, "application/gzip")
    packages.enforce(shop.owner_id)
    audit(user.id, "shop.archived", "shop", shop.id, hash=shop.archive_hash)
    emit("shop.archived", shop_id=shop.id, archive=shop.archive_path)
    return shop


def restore(shop, user):
    if shop.owner_id != user.id and not user.is_admin:
        raise DomainError("Seul le propriétaire peut rouvrir la boutique.")
    if shop.status != "archived" or not shop.archive_path:
        raise DomainError("Aucune archive à restaurer.")
    data = storage.get_bytes(shop.archive_path)
    if data is None:
        raise DomainError("Archive introuvable dans le stockage.")
    if sha256(data.decode("latin-1")) != shop.archive_hash:
        raise DomainError("Intégrité de l'archive compromise : restauration refusée.")
    snapshot = json.loads(gzip.decompress(data))
    restored = 0
    for model in MODELS:
        if model is Shop:
            continue
        pk = model.__table__.primary_key.columns.keys()[0]
        for row in snapshot["tables"].get(model.__tablename__, []):
            if Session.get(model, row[pk]) is None:
                Session.add(_deserialize(model, row))
                restored += 1
        Session.flush()
    problems = accounting.verify_chain(shop.id)
    if problems:
        raise DomainError("Le journal restauré ne correspond pas à l'archive : restauration interrompue.")
    has_room = packages.capacity(shop.owner_id).free_shops > 0
    # restaurée mais désactivée si la capacité actuelle ne permet pas de la publier
    shop.status = "active" if has_room else "disabled"
    shop.archived_at = None
    Session.flush()
    packages.enforce(shop.owner_id)
    audit(user.id, "shop.restored", "shop", shop.id, rows=restored)
    emit("shop.restored", shop_id=shop.id)
    return shop, restored
