from exceptions.exceptions import DomainException


class SeaweedFSExecutor:
    """Executes S3-compatible object storage operations (SeaweedFS)."""

    def __init__(self, client=None):
        self.client = client

    def put_object(self, bucket_name, object_name, data, length=None, content_type=None, client=None):
        s3 = client or self.client
        try:
            extra = {}
            if content_type:
                extra["ContentType"] = content_type
            body = data.read() if hasattr(data, "read") else data
            s3.put_object(Bucket=bucket_name, Key=object_name, Body=body, **extra)
            return True
        except Exception as e:
            print(f"Erreur SeaweedFS Put: {e}")
            raise DomainException(f"Echec sauvegarde SeaweedFS : {e}")

    def get_object(self, bucket_name, object_name, client=None):
        s3 = client or self.client
        try:
            response = s3.get_object(Bucket=bucket_name, Key=object_name)
            return response["Body"].read()
        except Exception as e:
            print(f"❌ Erreur Exécuteur | Bucket: {bucket_name} | Key: {object_name}")
            raise e

    def remove_object(self, bucket_name, object_name, client=None):
        s3 = client or self.client
        if s3 is None:
            return False
        try:
            s3.delete_object(Bucket=bucket_name, Key=object_name)
            return True
        except Exception as e:
            print(f"Erreur SeaweedFS Remove (Bucket: {bucket_name}, Key: {object_name}) : {repr(e)}")
            return False
