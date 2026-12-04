from geonames_datas.domaine.ports.port_postgres_geonames_processing import PortPostgresGeonamesProcessing
from geonames_datas.domaine.ports.port_seaweedfs_goenames_processing import PortSeaweedFSGeonamesProcessing
from geonames_datas.domaine.ports.port_arango_geonames_processing import PortArangoGeonamesProcessing


class ServiceGeonamesDataProcessing:
    def __init__(self, port_postgres: PortPostgresGeonamesProcessing,
                 port_seaweedfs: PortSeaweedFSGeonamesProcessing,
                 port_arango: PortArangoGeonamesProcessing,
                 worker
                 ):
        self.port_postgres = port_postgres
        self.port_seaweedfs = port_seaweedfs
        self.port_arango = port_arango
        self.worker = worker

    def service_geonames_processing(self):
        info_geoname = self.port_postgres.get_geonames_country()
        if not info_geoname or info_geoname['processing'] != 'done':
            data_ = self.port_seaweedfs.process_getting_file(info_geoname['name_seaweedfs'], 'geonames')
            res_worker = self.worker.worker_geonames_processing(data_)
            print(f"{len(res_worker)}, {type(res_worker)}")
            self.port_arango.process_save_localities(res_worker)
            self.port_postgres.update_geonames_country_state(info_geoname['name_seaweedfs'])