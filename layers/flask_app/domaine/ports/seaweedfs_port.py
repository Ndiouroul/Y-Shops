from abc import ABC, abstractmethod


class PortSeaweedFSIngestion(ABC):
    @abstractmethod
    def save_file_to_seaweedfs(self, path, type, code_name, bucket):
        pass
