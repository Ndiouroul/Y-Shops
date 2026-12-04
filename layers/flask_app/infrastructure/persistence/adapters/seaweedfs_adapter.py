import io

from domaine.ports.seaweedfs_port import PortSeaweedFSIngestion
from exceptions.exceptions import DomainException


class AdapterSeaweedFSIngestion(PortSeaweedFSIngestion):
    def __init__(self, client, executor):
        self.client = client
        self.executor = executor

    def save_file_to_seaweedfs(self, file, type, code_name, bucket):
        try:
            file_bytes = file.read()
            if not file_bytes:
                file.seek(0)
                file_bytes = file.read()

            result = self.executor.put_object(
                bucket_name=bucket,
                object_name=code_name,
                client=self.client,
                data=io.BytesIO(file_bytes),
                length=len(file_bytes),
                content_type="application/x-parquet",
            )
            return result
        except Exception as e:
            raise DomainException(f"Echec sauvegarde SeaweedFS : {e}")
