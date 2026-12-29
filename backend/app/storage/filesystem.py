import hashlib
from pathlib import Path

from fastapi import UploadFile

from app.config import settings

MAX_UPLOAD_BYTES = 20 * 1024 * 1024
ALLOWED_MIME_TYPES = {
    "application/pdf",
    "image/jpeg",
    "image/png",
    "image/webp",
    "text/plain",
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


async def store_upload(owner_id: str, upload: UploadFile) -> tuple[str, str, int]:
    data = await upload.read()
    if not data:
        raise ValueError("Uploaded file is empty.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise ValueError("Uploaded file exceeds the 20 MB limit.")
    if upload.content_type not in ALLOWED_MIME_TYPES:
        raise ValueError(f"Unsupported file type: {upload.content_type or 'unknown'}.")
    digest = sha256_bytes(data)
    suffix = Path(upload.filename or "upload.bin").suffix
    owner_dir = settings.storage_root / owner_id / "originals"
    owner_dir.mkdir(parents=True, exist_ok=True)
    path = owner_dir / f"{digest}{suffix}"
    if not path.exists():
        path.write_bytes(data)
    return str(path), digest, len(data)
