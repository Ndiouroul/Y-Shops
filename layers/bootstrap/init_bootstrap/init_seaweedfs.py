import time

from botocore.exceptions import BotoCoreError, ClientError

from config.seaweedfs import SeaweedFSConfig
from factory.factory_seaweedfs import SeaweedFSFactory


class SeaweedFSInitializer:
    """
    Handles SeaweedFS (S3) initialization.
    Only creates buckets explicitly declared in config.
    """

    def __init__(self):
        self.config = SeaweedFSConfig()
        self.client = SeaweedFSFactory.create_client(self.config)

    def wait_until_ready(self, timeout=60, retry_interval=2):
        print("⏳ Waiting for SeaweedFS (S3)...")
        start_time = time.time()
        while True:
            try:
                self.client.list_buckets()
                print("✅ SeaweedFS ready")
                return
            except Exception as e:
                elapsed = time.time() - start_time
                if elapsed > timeout:
                    raise TimeoutError(
                        f"❌ SeaweedFS not ready after {timeout}s"
                    ) from e
                print(f"⏳ Retrying in {retry_interval}s...")
                time.sleep(retry_interval)

    def create_bucket_if_not_exists(self, bucket_name: str):
        try:
            self.client.head_bucket(Bucket=bucket_name)
            print(f"📦 Bucket already exists: {bucket_name}")
        except ClientError as e:
            code = str(e.response.get("Error", {}).get("Code", ""))
            if code in ("404", "NoSuchBucket", "NotFound"):
                try:
                    self.client.create_bucket(Bucket=bucket_name)
                    print(f"📦 Bucket created: {bucket_name}")
                except (ClientError, BotoCoreError) as ce:
                    raise RuntimeError(
                        f"❌ Failed bucket creation: {bucket_name}"
                    ) from ce
            else:
                # Some S3-compatible servers return 403/400 for missing buckets; try create.
                try:
                    self.client.create_bucket(Bucket=bucket_name)
                    print(f"📦 Bucket created: {bucket_name}")
                except (ClientError, BotoCoreError) as ce:
                    # If it already exists due to race, ignore.
                    try:
                        self.client.head_bucket(Bucket=bucket_name)
                        print(f"📦 Bucket already exists: {bucket_name}")
                    except Exception:
                        raise RuntimeError(
                            f"❌ Failed bucket creation: {bucket_name}"
                        ) from ce
        except BotoCoreError as e:
            raise RuntimeError(f"❌ Failed bucket check: {bucket_name}") from e

    def run(self):
        print("🚀 Starting SeaweedFS initialization...")
        self.wait_until_ready()
        for bucket in self.config.get_all_buckets():
            self.create_bucket_if_not_exists(bucket)
        print("✅ SeaweedFS initialization completed")
