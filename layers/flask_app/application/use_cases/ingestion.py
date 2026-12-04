import uuid, time
from domaine.ports.postgres_port import PortIngestion
from domaine.ports.seaweedfs_port import PortSeaweedFSIngestion
from exceptions.exceptions import DomainException


class ServiceScrapingMagnetVideo:
    def __init__(self, port_postgres: PortIngestion, port_seaweedfs: PortSeaweedFSIngestion, producer):
        self.port_postgres = port_postgres
        self.port_seaweedfs = port_seaweedfs
        self.producer = producer

    def service_handler_received_file_from_flask(self, doc):
        files_to_process = []
        youtube_urls = []
        magnets = []
        torrent_urls = []

        for k, v in doc.items():
            if k not in ["url_youtube", "magnet", 'torrent_url']:
                for elt in v:
                    name = f"{k}-file-{uuid.uuid4().hex[:15]}-{int(time.time())}"
                    if self.port_seaweedfs.save_file_to_seaweedfs(elt, k, name, 'file'):
                        self.port_postgres.save_ingestion_postgres_file(name, k, "done")
                        files_to_process.append(
                            {'name': name, 'type': k, 'destination': 'processing', 'bucket': 'file'}
                        )
            elif k == "url_youtube":
                urls = v if isinstance(v, list) else [v]
                for url in urls:
                    name = f"{k}-youtube-{uuid.uuid4().hex[:15]}-{int(time.time())}"
                    self.port_postgres.save_ingestion_postgres_url(url, name)
                    youtube_urls.append({
                        'url_youtube': url,
                        'name': name,
                        'type': k,
                        'destination': 'scrapping',
                        'bucket': 'youtube'
                    })
            elif k == "magnet":
                values = v if isinstance(v, list) else [v]
                for magnet in values:
                    name = f"{k}-magnet-{uuid.uuid4().hex[:15]}-{int(time.time())}"
                    if not self.port_postgres.check_exists_magnet(magnet):
                        self.port_postgres.save_ingestion_postgres_magnet(magnet)
                        magnets.append({
                            'magnet': magnet,
                            'type': k,
                            'destination': 'torrent',
                            'bucket': 'torrents',
                            'name': name
                        })
                    else:
                        raise DomainException("Ce magnet est déjà ajouté dans la base de données !")
            elif k == "torrent_url":
                check_torrent = self.port_postgres.check_exists_torrent(v['url'])
                if not check_torrent:
                    self.port_postgres.save_ingestion_postgres_torrent(v)
                    torrent_urls.append({
                        'url_torrent': v['url'],
                        'source_data': v['source'],
                        'type_data': v['type'],
                        'type': k,
                        'destination': 'scrapping'
                    })
                else:
                    raise DomainException("Cette url est déjà ajoutée dans la base de données !")

        if files_to_process:
            self.producer.send_kafka_event("ingestion-uploaded-via-flask", files_to_process)
        for payload in youtube_urls:
            self.producer.send_kafka_event("url-youtube-uploaded-via-flask", payload)
        for payload in magnets:
            self.producer.send_kafka_event("ingestion-magnet", payload)
        for payload in torrent_urls:
            self.producer.send_kafka_event("torrent-url-uploaded-via-flask", payload)