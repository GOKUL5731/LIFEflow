import httpx
from pathlib import Path
from typing import Any, Optional
from datetime import datetime

from app.auth.google_oauth import (
    exchange_code_for_tokens,
    get_user_info,
    GoogleOAuthNotConfigured,
    is_token_expired,
    refresh_access_token,
)
from app.auth.token_store import TokenStore
from app.config import settings
from app.storage.storage_provider import StorageProvider, StoredObjectMetadata


GOOGLE_DRIVE_API_URL = "https://www.googleapis.com/drive/v3"
GOOGLE_DRIVE_UPLOAD_URL = "https://www.googleapis.com/upload/drive/v3"


class GoogleDriveNotConfigured(RuntimeError):
    pass


def google_drive_configured() -> bool:
    return bool(settings.google_client_id and settings.google_client_secret)


LIFEFLOW_FOLDER_STRUCTURE = {
    "Documents": "application/vnd.google-apps.folder",
    "Certificates": "application/vnd.google-apps.folder",
    "Receipts": "application/vnd.google-apps.folder",
    "Bills": "application/vnd.google-apps.folder",
    "Warranty": "application/vnd.google-apps.folder",
    "Assets": "application/vnd.google-apps.folder",
    "Exports": "application/vnd.google-apps.folder",
    "Temporary Shares": "application/vnd.google-apps.folder",
}


