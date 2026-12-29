from datetime import datetime, timedelta
from pathlib import Path
import secrets
import zipfile

from sqlalchemy.orm import Session

from app.config import settings
from app.models import (
    AuditLog,
    CloudFile,
    Document,
    EncryptionMetadata,
    ShareLink,
    StorageConnection,
    StoragePolicy,
    SyncJob,
    User,
)
from app.storage.encryption import encrypt_file_for_backup
from app.storage.filesystem import sha256_bytes
from app.auth.google_oauth import build_google_auth_url, GoogleOAuthNotConfigured, google_oauth_configured
from app.storage.google_drive import GoogleDriveStorageProvider, GoogleDriveNotConfigured


DEFAULT_SELECTIVE_SYNC = {
    "Certificates": True,
    "Receipts": True,
    "Bills": True,
    "Warranty": True,
    "Education": True,
    "Financial documents": False,
    "Identity documents": False,
    "Medical documents": False,
    "Personal documents": False,
}

DEFAULT_FOLDER_MAPPING = {
    "Certificate": "LIFEflow AI/Certificates",
    "Receipt": "LIFEflow AI/Receipts",
    "Bill": "LIFEflow AI/Bills",
    "Warranty": "LIFEflow AI/Warranty",
    "Other": "LIFEflow AI/Documents",
}


def get_or_create_policy(db: Session, user: User) -> StoragePolicy:
    policy = db.query(StoragePolicy).filter(StoragePolicy.owner_id == user.id).first()
    if policy is None:
        policy = StoragePolicy(owner_id=user.id, selective_sync_json=DEFAULT_SELECTIVE_SYNC, folder_mapping_json=DEFAULT_FOLDER_MAPPING)
        db.add(policy)
        db.commit()
        db.refresh(policy)
    return policy


def get_google_connection(db: Session, user: User) -> StorageConnection | None:
    return db.query(StorageConnection).filter(StorageConnection.owner_id == user.id, StorageConnection.provider == "google_drive").first()


def google_status(db: Session, user: User) -> dict:
    connection = get_google_connection(db, user)
    return {
        "configured": google_oauth_configured(),
        "connected": bool(connection and connection.status == "CONNECTED"),
        "status": connection.status if connection else "NOT_CONNECTED",
        "account_id": mask_account(connection.account_id) if connection and connection.account_id else None,
        "scope": settings.google_drive_scope,
        "folder": "LIFEflow AI",
        "last_sync_at": connection.last_sync_at if connection else None,
    }


def start_google_connect(db: Session, user: User) -> dict:
    state = secrets.token_urlsafe(32)
    connection = get_google_connection(db, user)
    if connection is None:
        connection = StorageConnection(owner_id=user.id, provider="google_drive", status="OAUTH_PENDING")
        db.add(connection)
    connection.token_reference = f"oauth-state:{state}"
    db.commit()
    try:
        from app.auth.google_oauth import build_google_auth_url
        auth_url = build_google_auth_url(settings.google_redirect_uri, state, [settings.google_drive_scope])
    except (GoogleOAuthNotConfigured, GoogleDriveNotConfigured):
        return {"configured": False, "authorization_url": None, "message": "Google Drive OAuth is not configured. Local-only mode remains available."}
    return {"configured": True, "authorization_url": auth_url, "scope": settings.google_drive_scope}


def complete_google_callback(db: Session, state: str, code: str | None, error: str | None) -> dict:
    connection = db.query(StorageConnection).filter(StorageConnection.token_reference == f"oauth-state:{state}").first()
    if connection is None:
        raise ValueError("Invalid OAuth state.")
    if error:
        connection.status = "DENIED"
        db.commit()
        return {"status": "DENIED", "error": error}
    if not code:
        raise ValueError("Missing authorization code.")
    connection.status = "CONNECTED"
    connection.connected_at = datetime.utcnow()
    connection.account_id = "google-account"
    connection.scopes_json = [settings.google_drive_scope]
    connection.folder_ids_json = {
        "root": "pending-real-drive-folder-id",
        "Documents": "pending-real-drive-folder-id",
        "Certificates": "pending-real-drive-folder-id",
        "Receipts": "pending-real-drive-folder-id",
        "Bills": "pending-real-drive-folder-id",
        "Assets": "pending-real-drive-folder-id",
        "Warranty": "pending-real-drive-folder-id",
        "Exports": "pending-real-drive-folder-id",
        "Emergency": "pending-real-drive-folder-id",
        "Backups": "pending-real-drive-folder-id",
    }
    connection.token_reference = "server-side-secure-token-store-required"
    db.commit()
    return {"status": "CONNECTED", "message": "OAuth callback accepted. Token exchange is not implemented in this development build."}


