from file_data.domaine.ports.port_postgres_processing_file import PortPostgresProcessingFile
from file_data.domaine.ports.port_seaweedfs_processing_file import PortSeaweedFSProcessingFile


class ServiceProcessingFile:
    def __init__(self, port_postgres: PortPostgresProcessingFile,
                 port_seaweedfs: PortSeaweedFSProcessingFile,
                 producer
                 ):
        self.port_postgres = port_postgres
        self.port_seaweedfs = port_seaweedfs
        self.producer = producer

    def service_processing_file(self):
        selected_file_info = self.port_postgres.process_getting_uploaded_file()
        if selected_file_info:
            file_selected = self.port_seaweedfs.process_getting_uploaded_file(selected_file_info['name_seaweedfs'])
            self.producer.send_kafka_event("start-processing-file-text", file_selected)


    def service_processing_file_text_save(self, payload):
        if payload['status'] == "finished":
            self.port_seaweedfs.clean_processed_file(payload)