class GoogleDriveStorageProvider(StorageProvider):
    provider_name = "google_drive"
    
    DRIVE_SCOPE = "https://www.googleapis.com/auth/drive.file"
    
    def __init__(self, token_data: dict[str, Any] | None = None):
        self.token_data = token_data
        self._access_token = None
        self._folder_ids = {}
        if token_data:
            self._access_token = token_data.get("access_token")
    
    async def _refresh_if_needed(self) -> None:
        if not self.token_data:
            raise GoogleDriveNotConfigured("No token data available.")
        
        if "expires_at" in self.token_data:
            expires_at = self.token_data["expires_at"]
            if datetime.fromisoformat(expires_at) < datetime.utcnow():
                if "refresh_token" in self.token_data:
                    new_tokens = await refresh_access_token(self.token_data["refresh_token"])
                    self.token_data.update(new_tokens)
                    self._access_token = new_tokens.get("access_token")
    
    async def _get_headers(self) -> dict[str, str]:
        await self._refresh_if_needed()
        return {"Authorization": f"Bearer {self._access_token}"}
    
    async def _ensure_lifeflow_structure(self) -> dict[str, str]:
        """Ensure LIFEflow folder structure exists and return folder IDs"""
        if self._folder_ids:
            return self._folder_ids
        
        async with httpx.AsyncClient() as client:
            headers = await self._get_headers()
            
            # Find or create main LIFEflow AI folder
            main_folder = await self._find_or_create_folder(
                client, headers, "LIFEflow AI", None
            )
            self._folder_ids[""] = main_folder  # Root folder ID
            
            # Create subfolders
            for folder_name in LIFEFLOW_FOLDER_STRUCTURE.keys():
                folder_id = await self._find_or_create_folder(
                    client, headers, folder_name, main_folder
                )
                self._folder_ids[folder_name] = folder_id
            
            return self._folder_ids
    
    async def _find_or_create_folder(
        self, client: httpx.AsyncClient, headers: dict[str, str], 
        name: str, parent_id: Optional[str]
    ) -> str:
        """Find existing folder or create new one"""
        # Search for existing folder
        query = f"name='{name}' and mimeType='application/vnd.google-apps.folder'"
        if parent_id:
            query += f" and '{parent_id}' in parents"
        
        response = await client.get(
            f"{GOOGLE_DRIVE_API_URL}/files?q={query}",
            headers=headers,
        )
        response.raise_for_status()
        data = response.json()
        
        if data.get("files"):
            return data["files"][0]["id"]
        
        # Create new folder
        folder_metadata = {
            "name": name,
            "mimeType": "application/vnd.google-apps.folder",
        }
        if parent_id:
            folder_metadata["parents"] = [parent_id]
        
        response = await client.post(
            GOOGLE_DRIVE_API_URL + "/files",
            headers=headers,
            json=folder_metadata,
        )
        response.raise_for_status()
        return response.json()["id"]
    
    async def get_folder_id(self, folder_name: str) -> str:
        """Get folder ID for a specific LIFEflow subfolder"""
        folder_ids = await self._ensure_lifeflow_structure()
        return folder_ids.get(folder_name, folder_ids.get(""))
    
    async def upload(self, local_path: Path, remote_path: str, folder: str = "Documents") -> StoredObjectMetadata:
        """Upload file to LIFEflow folder structure"""
        folder_id = await self.get_folder_id(folder)
        
        async with httpx.AsyncClient() as client:
            headers = await self._get_headers()
            
            # First, get file info for metadata
            file_metadata = {
                "name": Path(remote_path).name,
                "parents": [folder_id],
            }
            
            with open(local_path, "rb") as f:
                files = {
                    "metadata": (None, str(file_metadata), "application/json"),
                    "file": (Path(remote_path).name, f, "application/octet-stream"),
                }
                
                response = await client.post(
                    f"{GOOGLE_DRIVE_UPLOAD_URL}/files?uploadType=multipart",
                    headers=headers,
                    files=files,
                )
            response.raise_for_status()
            data = response.json()
            
            return StoredObjectMetadata(
                object_id=data["id"],
                path=remote_path,
                size=data.get("size", 0),
                sha256=data.get("md5Checksum", ""),
                last_modified=data.get("modifiedTime"),
            )
    
    async def download(self, object_id: str, destination: Path) -> StoredObjectMetadata:
        async with httpx.AsyncClient() as client:
            headers = await self._get_headers()
            
            response = await client.get(
                f"{GOOGLE_DRIVE_API_URL}/files/{object_id}?alt=media",
                headers=headers,
            )
            response.raise_for_status()
            
            destination.parent.mkdir(parents=True, exist_ok=True)
            with open(destination, "wb") as f:
                f.write(response.content)
            
            metadata_response = await client.get(
                f"{GOOGLE_DRIVE_API_URL}/files/{object_id}",
                headers=headers,
            )
            metadata_response.raise_for_status()
            metadata = metadata_response.json()
            
            return StoredObjectMetadata(
                object_id=object_id,
                path=metadata.get("name", ""),
                size=metadata.get("size", 0),
                sha256=metadata.get("md5Checksum", ""),
                last_modified=metadata.get("modifiedTime"),
            )
    
    async def delete(self, object_id: str) -> None:
        async with httpx.AsyncClient() as client:
            headers = await self._get_headers()
            response = await client.delete(
                f"{GOOGLE_DRIVE_API_URL}/files/{object_id}",
                headers=headers,
            )
            response.raise_for_status()
    
    async def exists(self, object_id: str) -> bool:
        try:
            await self.metadata(object_id)
            return True
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                return False
            raise
    
    async def metadata(self, object_id: str) -> StoredObjectMetadata:
        async with httpx.AsyncClient() as client:
            headers = await self._get_headers()
            response = await client.get(
                f"{GOOGLE_DRIVE_API_URL}/files/{object_id}",
                headers=headers,
            )
            response.raise_for_status()
            data = response.json()
            
            return StoredObjectMetadata(
                object_id=data["id"],
                path=data.get("name", ""),
                size=data.get("size", 0),
                sha256=data.get("md5Checksum", ""),
                last_modified=data.get("modifiedTime"),
            )
    
    async def list(self, prefix: str = "") -> list[StoredObjectMetadata]:
        async with httpx.AsyncClient() as client:
            headers = await self._get_headers()
            response = await client.get(
                f"{GOOGLE_DRIVE_API_URL}/files?q=name contains '{prefix}'",
                headers=headers,
            )
            response.raise_for_status()
            data = response.json()
            
            return [
                StoredObjectMetadata(
                    object_id=item["id"],
                    path=item.get("name", ""),
                    size=item.get("size", 0),
                    sha256=item.get("md5Checksum", ""),
                    last_modified=item.get("modifiedTime"),
                )
                for item in data.get("files", [])
            ]
    
    async def create_folder(self, name: str, parent_id: str | None = None) -> str:
        async with httpx.AsyncClient() as client:
            headers = await self._get_headers()
            metadata = {"name": name, "mimeType": "application/vnd.google-apps.folder"}
            if parent_id:
                metadata["parents"] = [parent_id]
            
            response = await client.post(
                f"{GOOGLE_DRIVE_API_URL}/files",
                headers=headers,
                json=metadata,
            )
            response.raise_for_status()
            return response.json()["id"]
    
    async def find_folder(self, name: str, parent_id: str | None = None) -> str | None:
        async with httpx.AsyncClient() as client:
            headers = await self._get_headers()
            query = f"name = '{name}' and mimeType = 'application/vnd.google-apps.folder'"
            if parent_id:
                query += f" and '{parent_id}' in parents"
            
            response = await client.get(
                f"{GOOGLE_DRIVE_API_URL}/files?q={query}",
                headers=headers,
            )
            response.raise_for_status()
            data = response.json()
            
            files = data.get("files", [])
            if files:
                return files[0]["id"]
            return None

