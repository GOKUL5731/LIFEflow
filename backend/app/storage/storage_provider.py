from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path


@dataclass
class StoredObjectMetadata:
    object_id: str
    path: str
    sha256: str
    size: int


class StorageProvider(ABC):
    provider_name: str

    @abstractmethod
    def upload(self, local_path: Path, remote_path: str) -> StoredObjectMetadata:
        raise NotImplementedError

    @abstractmethod
    def download(self, object_id: str, destination: Path) -> StoredObjectMetadata:
        raise NotImplementedError

    @abstractmethod
    def delete(self, object_id: str) -> None:
        raise NotImplementedError

    @abstractmethod
    def exists(self, object_id: str) -> bool:
        raise NotImplementedError

    @abstractmethod
    def metadata(self, object_id: str) -> StoredObjectMetadata:
        raise NotImplementedError

    @abstractmethod
    def list(self, prefix: str = "") -> list[StoredObjectMetadata]:
        raise NotImplementedError

