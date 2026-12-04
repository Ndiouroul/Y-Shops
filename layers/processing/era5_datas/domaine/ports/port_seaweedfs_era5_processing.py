from abc import ABC, abstractmethod

class PortSeaweedFSEra5Processing(ABC):
    @abstractmethod
    def process_getting_era5_file(self, doc):
        pass

    @abstractmethod
    def process_cleaning_era5_file(self, doc):
        pass