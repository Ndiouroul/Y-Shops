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


if __name__ == "__main__":
    main()
