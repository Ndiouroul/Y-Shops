from infra.adapters.adapter_postgres_processing import AdapterPostgresProcessingFileFromFlask
from infra.adapters.adapter_seaweedfs_processing import AdapterSeaweedFSProcessingFileFromFlask
from infra.adapters.adapter_arango_processing import AdapterArangoProcessing
from infra.executors.postgres_executor_processing import PostgresExecutor
from infra.executors.seaweedfs_executor_processing import SeaweedFSExecutor
from infra.executors.arango_executor_processing import ArangoExecutor
from connexion import PostgresConfig, SeaweedFSConfig, ArangoConfig
from file_from_flask_processing.domaine.workers.worker_processing_youtube_video import WorkerProcessingYoutubeVideo
from file_from_flask_processing.domaine.workers.worker_processing_file_text_pdf import WorkerProcessing_text_file_text_pdf
from file_from_flask_processing.handler.producers.producer_processing import ProducerKafkaProcessing
from file_from_flask_processing.service.service_processing_file_from_flask import ServiceProcessingYoutubeVideo


class WrapperProcessingYoutubeVideo:
    def __init__(self):
        conn = PostgresConfig.create_connection()
        client = SeaweedFSConfig.create_client()
        conn_no = ArangoConfig.create_connection()

        postgres_executor = PostgresExecutor()
        seaweedfs_executor = SeaweedFSExecutor()
        arango_executor = ArangoExecutor()

        port_postgres = AdapterPostgresProcessingFileFromFlask(conn, postgres_executor)
        port_seaweedfs = AdapterSeaweedFSProcessingFileFromFlask(client, seaweedfs_executor)
        port_arango = AdapterArangoProcessing(conn_no, arango_executor)

        producer_processing = ProducerKafkaProcessing()

        self.worker = WorkerProcessingYoutubeVideo(
            producer=producer_processing
        )

        self.worker_text = WorkerProcessing_text_file_text_pdf(
            producer=producer_processing,
        )
        self.service = ServiceProcessingYoutubeVideo(
            port_postgres=port_postgres,
            port_seaweedfs=port_seaweedfs,
            port_arango=port_arango,
            producer=producer_processing
        )


    def init_ingestion_dependence_processing_youtube_video(self):
        return self.service, self.worker, self.worker_text