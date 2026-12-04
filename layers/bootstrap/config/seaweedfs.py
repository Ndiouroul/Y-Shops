import os


class SeaweedFSConfig:
    """
    Centralized SeaweedFS (S3-compatible) configuration.
    """

    def __init__(self):
        self.endpoint = os.getenv("SEAWEED_ENDPOINT", "http://seaweedfs:8333")
        self.access_key = os.getenv("SEAWEED_ACCESS_KEY", "cons")
        self.secret_key = os.getenv("SEAWEED_SECRET_KEY", "cons-secret")
        self.region = os.getenv("SEAWEED_REGION", "us-east-1")
        self.secure = os.getenv("SEAWEED_SECURE", "false").lower() == "true"

        raw_buckets = os.getenv("SEAWEED_BUCKETS", "yshops-images,yshops-documents")
        self.buckets = [b.strip() for b in raw_buckets.split(",") if b.strip()]

    def get_all_buckets(self) -> list[str]:
        return self.buckets
