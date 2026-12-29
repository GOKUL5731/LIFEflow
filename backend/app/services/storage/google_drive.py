import io
import hashlib
from typing import Optional, Dict, Any, List

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload, MediaIoBaseDownload
from googleapiclient.errors import HttpError

from app.services.storage.storage_provider import StorageProvider

class GoogleDriveProvider(StorageProvider):
    def __init__(self, token_json: dict):
        creds = Credentials(
            token=token_json.get("token"),
            refresh_token=token_json.get("refresh_token"),
            token_uri=token_json.get("token_uri", "https://oauth2.googleapis.com/token"),
            client_id=token_json.get("client_id"),
            client_secret=token_json.get("client_secret"),
            scopes=token_json.get("scopes", ["https://www.googleapis.com/auth/drive.file"])
        )
        self.service = build('drive', 'v3', credentials=creds, cache_discovery=False)

    def upload_file(self, local_path: str, remote_name: str, mime_type: str, parent_id: Optional[str] = None) -> Dict[str, Any]:
        file_metadata = {'name': remote_name}
        if parent_id:
            file_metadata['parents'] = [parent_id]

        media = MediaFileUpload(local_path, mimetype=mime_type, resumable=True)
        try:
            file = self.service.files().create(
                body=file_metadata,
                media_body=media,
                fields='id, sha256Checksum, size'
            ).execute()
            
            return {
                "id": file.get("id"),
                "hash": file.get("sha256Checksum"),
                "size": int(file.get("size", 0))
            }
        except HttpError as error:
            print(f"An error occurred: {error}")
            raise

    def download_file(self, remote_file_id: str, local_destination: str) -> bool:
        try:
            request = self.service.files().get_media(fileId=remote_file_id)
            fh = io.FileIO(local_destination, mode='wb')
            downloader = MediaIoBaseDownload(fh, request)
            done = False
            while done is False:
                status, done = downloader.next_chunk()
            return True
        except HttpError as error:
            print(f"An error occurred: {error}")
            return False

    def delete_file(self, remote_file_id: str) -> bool:
        try:
            self.service.files().delete(fileId=remote_file_id).execute()
            return True
        except HttpError:
            return False

    def file_exists(self, remote_file_id: str) -> bool:
        try:
            self.service.files().get(fileId=remote_file_id, fields="id").execute()
            return True
        except HttpError:
            return False

    def get_metadata(self, remote_file_id: str) -> Dict[str, Any]:
        try:
            file = self.service.files().get(fileId=remote_file_id, fields="id, sha256Checksum, size").execute()
            return {
                "id": file.get("id"),
                "hash": file.get("sha256Checksum"),
                "size": int(file.get("size", 0))
            }
        except HttpError:
            return {}

    def list_files(self, folder_id: Optional[str] = None) -> List[Dict[str, Any]]:
        query = "trashed = false"
        if folder_id:
            query += f" and '{folder_id}' in parents"
            
        results = []
        page_token = None
        while True:
            response = self.service.files().list(
                q=query,
                spaces='drive',
                fields='nextPageToken, files(id, name)',
                pageToken=page_token
            ).execute()
            results.extend(response.get('files', []))
            page_token = response.get('nextPageToken', None)
            if page_token is None:
                break
        return results

    def ensure_folder(self, folder_name: str, parent_id: Optional[str] = None) -> str:
        query = f"name = '{folder_name}' and mimeType = 'application/vnd.google-apps.folder' and trashed = false"
        if parent_id:
            query += f" and '{parent_id}' in parents"
            
        response = self.service.files().list(
            q=query,
            spaces='drive',
            fields='files(id, name)'
        ).execute()
        files = response.get('files', [])
        
        if not files:
            file_metadata = {
                'name': folder_name,
                'mimeType': 'application/vnd.google-apps.folder'
            }
            if parent_id:
                file_metadata['parents'] = [parent_id]
                
            folder = self.service.files().create(
                body=file_metadata, fields='id'
            ).execute()
            return folder.get('id')
        return files[0].get('id')
