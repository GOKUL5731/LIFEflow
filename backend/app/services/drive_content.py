import csv
import io
import json
import zipfile
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

import httpx

from app.auth.google_oauth import refresh_access_token


DRIVE_API = "https://www.googleapis.com/drive/v3"
DRIVE_UPLOAD = "https://www.googleapis.com/upload/drive/v3"
GOOGLE_DOC = "application/vnd.google-apps.document"
GOOGLE_SHEET = "application/vnd.google-apps.spreadsheet"
GOOGLE_SLIDES = "application/vnd.google-apps.presentation"
GOOGLE_FOLDER = "application/vnd.google-apps.folder"


class DriveContentError(RuntimeError):
    def __init__(self, code: str, message: str, status_code: int = 400):
        super().__init__(message)
        self.code = code
        self.status_code = status_code


@dataclass
class DriveContentResult:
    file_id: str
    name: str
    mime_type: str
    text: str
    source: str
    metadata: dict[str, Any]


class DriveContentService:
    def __init__(self, token_data: dict[str, Any], on_token_refresh=None):
        self.token_data = token_data
        self.on_token_refresh = on_token_refresh

    async def _access_token(self) -> str:
        expires_at = self.token_data.get("expires_at")
        expired = False
        if expires_at:
            expired = datetime.fromisoformat(expires_at) <= datetime.utcnow() + timedelta(minutes=5)
        if expired and self.token_data.get("refresh_token"):
            refreshed = await refresh_access_token(self.token_data["refresh_token"])
            self.token_data.update(refreshed)
            self.token_data["expires_at"] = (
                datetime.utcnow() + timedelta(seconds=refreshed.get("expires_in", 3600))
            ).isoformat()
            if self.on_token_refresh:
                self.on_token_refresh(self.token_data)
        token = self.token_data.get("access_token")
        if not token:
            raise DriveContentError("TOKEN_UNAVAILABLE", "Google Drive access token is unavailable.", 401)
        return token

    async def _request(self, method: str, url: str, **kwargs) -> httpx.Response:
        token = await self._access_token()
        headers = kwargs.pop("headers", {})
        headers["Authorization"] = f"Bearer {token}"
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.request(method, url, headers=headers, **kwargs)
        if response.status_code == 401:
            raise DriveContentError("TOKEN_EXPIRED", "Google Drive access expired. Reconnect Drive.", 401)
        if response.status_code == 403:
            raise DriveContentError("DRIVE_PERMISSION_DENIED", "Google Drive denied this operation.", 403)
        if response.status_code == 404:
            raise DriveContentError("FILE_NOT_FOUND", "Google Drive file was not found.", 404)
        response.raise_for_status()
        return response

    async def get_file_metadata(self, file_id: str) -> dict[str, Any]:
        fields = "id,name,mimeType,size,modifiedTime,md5Checksum,webViewLink,parents,trashed,capabilities"
        response = await self._request("GET", f"{DRIVE_API}/files/{file_id}", params={"fields": fields})
        return response.json()

    async def list_files(self, query: str = "trashed = false", page_size: int = 100) -> list[dict[str, Any]]:
        files: list[dict[str, Any]] = []
        page_token = None
        fields = "nextPageToken,files(id,name,mimeType,size,modifiedTime,webViewLink,parents,trashed)"
        while True:
            params = {"q": query, "spaces": "drive", "fields": fields, "pageSize": min(page_size, 1000)}
            if page_token:
                params["pageToken"] = page_token
            response = await self._request("GET", f"{DRIVE_API}/files", params=params)
            body = response.json()
            files.extend(body.get("files", []))
            page_token = body.get("nextPageToken")
            if not page_token:
                return files

    async def download_file(self, file_id: str) -> bytes:
        metadata = await self.get_file_metadata(file_id)
        if metadata["mimeType"].startswith("application/vnd.google-apps."):
            raise DriveContentError("EXPORT_REQUIRED", "Google Workspace file must be exported before download.")
        response = await self._request("GET", f"{DRIVE_API}/files/{file_id}", params={"alt": "media"})
        return response.content

    async def export_workspace_file(self, file_id: str, mime_type: str, export_mime: str | None = None) -> bytes:
        export_mime = export_mime or self.default_export_mime(mime_type)
        if not export_mime:
            raise DriveContentError("UNSUPPORTED_FILE_FORMAT", f"Export is not supported for {mime_type}.")
        response = await self._request(
            "GET",
            f"{DRIVE_API}/files/{file_id}/export",
            params={"mimeType": export_mime},
        )
        return response.content

    def default_export_mime(self, mime_type: str) -> str | None:
        if mime_type == GOOGLE_DOC:
            return "text/plain"
        if mime_type == GOOGLE_SHEET:
            return "text/csv"
        if mime_type == GOOGLE_SLIDES:
            return "text/plain"
        return None

    async def read_text_content(self, file_id: str) -> DriveContentResult:
        metadata = await self.get_file_metadata(file_id)
        mime_type = metadata.get("mimeType", "application/octet-stream")
        name = metadata.get("name", file_id)
        if mime_type == GOOGLE_FOLDER:
            raise DriveContentError("UNSUPPORTED_FILE_FORMAT", "Folders do not have readable document content.")

        if mime_type.startswith("application/vnd.google-apps."):
            data = await self.export_workspace_file(file_id, mime_type)
            text = data.decode("utf-8", errors="replace")
            return DriveContentResult(file_id, name, mime_type, text, "google_workspace_export", metadata)

        data = await self.download_file(file_id)
        text = self.extract_text_from_bytes(data, name, mime_type)
        return DriveContentResult(file_id, name, mime_type, text, "drive_download", metadata)

    def extract_text_from_bytes(self, data: bytes, name: str, mime_type: str) -> str:
        suffix = Path(name).suffix.lower()
        if mime_type.startswith("text/") or suffix in {".txt", ".csv", ".json", ".md", ".log"}:
            return data.decode("utf-8", errors="replace")
        if suffix == ".docx" or mime_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
            return self._extract_docx(data)
        if suffix == ".xlsx" or mime_type == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet":
            return self._extract_xlsx(data)
        if suffix == ".pdf" or mime_type == "application/pdf":
            return self._extract_pdf(data)
        raise DriveContentError("UNSUPPORTED_FILE_FORMAT", f"Content extraction is not implemented for {mime_type}.")

    def _extract_docx(self, data: bytes) -> str:
        with zipfile.ZipFile(io.BytesIO(data)) as docx:
            xml = docx.read("word/document.xml")
        root = ElementTree.fromstring(xml)
        ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
        return "\n".join(node.text for node in root.findall(".//w:t", ns) if node.text)

    def _extract_xlsx(self, data: bytes) -> str:
        rows: list[str] = []
        with zipfile.ZipFile(io.BytesIO(data)) as xlsx:
            shared: list[str] = []
            if "xl/sharedStrings.xml" in xlsx.namelist():
                root = ElementTree.fromstring(xlsx.read("xl/sharedStrings.xml"))
                ns = {"x": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
                shared = ["".join(t.text or "" for t in si.findall(".//x:t", ns)) for si in root.findall(".//x:si", ns)]
            for name in sorted(n for n in xlsx.namelist() if n.startswith("xl/worksheets/sheet") and n.endswith(".xml")):
                root = ElementTree.fromstring(xlsx.read(name))
                ns = {"x": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
                for row in root.findall(".//x:row", ns):
                    values = []
                    for cell in row.findall("x:c", ns):
                        value = cell.find("x:v", ns)
                        if value is None or value.text is None:
                            continue
                        if cell.attrib.get("t") == "s":
                            idx = int(value.text)
                            values.append(shared[idx] if idx < len(shared) else "")
                        else:
                            values.append(value.text)
                    if values:
                        rows.append(",".join(values))
        return "\n".join(rows)

    def _extract_pdf(self, data: bytes) -> str:
        try:
            from pypdf import PdfReader
        except ImportError as exc:
            raise DriveContentError("PDF_EXTRACTOR_UNAVAILABLE", "PDF text extraction requires pypdf.") from exc
        reader = PdfReader(io.BytesIO(data))
        return "\n".join(page.extract_text() or "" for page in reader.pages).strip()

    async def create_folder(self, name: str, parent_id: str | None = None) -> dict[str, Any]:
        body: dict[str, Any] = {"name": name, "mimeType": GOOGLE_FOLDER}
        if parent_id:
            body["parents"] = [parent_id]
        response = await self._request("POST", f"{DRIVE_API}/files", json=body, params={"fields": "id,name,mimeType,parents"})
        folder = response.json()
        verified = await self.get_file_metadata(folder["id"])
        if verified.get("mimeType") != GOOGLE_FOLDER:
            raise DriveContentError("DRIVE_VERIFICATION_FAILED", "Created folder could not be verified.")
        return verified

    async def rename_file(self, file_id: str, name: str) -> dict[str, Any]:
        response = await self._request("PATCH", f"{DRIVE_API}/files/{file_id}", json={"name": name}, params={"fields": "id,name,mimeType"})
        updated = response.json()
        verified = await self.get_file_metadata(file_id)
        if verified.get("name") != updated.get("name"):
            raise DriveContentError("DRIVE_VERIFICATION_FAILED", "Drive rename could not be verified.")
        return verified

    async def move_file(self, file_id: str, parent_id: str) -> dict[str, Any]:
        current = await self.get_file_metadata(file_id)
        previous = ",".join(current.get("parents", []))
        response = await self._request(
            "PATCH",
            f"{DRIVE_API}/files/{file_id}",
            params={"addParents": parent_id, "removeParents": previous, "fields": "id,name,parents"},
        )
        moved = response.json()
        if parent_id not in moved.get("parents", []):
            raise DriveContentError("DRIVE_VERIFICATION_FAILED", "Drive move could not be verified.")
        return await self.get_file_metadata(file_id)

    async def trash_file(self, file_id: str) -> dict[str, Any]:
        await self._request("PATCH", f"{DRIVE_API}/files/{file_id}", json={"trashed": True}, params={"fields": "id,trashed"})
        verified = await self.get_file_metadata(file_id)
        if not verified.get("trashed"):
            raise DriveContentError("DRIVE_VERIFICATION_FAILED", "Drive trash operation could not be verified.")
        return verified

    async def restore_file(self, file_id: str) -> dict[str, Any]:
        await self._request("PATCH", f"{DRIVE_API}/files/{file_id}", json={"trashed": False}, params={"fields": "id,trashed"})
        verified = await self.get_file_metadata(file_id)
        if verified.get("trashed"):
            raise DriveContentError("DRIVE_VERIFICATION_FAILED", "Drive restore operation could not be verified.")
        return verified

    async def delete_file(self, file_id: str, confirmation: str) -> dict[str, Any]:
        if confirmation != "PERMANENTLY_DELETE":
            raise DriveContentError("CONFIRMATION_REQUIRED", "Permanent deletion requires explicit confirmation.")
        await self._request("DELETE", f"{DRIVE_API}/files/{file_id}")
        return {"id": file_id, "deleted": True}

    async def create_text_file(self, name: str, text: str, parent_id: str | None = None) -> dict[str, Any]:
        metadata: dict[str, Any] = {"name": name, "mimeType": "text/plain"}
        if parent_id:
            metadata["parents"] = [parent_id]
        boundary = "lifeflow-boundary"
        body = (
            f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n"
            f"{json.dumps(metadata)}\r\n"
            f"--{boundary}\r\nContent-Type: text/plain\r\n\r\n{text}\r\n"
            f"--{boundary}--"
        )
        response = await self._request(
            "POST",
            f"{DRIVE_UPLOAD}/files",
            params={"uploadType": "multipart", "fields": "id,name,mimeType,parents"},
            headers={"Content-Type": f"multipart/related; boundary={boundary}"},
            content=body.encode("utf-8"),
        )
        created = response.json()
        return await self.get_file_metadata(created["id"])
