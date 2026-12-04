from file_data.handler.wrppers.wrapper_processing_file import WrapperProcessingFile


class RouterEventKafkaProcessing:
    def __init__(self):
        wrapper = WrapperProcessingFile()
        self.service, self.worker = wrapper.init_ingestion_dependence_processing_file()

    def router_event_kafka(self, topic, payload):
        if topic == "ingestion-uploaded-via-flask":
            documents = payload if isinstance(payload, list) else [payload]
            for document in documents:
                if document.get('type') == 'file':
                    self.worker.worker_processing_file(document)
        elif topic == "start-processing-file-text":
            self.worker.worker_processing_file(payload)
        elif topic in ("file_processed-to-text", "file_processed_text_converssasion"):
            self.service.service_processing_file_text_save(payload)
