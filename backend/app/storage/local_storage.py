import shutil
from pathlib import Path

from app.config import settings
from app.storage.filesystem import sha256_bytes
from app.storage.storage_provider import StorageProvider, StoredObjectMetadata


class LocalStorageProvider(StorageProvider):
    provider_name = "local"

    def __init__(self, root: Path | None = None):
        self.root = root or settings.storage_root / "vault"
        self.root.mkdir(parents=True, exist_ok=True)

    def upload(self, local_path: Path, remote_path: str) -> StoredObjectMetadata:
        target = self.root / remote_path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(local_path, target)
        digest = sha256_bytes(target.read_bytes())
        return StoredObjectMetadata(object_id=str(target), path=str(target), sha256=digest, size=target.stat().st_size)

    def download(self, object_id: str, destination: Path) -> StoredObjectMetadata:
        source = Path(object_id)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
        digest = sha256_bytes(destination.read_bytes())
        return StoredObjectMetadata(object_id=object_id, path=str(destination), sha256=digest, size=destination.stat().st_size)

    def delete(self, object_id: str) -> None:
        Path(object_id).unlink(missing_ok=True)

    def exists(self, object_id: str) -> bool:
        return Path(object_id).exists()

    def metadata(self, object_id: str) -> StoredObjectMetadata:
        path = Path(object_id)
        digest = sha256_bytes(path.read_bytes())
        return StoredObjectMetadata(object_id=object_id, path=str(path), sha256=digest, size=path.stat().st_size)

    def list(self, prefix: str = "") -> list[StoredObjectMetadata]:
        base = self.root / prefix
        if not base.exists():
            return []
        return [self.metadata(str(path)) for path in base.rglob("*") if path.is_file()]

