from datetime import datetime, timedelta
from typing import Any, Dict, Optional
from sqlalchemy.orm import Session

from app.models import (
    User,
    StorageConnection,
    Document,
    LifeImportJob,
    Source,
)
from app.auth.token_store import TokenStore
from app.config import settings
from app.storage.google_drive import GoogleDriveStorageProvider, google_drive_configured
from app.services.gmail_real_service import GmailService
from app.services.photos_real_service import PhotosService
from app.ocr.service import extract_text
from app.extraction.service import classify_document_text, extract_document_fields
from app.tasks.service import create_task
from app.temporal.service import extract_due_at


class GoogleSyncService:
    """Service for synchronizing with Google services"""
    
    def __init__(self, db: Session, user: User):
        self.db = db
        self.user = user
        self.token_store = TokenStore(settings.encryption_key_file)
    
    def _get_token(self, provider: str, service: str = "default") -> Optional[Dict[str, Any]]:
        """Get encrypted token for a provider"""
        conn = self.db.query(StorageConnection).filter(
            StorageConnection.owner_id == self.user.id,
            StorageConnection.provider == provider,
            StorageConnection.service == service,
            StorageConnection.status == "CONNECTED"
        ).first()
        
        if not conn or not conn.token_reference:
            return None
        
        return self.token_store.get(conn.token_reference)
    
    async def sync_drive(self, job_id: str) -> Dict[str, Any]:
        """Sync Google Drive"""
        token = self._get_token("google_drive")
        if not token:
            return {"error": "Drive not connected", "processed": 0}
        
        provider = GoogleDriveStorageProvider(token)
        
        try:
            # Ensure folder structure
            await provider._ensure_lifeflow_structure()
            
            # List files in LIFEflow folders
            # This is a simplified implementation
            # In production, would use actual Drive API list with folder filtering
            
            return {
                "processed": 0,
                "message": "Drive sync completed (placeholder implementation)",
            }
        except Exception as e:
            return {"error": str(e), "processed": 0}
    
    async def sync_gmail(self, job_id: str, days: int = 30) -> Dict[str, Any]:
        """Sync Gmail"""
        token = self._get_token("google", "gmail")
        if not token:
            return {"error": "Gmail not connected", "processed": 0}
        
        service = GmailService(token)
        
        try:
            # Query for recent messages
            date_filter = f"after:{(datetime.utcnow() - timedelta(days=days)).strftime('%Y/%m/%d')}"
            messages = await service.list_messages(query=date_filter, max_results=50)
            
            processed = 0
            for msg in messages.get("messages", []):
                try:
                    message_id = msg["id"]
                    message = await service.get_message(message_id)
                    
                    # Extract relevant info
                    subject = ""
                    headers = message.get("payload", {}).get("headers", [])
                    for header in headers:
                        if header["name"].lower() == "subject":
                            subject = header["value"]
                            break
                    
                    body = await service.get_message_body(message_id)
                    
                    # Create source record
                    source = Source(
                        owner_id=self.user.id,
                        source_type="GMAIL",
                        original_name=subject,
                        metadata_json={
                            "message_id": message_id,
                            "thread_id": message.get("threadId"),
                            "date": message.get("internalDate"),
                            "from": message.get("payload", {}).get("headers", [{}])[0].get("value", "unknown"),
                        },
                    )
                    self.db.add(source)
                    self.db.flush()
                    
                    # Process for actionability
                    self._process_email(subject, body, source.id)
                    
                    processed += 1
                except Exception as e:
                    print(f"Failed to process message {msg.get('id')}: {e}")
            
            return {"processed": processed, "message": f"Processed {processed} emails"}
        except Exception as e:
            return {"error": str(e), "processed": 0}
    
    def _process_email(self, subject: str, body: str, source_id: str):
        """Process email for actionable content"""
        # Simple keyword-based detection
        subject_lower = subject.lower()
        body_lower = body.lower()
        
        full_text = f"{subject} {body}".lower()
        
        # Check for deadlines
        due_at, _ = extract_due_at(full_text)
        
        if due_at:
            # Create task
            task = create_task(
                db=self.db,
                user=self.user,
                title=subject,
                description=f"From Gmail: {body[:200]}",
                due_at=due_at,
                source_id=source_id,
            )
            
            # Create reminder if due date is in the future
            if due_at > datetime.utcnow():
                from app.models import Reminder
                reminder = Reminder(
                    owner_id=self.user.id,
                    task_id=task.id,
                    remind_at=due_at,
                    status="SCHEDULED",
                )
                self.db.add(reminder)
                self.db.commit()
    
    async def sync_photos(self, job_id: str) -> Dict[str, Any]:
        """Sync Google Photos"""
        token = self._get_token("google", "photos")
        if not token:
            return {"error": "Photos not connected", "processed": 0}
        
        service = PhotosService(token)
        
        try:
            # List media items
            media = await service.list_media_items(page_size=50)
            
            processed = 0
            for item in media.get("mediaItems", []):
                try:
                    # Filter for likely documents (not ordinary photos)
                    # This is a simplified filter
                    media_item = await service.get_media_item(item["id"])
                    # In production, would use vision/classification to identify documents
                    
                    processed += 1
                except Exception as e:
                    print(f"Failed to process media item {item.get('id')}: {e}")
            
            return {
                "processed": processed,
                "message": f"Scanned {processed} photos (document filtering not implemented)",
            }
        except Exception as e:
            return {"error": str(e), "processed": 0}
    
    async def run_full_sync(self, job_id: str, sources: list[str]) -> Dict[str, Any]:
        """Run full sync across all enabled sources"""
        results = {}
        
        if "drive" in sources:
            results["drive"] = await self.sync_drive(job_id)
        
        if "gmail" in sources:
            results["gmail"] = await self.sync_gmail(job_id)
        
        if "photos" in sources:
            results["photos"] = await self.sync_photos(job_id)
        
        return results
