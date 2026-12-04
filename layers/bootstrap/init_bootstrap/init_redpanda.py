from config.redpanda import RedpandaConfig
from factory.factory_redpanda import RedpandaFactory


class RedpandaInitializer:
    """
    Bootstrap initializer for Redpanda event system.
    """

    def __init__(self):

        self.config = RedpandaConfig()
        self.producer = RedpandaFactory.create_producer(self.config)

        # topics essentiels de ton système Dash
        self.topics = [
            "ingestion-uploaded-via-flask",
            "ingestion-magnet",
            "ingestion-torrent-file",
            "ingestion-era5",
            "ingestion-geonames",
            "url-youtube-uploaded-via-flask",
            "torrent-url-uploaded-via-flask",
            "start_download_youyube_video",
            "start_scrapping_magnet",
            "start-processing-file-text",
            "start-processing-text-file-from-flask",
            "start-processing-video-file-from-flask",
            "download-era5-meteo-datas-year-completed",
            "downloading-geonames-data-SN-complete",
            "torrent-start-downloading",
            "torrent-downloading-state-sio",
            "torrent-state-finished",
            "magnets_list_downloaded",
            "youtube_video_downloaded",
            "check-url-torrent-uploaded",
            "check-torrent-downloading-files",
            "download-data-era5-complete",
            "this-is-text-proccessed-to-train",
            "file_processed-to-text",
            "ingestion-sio",
        ]

    # =========================================================
    # HEALTH CHECK
    # =========================================================
    def health_check(self):

        print("🔍 Checking Redpanda broker...")

        try:
            self.producer.list_topics(timeout=5)
            print("✅ Redpanda is reachable")
        except Exception as e:
            raise Exception(f"❌ Redpanda not reachable: {e}")

    # =========================================================
    # TOPICS SETUP
    # =========================================================
    def create_topics(self):

        print("📦 Ensuring topics exist...")

        from confluent_kafka.admin import AdminClient, NewTopic

        admin = AdminClient({
            "bootstrap.servers": self.config.bootstrap_servers
        })

        existing = admin.list_topics(timeout=5).topics

        new_topics = []

        for topic in self.topics:

            if topic not in existing:
                new_topics.append(NewTopic(topic, num_partitions=1, replication_factor=1))

        if new_topics:
            fs = admin.create_topics(new_topics)

            for t, f in fs.items():
                try:
                    f.result()
                    print(f"✨ Created topic: {t}")
                except Exception as e:
                    print(f"⚠️ Topic {t} error: {e}")
        else:
            print("✅ All topics already exist")

    # =========================================================
    # RUN
    # =========================================================
    def run(self):

        try:

            print("🚀 Starting Redpanda initialization...")

            self.health_check()
            self.create_topics()

            print("🎉 Redpanda initialized successfully")

        except Exception as e:

            print("❌ Redpanda initialization failed")
            raise e