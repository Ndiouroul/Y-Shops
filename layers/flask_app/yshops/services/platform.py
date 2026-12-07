"""Raccordement de Y-Shops au socle commun Cons (readme_cons §21–§27, §33, §35) : migrations contrôlées, sauvegardes
chiffrées et testées (PostgreSQL, fichiers SeaweedFS, relations ArangoDB), métriques Prometheus, alertes par e-mail.

Seul point d'adaptation entre le socle (`..socle`, identique dans tous les projets) et le modèle de Y-Shops.
"""
import logging
import os

from flask import current_app
from sqlalchemy import func, select, text

from ..db import Session, get_engine
from ..models import BackupRequest, User
from ..socle import backup, migrations, observability
from ..utils import DomainError, utcnow
from .common import audit, claim_job

log = logging.getLogger("yshops.platform")
SERVICE = "y-shops"
PREFIX = "yshops"

# ------------------------------------------------------------------ migrations (§24)
# Les nouvelles tables sont créées par create_all ; les colonnes ajoutées à des tables existantes passent ici.
MIGRATIONS = [
    ("0001_user_regional", "Langue et fuseau horaire préférés de l'utilisateur (readme_cons §33)",
     lambda c: (migrations.add_column(c, "users", "language", "VARCHAR(5) NOT NULL DEFAULT 'fr'"),
                migrations.add_column(c, "users", "timezone", "VARCHAR(40) NOT NULL DEFAULT 'Africa/Dakar'"))),
    ("0002_member_expiry", "Rôles temporaires des membres de boutique (readme_cons §21)",
     lambda c: migrations.add_column(c, "shop_members", "expires_at", "TIMESTAMP NULL")),
    ("0003_system_account", "Compte de l'administrateur système dashwood (créé au bootstrap, invisible)",
     lambda c: migrations.add_column(c, "users", "is_system", "BOOLEAN NOT NULL DEFAULT FALSE")),
    ("0004_purchase_invoices_lots", "Factures d'achat structurées (brouillon) et lots FIFO à prix propres",
     lambda c: (migrations.add_column(c, "purchases", "status", "VARCHAR(12) NOT NULL DEFAULT 'validated'"),
                migrations.add_column(c, "purchases", "number", "VARCHAR(24) NOT NULL DEFAULT ''"),
                migrations.add_column(c, "purchases", "supplier_reference", "VARCHAR(60) NOT NULL DEFAULT ''"),
                migrations.add_column(c, "products", "sale_unit", "VARCHAR(16) NOT NULL DEFAULT 'unité'"),
                (c.execute(text("ALTER TABLE purchases ALTER COLUMN event_id DROP NOT NULL"))
                 if c.dialect.name == "postgresql" else None))),
    ("0005_territory_transit", "Localisation des boutiques (région, département, commune) et livraisons Y-Transit",
     lambda c: (migrations.add_column(c, "shops", "region", "VARCHAR(80) NOT NULL DEFAULT ''"),
                migrations.add_column(c, "shops", "department", "VARCHAR(80) NOT NULL DEFAULT ''"),
                migrations.add_column(c, "shops", "commune_code", "VARCHAR(20) NOT NULL DEFAULT ''"),
                migrations.add_column(c, "orders", "commune_code", "VARCHAR(20) NOT NULL DEFAULT ''"))),
]


def upgrade():
    return migrations.run(get_engine(), MIGRATIONS)


# ------------------------------------------------------------------ alertes (§27)
def admin_emails():
    rows = Session.scalars(select(User).where(User.is_admin.is_(True), User.status == "active")).all()
    return sorted({u.email for u in rows if u.email})


def alert(subject, body):
    """Alerte d'exploitation par e-mail aux administrateurs (jamais de secret dans le corps)."""
    from . import mailer
    sent = 0
    for to in admin_emails():
        try:
            mailer.send_email(to, f"[{SERVICE}] {subject}", "notification", title=subject, body=body, text=body)
            sent += 1
        except Exception:
            log.exception("Alerte non envoyée")
    log.error("ALERTE %s : %s", subject, body)
    return sent


# ------------------------------------------------------------------ sauvegardes (§26)
def backup_dir():
    return os.getenv("BACKUP_DIR", "/backups")


def manager(readonly=False):
    """`readonly` : consultation sans clé (conteneur web : il ne détient pas la clé de chiffrement)."""
    if readonly:
        return backup.Manager(backup_dir(), SERVICE, key=b"")
    return backup.from_env(SERVICE, backup_dir(), on_failure=lambda e: alert(
        f"Échec de sauvegarde ({e.get('action')} {e.get('kind')})", e.get("error", "")))


def enabled():
    return bool(os.getenv("BACKUP_ENCRYPTION_KEY")) and os.path.isdir(backup_dir()) and \
        str(current_app.config.get("DATABASE_URL", "")).startswith("postgresql")


def _files_source():
    from . import storage
    if storage._backend() == "s3":
        return ("s3", storage._s3(), storage._bucket())
    return ("dir", storage._local_root())


def run_backup(files=True):
    m = manager()
    out = [m.backup_postgres(current_app.config["DATABASE_URL"], "ops")]
    if files:
        gb = float(os.getenv("BACKUP_FILES_MAX_GB", "50") or 50)
        out.append(m.backup_files(_files_source(), "files", max_bytes=int(gb * 1024 ** 3)))
    from . import graph
    # Relations ArangoDB : export JSONL chiffré avec l'archive des fichiers (même périodicité ; le graphe se
    # reconstruit aussi depuis PostgreSQL). Étiquette « graph », type « files ».
    if files and graph.g.enabled():
        import tempfile
        with tempfile.TemporaryDirectory(dir=backup_dir()) as tmp:
            graph.export(tmp)
            out.append(m.backup_files(("dir", tmp), "graph"))
    return out