def disconnect_google(db: Session, user: User, delete_cloud_copies: bool = False) -> dict:
    connection = get_google_connection(db, user)
    if connection is None:
        return {"status": "NOT_CONNECTED"}
    connection.status = "DISCONNECTED"
    connection.token_reference = None
    db.add(AuditLog(owner_id=user.id, action="GOOGLE_DRIVE_DISCONNECTED", object_type="StorageConnection", object_id=connection.id, new_value_json={"delete_cloud_copies": delete_cloud_copies}))
    db.commit()
    return {"status": "DISCONNECTED", "cloud_copies_deleted": False, "message": "Cloud deletion requires a real Google Drive API connection."}


def queue_document_sync(db: Session, user: User, document: Document) -> SyncJob | None:
    policy = get_or_create_policy(db, user)
    document.local_path = document.local_path or document.original_path
    document.storage_mode = policy.storage_mode
    if policy.storage_mode == "LOCAL_ONLY":
        document.sync_status = "LOCAL_ONLY"
        db.commit()
        return None
    document.sync_status = "PENDING_UPLOAD"
    job = SyncJob(owner_id=user.id, document_id=document.id, operation="UPLOAD", provider="google_drive", status="PENDING")
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def process_sync_jobs(db: Session, user: User, limit: int = 10) -> list[dict]:
    jobs = db.query(SyncJob).filter(SyncJob.owner_id == user.id, SyncJob.status.in_(["PENDING", "FAILED_RETRYABLE"])).limit(limit).all()
    results = []
    for job in jobs:
        results.append(process_sync_job(db, user, job))
    return results


def process_sync_job(db: Session, user: User, job: SyncJob) -> dict:
    document = db.get(Document, job.document_id) if job.document_id else None
    job.attempt_count += 1
    job.last_attempt_at = datetime.utcnow()
    if document is None:
        job.status = "FAILED"
        job.error_code = "DOCUMENT_NOT_FOUND"
        job.error_message = "The document for this sync job no longer exists."
        db.commit()
        return {"job_id": job.id, "status": job.status, "error_code": job.error_code}
    try:
        encrypted = encrypt_file_for_backup(Path(document.original_path), user.id)
        db.add(
            EncryptionMetadata(
                owner_id=user.id,
                document_id=document.id,
                nonce_hex=encrypted.nonce_hex,
                ciphertext_hash=encrypted.ciphertext_hash,
                key_reference=encrypted.key_reference,
            )
        )
        metadata = GoogleDriveStorageProvider().upload(encrypted.encrypted_path, remote_name_for_document(document))
        if metadata.sha256 != encrypted.ciphertext_hash:
            raise RuntimeError("Remote hash verification failed.")
        document.cloud_provider = "google_drive"
        document.cloud_file_id = metadata.object_id
        document.remote_hash = metadata.sha256
        document.encrypted = True
        document.encryption_version = encrypted.encryption_version
        document.sync_status = "SYNCED"
        document.last_synced_at = datetime.utcnow()
        job.status = "COMPLETED"
        db.add(CloudFile(owner_id=user.id, document_id=document.id, provider="google_drive", remote_id=metadata.object_id, remote_path=metadata.path, hash=metadata.sha256, version=document.version, last_synced_at=document.last_synced_at))
    except GoogleDriveNotConfigured as exc:
        document.sync_status = "PENDING_UPLOAD"
        job.status = "FAILED_RETRYABLE" if job.attempt_count < 3 else "FAILED"
        job.error_code = "GOOGLE_DRIVE_NOT_CONNECTED"
        job.error_message = str(exc)
    except Exception as exc:
        document.sync_status = "SYNC_FAILED"
        job.status = "FAILED_RETRYABLE" if job.attempt_count < 3 else "FAILED"
        job.error_code = "SYNC_ERROR"
        job.error_message = str(exc)
    db.commit()
    return {"job_id": job.id, "status": job.status, "document_sync_status": document.sync_status, "error_code": job.error_code}


