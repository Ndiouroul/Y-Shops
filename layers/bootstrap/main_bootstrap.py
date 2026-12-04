from init_bootstrap.init_arango import ArangoInitializer
from init_bootstrap.init_seaweedfs import SeaweedFSInitializer
from init_bootstrap.init_postgres import PostgresInitializer
from init_bootstrap.init_airflow import AirflowInitializer
from init_bootstrap.init_redis import RedisInitializer
from init_bootstrap.init_redpanda import RedpandaInitializer
from init_bootstrap.init_mail import MailInitializer
from init_bootstrap.init_prometheus import PrometheusInitializer
from init_bootstrap.init_grafana import GrafanaInitializer


def _run_optional(name, initializer_factory):
    try:
        print(f"🔧 Initialisation optionnelle : {name}")
        initializer_factory().run()
    except Exception as e:
        print(f"⚠️ Initialisation optionnelle ignorée ({name}) : {e}")


def main():
    """
    Entry point of the bootstrap container.

    Core dependencies (SeaweedFS, ArangoDB, PostgreSQL, Redis, Redpanda) must be
    available. Optional integrations (Airflow, SMTP, Prometheus, Grafana) are
    attempted but do not block the platform from starting.
    """

    print("🚀 =========================")
    print("🚀 Y-SHOPS BOOTSTRAP STARTING")
    print("🚀 =========================")

    try:
        SeaweedFSInitializer().run()
        ArangoInitializer().run()
        PostgresInitializer().run()
        RedisInitializer().run()
        RedpandaInitializer().run()

        _run_optional("Airflow", AirflowInitializer)
        _run_optional("SMTP", MailInitializer)
        _run_optional("Prometheus", PrometheusInitializer)
        _run_optional("Grafana", GrafanaInitializer)

        print("🎉 =========================")
        print("🎉 BOOTSTRAP SUCCESS")
        print("🎉 SYSTEM READY")
        print("🎉 =========================")

    except Exception as e:
        print("❌ BOOTSTRAP FAILED")
        print("❌ SYSTEM NOT READY")
        raise e


if __name__ == "__main__":
    main()
