from interface.controller.ingestion_controller import IngestionController
from application.use_cases.ingestion import ServiceScrapingMagnetVideo
from infrastructure.persistence.adapters.postgres_adapter import AdapterPostgresIngestion
from infrastructure.persistence.adapters.seaweedfs_adapter import AdapterSeaweedFSIngestion
from infrastructure.persistence.executors.postgres_executor import PostgresExecutor
from infrastructure.persistence.executors.seaweedfs_executor import SeaweedFSExecutor
from handler_flask.producer.producer_flask import ProducerFlask
from connexion import PostgresConfig, SeaweedFSConfig


def init_ingestion_service():
    conn = PostgresConfig.create_connection()
    client = SeaweedFSConfig.create_client()

    executor = PostgresExecutor()
    executor_seaweedfs = SeaweedFSExecutor()

    producer = ProducerFlask()

    port_postgres = AdapterPostgresIngestion(
        conn=conn,
        executor=executor
    )
    port_seaweedfs = AdapterSeaweedFSIngestion(
        client=client,
        executor=executor_seaweedfs
    )

    service = ServiceScrapingMagnetVideo(
        port_postgres=port_postgres,
        port_seaweedfs=port_seaweedfs,
        producer=producer
    )
    controller = IngestionController(
        service=service
    )

    return controller

