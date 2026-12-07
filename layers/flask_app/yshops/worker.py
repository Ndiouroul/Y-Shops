"""Processing worker : exécute les tâches planifiées en boucle (conteneur yshops-processing)."""
import logging
import os
import time

from . import create_app
from .db import Session

log = logging.getLogger("yshops.worker")


def main():
    app = create_app(SEED_DEMO=False)
    interval = int(os.getenv("WORKER_INTERVAL_SECONDS", "60"))
    log.info("Worker Y-Shops démarré (intervalle %ss)", interval)
    with app.app_context():
        _prepare_storage()
    while True:
        with app.app_context():
            try:
                from .services.jobs import tick
                report = tick()
                if any(report.values()):
                    log.info("Tick : %s", report)
            except Exception:
                Session.rollback()
                log.exception("Échec du tick")
            finally:
                Session.remove()
        time.sleep(interval)


def _prepare_storage():
    """SeaweedFS (§35) : bucket du projet et reprise unique des fichiers de l'ancien stockage local."""
    from .services import storage
    if storage._backend() != "s3":
        return
    client, bucket = storage._s3(), storage._bucket()
    for attempt in range(30):
        try:
            names = {b["Name"] for b in client.list_buckets().get("Buckets", [])}
            break
        except Exception as exc:
            log.info("SeaweedFS indisponible (%s), nouvel essai", type(exc).__name__)
            time.sleep(2)
    else:
        log.error("SeaweedFS injoignable : bucket non vérifié")
        return
    if bucket not in names:
        client.create_bucket(Bucket=bucket)
        log.info("Bucket %s : créé", bucket)
    local = os.path.join(os.getenv("STORAGE_PATH", "/app/storage"), "uploads")
    marker = os.path.join(local, ".migrated-to-seaweedfs")
    if os.path.isdir(local) and not os.path.exists(marker):
        from .socle import datastack
        datastack.migrate_local_files(local, client, bucket)
        open(marker, "w").close()


if __name__ == "__main__":
    main()
