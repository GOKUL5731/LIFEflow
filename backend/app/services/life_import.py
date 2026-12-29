import asyncio
from datetime import datetime, timedelta
from typing import Any
from sqlalchemy.orm import Session

from app.auth.token_store import TokenStore, get_or_create_encryption_key
from app.config import settings
from app.extraction.service import classify_document_text, extract_document_fields
from app.finance.service import create_asset_from_receipt, create_expense_from_receipt
from app.temporal.service import extract_due_at
from app.models import (
    ActionCandidate,
    Document,
    Expense,
    LifeImportJob,
    Source,
    StorageConnection,
    Task,
    User,
    Warranty,
)
from app.ocr.service import extract_text
from app.services.gmail_service import GmailService
from app.services.photos_service import PhotosService
from app.services.google_sync_service import GoogleSyncService
from app.storage.google_drive import GoogleDriveStorageProvider
from app.tasks.service import create_task


class LifeImportService:
    def __init__(self, db: Session, user: User):
        self.db = db
        self.user = user
        self.job: LifeImportJob | None = None
        self.token_store = TokenStore(get_or_create_encryption_key(settings.encryption_key_file))
    
    def create_job(self, sources: list[str]) -> LifeImportJob:
        self.job = LifeImportJob(
            owner_id=self.user.id,
            status="PENDING",
            sources_json=sources,
            started_at=datetime.utcnow(),
        )
        self.db.add(self.job)
        self.db.commit()
        self.db.refresh(self.job)
        return self.job
    
    def update_progress(self, progress: float, items_found: int = 0, items_processed: int = 0):
        if self.job:
            self.job.progress = progress
            self.job.items_found = items_found
            self.job.items_processed = items_processed
            self.db.commit()
    
    def add_error(self, error: str, context: str = ""):
        if self.job:
            self.job.errors_json.append({"error": error, "context": context, "timestamp": datetime.utcnow().isoformat()})
            self.db.commit()
    
    def record_created(self, record_type: str, count: int = 1):
        if self.job:
            if not self.job.created_records_json:
                self.job.created_records_json = {}
            self.job.created_records_json[record_type] = self.job.created_records_json.get(record_type, 0) + count
            self.db.commit()
    
    def get_connection(self, provider: str, service: str = "default") -> StorageConnection | None:
        return self.db.query(StorageConnection).filter(
            StorageConnection.owner_id == self.user.id,
            StorageConnection.provider == provider,
            StorageConnection.service == service,
        ).first()
    
    def load_token(self, conn: StorageConnection) -> dict[str, Any] | None:
        if not conn or not conn.token_reference:
            return None
        return self.token_store.load_token(settings.storage_root / conn.token_reference)
    
    async def import_from_drive(self) -> dict[str, int]:
        conn = self.get_connection("google_drive")
        if not conn or conn.status != "CONNECTED":
            return {}
        
        token_data = self.load_token(conn)
        if not token_data:
            return {}
        
        drive = GoogleDriveStorageProvider(token_data)
        records = {"documents": 0, "expenses": 0, "assets": 0, "warranties": 0}
        
        try:
            files = await drive.list(prefix="")
            self.update_progress(0.1, len(files), 0)
            
            for i, file in enumerate(files):
                try:
                    existing = self.db.query(Document).filter(
                        Document.owner_id == self.user.id,
                        Document.cloud_file_id == file.object_id
                    ).first()
                    
                    if existing:
                        continue
                    
                    source = Source(
                        owner_id=self.user.id,
                        source_type="GOOGLE_DRIVE",
                        original_name=file.path,
                        content_hash=file.sha256,
                        metadata_json={"drive_id": file.object_id, "size": file.size},
                    )
                    self.db.add(source)
                    self.db.flush()
                    
                    doc = Document(
                        owner_id=self.user.id,
                        title=file.path,
                        type="UNKNOWN",
                        original_path=f"drive://{file.object_id}",
                        cloud_provider="google_drive",
                        cloud_file_id=file.object_id,
                        hash=file.sha256,
                        source_id=source.id,
                        metadata_json={"drive_id": file.object_id},
                    )
                    self.db.add(doc)
                    self.db.flush()
                    
                    classification = classify_document_text("", file.path)
                    doc.type = classification["document_type"]
                    doc.category = classification["document_type"]
                    
                    self.record_created("documents")
                    records["documents"] += 1
                    
                    if doc.type in ["RECEIPT", "INVOICE"]:
                        self.record_created("expenses")
                        records["expenses"] += 1
                    
                    self.update_progress(0.1 + (i / len(files)) * 0.3, len(files), i + 1)
                    
                except Exception as e:
                    self.add_error(str(e), f"Drive file {file.object_id}")
            
        except Exception as e:
            self.add_error(str(e), "Drive import")
        
        return records
    
    async def import_from_gmail(self) -> dict[str, int]:
        conn = self.get_connection("google", "gmail")
        if not conn or conn.status != "CONNECTED":
            return {}
        
        token_data = self.load_token(conn)
        if not token_data:
            return {}
        
        gmail = GmailService(token_data)
        records = {"emails": 0, "tasks": 0, "reminders": 0}
        
        try:
            emails = await gmail.search_important_emails(days=30)
            self.update_progress(0.4, len(emails), 0)
            
            for i, email in enumerate(emails):
                try:
                    source = Source(
                        owner_id=self.user.id,
                        source_type="GMAIL",
                        original_name=email.get("subject", "No subject"),
                        metadata_json={
                            "message_id": email.get("id"),
                            "thread_id": email.get("thread_id"),
                            "date": email.get("date"),
                        },
                    )
                    self.db.add(source)
                    self.db.flush()
                    
                    body = email.get("body", "")
                    subject = email.get("subject", "")
                    text = f"{subject}\n\n{body}"
                    
                    deadline, _ = extract_due_at(text)
                    
                    if deadline:
                        task = create_task(
                            self.db,
                            self.user,
                            subject or "Email task",
                            text,
                            deadline,
                        )
                        self.record_created("tasks")
                        records["tasks"] += 1
                    
                    self.record_created("emails")
                    records["emails"] += 1
                    
                    self.update_progress(0.4 + (i / len(emails)) * 0.2, len(emails), i + 1)
                    
                except Exception as e:
                    self.add_error(str(e), f"Gmail email {email.get('id')}")
            
        except Exception as e:
            self.add_error(str(e), "Gmail import")
        
        return records
    
    async def import_from_photos(self) -> dict[str, int]:
        conn = self.get_connection("google", "photos")
        if not conn or conn.status != "CONNECTED":
            return {}
        
        token_data = self.load_token(conn)
        if not token_data:
            return {}
        
        photos = PhotosService(token_data)
        records = {"photos": 0, "documents": 0}
        
        try:
            media_items = await photos.list_media_items(page_size=50)
            self.update_progress(0.6, len(media_items), 0)
            
            for i, item in enumerate(media_items):
                try:
                    filename = item.get("filename", "")
                    mime_type = item.get("mimeType", "")
                    
                    if not any(ext in filename.lower() for ext in [".pdf", ".jpg", ".jpeg", ".png"]):
                        continue
                    
                    existing = self.db.query(Document).filter(
                        Document.owner_id == self.user.id,
                        Document.metadata_json["photos_id"].astext == item.get("id")
                    ).first()
                    
                    if existing:
                        continue
                    
                    source = Source(
                        owner_id=self.user.id,
                        source_type="GOOGLE_PHOTOS",
                        original_name=filename,
                        metadata_json={"photos_id": item.get("id"), "mime_type": mime_type},
                    )
                    self.db.add(source)
                    self.db.flush()
                    
                    doc = Document(
                        owner_id=self.user.id,
                        title=filename,
                        type="UNKNOWN",
                        original_path=f"photos://{item.get('id')}",
                        mime_type=mime_type,
                        hash=item.get("id", ""),
                        source_id=source.id,
                        metadata_json={"photos_id": item.get("id")},
                    )
                    self.db.add(doc)
                    self.db.flush()
                    
                    classification = classify_document_text("", filename)
                    doc.type = classification["document_type"]
                    doc.category = classification["document_type"]
                    
                    self.record_created("documents")
                    records["documents"] += 1
                    self.record_created("photos")
                    records["photos"] += 1
                    
                    self.update_progress(0.6 + (i / len(media_items)) * 0.2, len(media_items), i + 1)
                    
                except Exception as e:
                    self.add_error(str(e), f"Photos item {item.get('id')}")
            
        except Exception as e:
            self.add_error(str(e), "Photos import")
        
        return records
    
    async def run_import(self, sources: list[str]) -> dict[str, Any]:
        self.create_job(sources)
        self.job.status = "CONNECTING"
        self.db.commit()
        
        results = {}
        
        # Use GoogleSyncService for real integration
        sync_service = GoogleSyncService(self.db, self.user)
        
        try:
            if "drive" in sources:
                self.job.status = "SCANNING"
                self.db.commit()
                drive_result = await sync_service.sync_drive(self.job.id)
                results["drive"] = drive_result
            
            if "gmail" in sources:
                self.job.status = "DISCOVERING"
                self.db.commit()
                gmail_result = await sync_service.sync_gmail(self.job.id, days=30)
                results["gmail"] = gmail_result
            
            if "photos" in sources:
                self.job.status = "DISCOVERING"
                self.db.commit()
                photos_result = await sync_service.sync_photos(self.job.id)
                results["photos"] = photos_result
            
            self.job.status = "COMPLETED"
            self.job.completed_at = datetime.utcnow()
            self.job.progress = 1.0
            self.db.commit()
            
        except Exception as e:
            self.job.status = "FAILED"
            self.add_error(str(e), "import")
            self.db.commit()
        
        return {
            "job_id": self.job.id,
            "status": self.job.status,
            "results": results,
            "created_records": self.job.created_records_json,
            "errors": self.job.errors_json,
        }
