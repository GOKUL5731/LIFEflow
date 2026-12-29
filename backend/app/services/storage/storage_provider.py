from abc import ABC, abstractmethod
from typing import Optional, Dict, Any, List

class StorageProvider(ABC):
    @abstractmethod
    def upload_file(self, local_path: str, remote_path: str, mime_type: str) -> Dict[str, Any]:
        """Upload a file to the storage provider. Returns remote metadata including ID."""
        pass

    @abstractmethod
    def download_file(self, remote_file_id: str, local_destination: str) -> bool:
        """Download a file from the storage provider to local disk."""
        pass

    @abstractmethod
    def delete_file(self, remote_file_id: str) -> bool:
        """Delete a file from the storage provider."""
        pass

    @abstractmethod
    def file_exists(self, remote_file_id: str) -> bool:
        """Check if a file exists on the storage provider."""
        pass

    @abstractmethod
    def get_metadata(self, remote_file_id: str) -> Dict[str, Any]:
        """Get file metadata like hash, size, and modified time."""
        pass

    @abstractmethod
    def list_files(self, folder_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """List files in a specific remote directory."""
        pass

    @abstractmethod
    def ensure_folder(self, folder_name: str, parent_id: Optional[str] = None) -> str:
        """Ensure a folder exists and return its ID."""
        pass
