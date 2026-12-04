from infra.adapters.adapter_postgres_processing import AdapterPostgresProcessingFile
from infra.adapters.adapter_seaweedfs_processing import AdapterSeaweedFSProcessingFile
from infra.executors.postgres_executor_processing import PostgresExecutor
from infra.executors.seaweedfs_executor_processing import SeaweedFSExecutor
from connexion import PostgresConfig, SeaweedFSConfig
from file_data.domaine.workers.worker_processing_file import WorkerProcessingFile
from file_data.handler.producers.producer_processing import ProducerKafkaProcessing
from file_data.service.service_processing_file import ServiceProcessingFile


class WrapperProcessingFile:
    def __init__(self):
        conn = PostgresConfig.create_connection()
        client = SeaweedFSConfig.create_client()

        postgres_executor = PostgresExecutor()
        seaweedfs_executor = SeaweedFSExecutor()

        port_postgres = AdapterPostgresProcessingFile(conn, postgres_executor)
        port_seaweedfs = AdapterSeaweedFSProcessingFile(client, seaweedfs_executor)

        producer_processing = ProducerKafkaProcessing()

        self.worker = WorkerProcessingFile(
            producer=producer_processing
        )
        self.service = ServiceProcessingFile(
            port_postgres=port_postgres,
            port_seaweedfs=port_seaweedfs,
            producer=producer_processing
        )


    def init_ingestion_dependence_processing_file(self):
        return self.service, self.worker