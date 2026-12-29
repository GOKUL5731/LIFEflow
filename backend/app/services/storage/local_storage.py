import os
import shutil
import hashlib
from typing import Optional, Dict, Any, List
from pathlib import Path

from app.services.storage.storage_provider import StorageProvider

class LocalStorageProvider(StorageProvider):
    def __init__(self, base_dir: str):
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _get_full_path(self, remote_path_or_id: str) -> Path:
        return self.base_dir / remote_path_or_id

    def upload_file(self, local_path: str, remote_path: str, mime_type: str) -> Dict[str, Any]:
        dest = self._get_full_path(remote_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(local_path, dest)
        
        hasher = hashlib.sha256()
        with open(dest, 'rb') as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hasher.update(chunk)
                
        return {
            "id": remote_path, # local uses path as id
            "hash": hasher.hexdigest(),
            "size": dest.stat().st_size
        }

    def download_file(self, remote_file_id: str, local_destination: str) -> bool:
        src = self._get_full_path(remote_file_id)
        if not src.exists():
            return False
        os.makedirs(os.path.dirname(local_destination), exist_ok=True)
        shutil.copy2(src, local_destination)
        return True

    def delete_file(self, remote_file_id: str) -> bool:
        target = self._get_full_path(remote_file_id)
        if target.exists():
            target.unlink()
            return True
        return False

    def file_exists(self, remote_file_id: str) -> bool:
        return self._get_full_path(remote_file_id).exists()

    def get_metadata(self, remote_file_id: str) -> Dict[str, Any]:
        target = self._get_full_path(remote_file_id)
        if not target.exists():
            return {}
        
        hasher = hashlib.sha256()
        with open(target, 'rb') as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hasher.update(chunk)
                
        return {
            "id": remote_file_id,
            "hash": hasher.hexdigest(),
            "size": target.stat().st_size
        }

    def list_files(self, folder_id: Optional[str] = None) -> List[Dict[str, Any]]:
        target_dir = self._get_full_path(folder_id) if folder_id else self.base_dir
        if not target_dir.exists() or not target_dir.is_dir():
            return []
        
        files = []
        for p in target_dir.iterdir():
            if p.is_file():
                files.append({
                    "id": str(p.relative_to(self.base_dir)).replace('\\', '/'),
                    "name": p.name
                })
        return files

    def ensure_folder(self, folder_name: str, parent_id: Optional[str] = None) -> str:
        parent = self._get_full_path(parent_id) if parent_id else self.base_dir
        folder = parent / folder_name
        folder.mkdir(parents=True, exist_ok=True)
        return str(folder.relative_to(self.base_dir)).replace('\\', '/')