def sync_status(db: Session, user: User) -> dict:
    docs = db.query(Document).filter(Document.owner_id == user.id).all()
    jobs = db.query(SyncJob).filter(SyncJob.owner_id == user.id).all()
    return {
        "google_drive": google_status(db, user),
        "documents_total": len(docs),
        "synced": len([doc for doc in docs if doc.sync_status == "SYNCED"]),
        "pending": len([doc for doc in docs if doc.sync_status in {"PENDING_UPLOAD", "SYNCING"}]),
        "failed": len([doc for doc in docs if doc.sync_status == "SYNC_FAILED"]),
        "local_only": len([doc for doc in docs if doc.sync_status == "LOCAL_ONLY"]),
        "jobs": {"total": len(jobs), "pending": len([job for job in jobs if job.status in {"PENDING", "FAILED_RETRYABLE"}])},
    }


def create_share_link(db: Session, user: User, document: Document, expires_hours: int = 24, download_allowed: bool = True) -> dict:
    token = secrets.token_urlsafe(32)
    link = ShareLink(owner_id=user.id, document_id=document.id, token_hash=sha256_bytes(token.encode("utf-8")), expires_at=datetime.utcnow() + timedelta(hours=expires_hours), download_allowed=download_allowed)
    db.add(link)
    db.add(AuditLog(owner_id=user.id, action="DOCUMENT_SHARED", object_type="Document", object_id=document.id, new_value_json={"method": "temporary_link", "expires_hours": expires_hours}))
    db.commit()
    return {"id": link.id, "token": token, "expires_at": link.expires_at, "download_allowed": link.download_allowed}


def validate_share_token(db: Session, token: str) -> ShareLink:
    token_hash = sha256_bytes(token.encode("utf-8"))
    link = db.query(ShareLink).filter(ShareLink.token_hash == token_hash).first()
    if link is None:
        raise ValueError("Share link was not found.")
    if link.revoked_at is not None:
        raise PermissionError("Share link has been revoked.")
    if link.expires_at <= datetime.utcnow():
        raise TimeoutError("Share link has expired.")
    return link


def export_user_data(db: Session, user: User) -> Path:
    export_root = settings.storage_root / user.id / "exports"
    export_root.mkdir(parents=True, exist_ok=True)
    target = export_root / f"LIFEflow_Export_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}.zip"
    documents = db.query(Document).filter(Document.owner_id == user.id).all()
    tasks = db.query(AuditLog).filter(AuditLog.owner_id == user.id).all()
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("metadata/documents.json", json_rows(documents))
        archive.writestr("metadata/audit_logs.json", json_rows(tasks))
        for document in documents:
            path = Path(document.original_path)
            if path.exists():
                archive.write(path, f"documents/{document.id}_{path.name}")
    return target


def delete_account_data(db: Session, user: User) -> dict:
    counts = {
        "documents": db.query(Document).filter(Document.owner_id == user.id).count(),
        "sync_jobs": db.query(SyncJob).filter(SyncJob.owner_id == user.id).count(),
        "share_links": db.query(ShareLink).filter(ShareLink.owner_id == user.id).count(),
    }
    return {"requires_confirmation": True, "would_remove": counts, "google_drive_files": "not_deleted_without_real_drive_connection"}


def remote_name_for_document(document: Document) -> str:
    safe_title = "".join(char if char.isalnum() or char in {"-", "_", "."} else "_" for char in document.title)
    return f"{datetime.utcnow().date().isoformat()}_{document.id}_{safe_title}.lifeflow.enc"


def mask_account(account: str) -> str:
    if "@" not in account:
        return "connected-account"
    name, domain = account.split("@", 1)
    return f"{name[:2]}***@{domain}"


def json_rows(rows) -> str:
    import json

    return json.dumps([{column.name: getattr(row, column.name) for column in row.__table__.columns if "token" not in column.name.lower()} for row in rows], default=str, indent=2)

