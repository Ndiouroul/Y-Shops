import boto3
from botocore.config import Config

from config.seaweedfs import SeaweedFSConfig


class SeaweedFSFactory:
    """
    Responsible only for creating SeaweedFS S3-compatible clients.
    No infrastructure initialization here.
    """

    @staticmethod
    def create_client(config: SeaweedFSConfig):
        return boto3.client(
            "s3",
            endpoint_url=config.endpoint,
            aws_access_key_id=config.access_key,
            aws_secret_access_key=config.secret_key,
            region_name=config.region,
            use_ssl=config.secure,
            config=Config(signature_version="s3v4"),
        )