def request_action(actor, action, name=""):
    """Demande d'opération depuis l'administration, exécutée par le worker (qui seul détient la clé)."""
    if action not in ("backup", "verify", "restore_test"):
        raise DomainError("Opération de sauvegarde inconnue.")
    if action == "verify" and not backup.NAME_RE.match(name or ""):
        raise DomainError("Archive invalide.")
    Session.add(BackupRequest(action=action, name=name or "", requested_by=getattr(actor, "id", "")))
    audit(getattr(actor, "id", None), f"backup.{action}_requested", "backup", name or "-")


def _pending_requests():
    done = 0
    while True:
        q = select(BackupRequest).where(BackupRequest.status == "pending").order_by(BackupRequest.created_at).limit(1)
        if get_engine().dialect.name == "postgresql":
            q = q.with_for_update(skip_locked=True)
        row = Session.scalar(q)
        if row is None:
            return done
        row.status = "running"
        Session.commit()
        m = manager()
        try:
            if row.action == "backup":
                result = ", ".join(e["status"] for e in run_backup(files=True))
            elif row.action == "verify":
                result = m.verify(row.name)["status"]
            else:
                result = m.restore_test(current_app.config["DATABASE_URL"], label="ops")["status"]
            row.result, row.status = str(result)[:255], "done"
        except Exception as exc:
            row.result, row.status = str(exc)[:255], "failed"
        row.finished_at = utcnow()
        Session.commit()
        done += 1


def scheduled():
    """Appelé à chaque tick du worker : sauvegarde quotidienne, archive des fichiers hebdomadaire, test de
    restauration hebdomadaire, demandes manuelles."""
    if not enabled():
        return "désactivé"
    now = utcnow()
    hour = int(os.getenv("BACKUP_HOUR", "2"))
    report = {"requests": _pending_requests()}
    if now.hour >= hour and claim_job(f"backup:{now.date().isoformat()}"):
        Session.commit()
        m = manager()
        files = m.due(int(os.getenv("BACKUP_FILES_EVERY_DAYS", "7")) * 24, kind="files")
        report["backup"] = [e["status"] for e in run_backup(files=files)]
    if now.weekday() == int(os.getenv("RESTORE_TEST_WEEKDAY", "6")) and now.hour >= hour + 1:
        iso = now.isocalendar()
        if claim_job(f"restore_test:{iso[0]}-W{iso[1]:02d}"):
            Session.commit()
            report["restore_test"] = manager().restore_test(current_app.config["DATABASE_URL"], label="ops")["status"]
    return report


def overview():
    m = manager(readonly=True)
    st = m.status()
    return {"enabled": os.path.isdir(backup_dir()), "archives": m.listing()[:30], "history": st.get("history", [])[:20],
            "last_sql": m.last_success("backup", "sql"), "last_files": m.last_success("backup", "files"),
            "last_restore": m.last_success("restore_test", "sql"),
            "requests": Session.scalars(select(BackupRequest).order_by(BackupRequest.created_at.desc())
                                        .limit(10)).all()}


# ------------------------------------------------------------------ métriques (§27)
def _ts(entry):
    from datetime import datetime
    try:
        return datetime.fromisoformat(entry["at"]).timestamp() if entry else 0
    except (KeyError, ValueError):
        return 0


def metrics():
    from ..models import Order, OutboxEvent, Product, Shop
    m = manager(readonly=True)
    hist = m.status().get("history", [])
    last_failed = {}
    for h in reversed(hist):
        last_failed[f"{h['action']}:{h.get('kind', '')}"] = 0 if h["status"] == "ok" else 1
    families = [
        (f"{PREFIX}_backup_last_success_timestamp_seconds", "gauge", "Dernière opération de sauvegarde réussie.",
         [(f'{{kind="{label}"}}', _ts(m.last_success(action, kind)))
          for label, action, kind in (("sql", "backup", "sql"), ("files", "backup", "files"),
                                      ("restore_test", "restore_test", "sql"))]),
        (f"{PREFIX}_backup_last_run_failed", "gauge", "1 si la dernière opération de ce type a échoué.",
         [(f'{{operation="{k}"}}', v) for k, v in last_failed.items()]),
        (f"{PREFIX}_shops_total", "gauge", "Boutiques par statut.",
         [(f'{{status="{s}"}}', n) for s, n in Session.execute(select(Shop.status, func.count()).group_by(Shop.status))]),
        (f"{PREFIX}_products_total", "gauge", "Produits par statut.",
         [(f'{{status="{s}"}}', n) for s, n in Session.execute(select(Product.status, func.count())
                                                               .group_by(Product.status))]),
        (f"{PREFIX}_orders_total", "gauge", "Commandes par statut.",
         [(f'{{status="{s}"}}', n) for s, n in Session.execute(select(Order.status, func.count()).group_by(Order.status))]),
        (f"{PREFIX}_outbox_pending", "gauge", "Événements non publiés.",
         [("", Session.scalar(select(func.count()).select_from(OutboxEvent).where(OutboxEvent.published_at.is_(None)))
           or 0)]),
    ]
    paths = {"storage": current_app.config.get("STORAGE_PATH", "/tmp"), "backups": backup_dir()}
    return observability.render(PREFIX, extra=families, paths={k: v for k, v in paths.items() if os.path.isdir(v)})
