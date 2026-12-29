import time
from datetime import datetime
from sqlalchemy.orm import Session
from app.models.core import SyncJob, CloudFile, Document
from app.services.storage.local_storage import LocalStorageProvider
from app.services.storage.google_drive import GoogleDriveProvider
from app.services.storage.encryption import VaultEncryption

class SyncManager:
    def __init__(self, db: Session, local_provider: LocalStorageProvider, vault_encryption: VaultEncryption):
        self.db = db
        self.local_provider = local_provider
        self.vault_encryption = vault_encryption

    def process_pending_jobs(self, google_provider: GoogleDriveProvider):
        jobs = self.db.query(SyncJob).filter(SyncJob.status == "PENDING").all()
        
        # In a real background worker, this would use async/await and be managed by Celery/ARQ.
        for job in jobs:
            try:
                if job.operation == "UPLOAD":
                    self._process_upload(job, google_provider)
                elif job.operation == "DELETE":
                    self._process_delete(job, google_provider)
            except Exception as e:
                job.attempt_count += 1
                job.last_attempt_at = datetime.utcnow()
                job.error_message = str(e)
                if job.attempt_count >= 3:
                    job.status = "SYNC_FAILED"
                self.db.commit()

    def _process_upload(self, job: SyncJob, google_provider: GoogleDriveProvider):
        doc = self.db.query(Document).filter(Document.id == job.document_id).first()
        if not doc or not doc.local_path:
            job.status = "SYNC_FAILED"
            job.error_message = "Local document not found."
            self.db.commit()
            return

        # Ensure LIFEflow root and category folder exists
        root_id = google_provider.ensure_folder("LIFEflow AI")
        cat_folder = doc.category or "Documents"
        folder_id = google_provider.ensure_folder(cat_folder, parent_id=root_id)

        # Encrypt the file
        local_full_path = self.local_provider._get_full_path(doc.local_path)
        encrypted_path = str(local_full_path) + ".enc"
        
        nonce, cipher_hash = self.vault_encryption.encrypt_file(str(local_full_path), encrypted_path)
        
        try:
            remote_name = f"{doc.created_at.strftime('%Y-%m-%d')}_{doc.title.replace(' ', '_')}.enc"
            remote_meta = google_provider.upload_file(encrypted_path, remote_name, "application/octet-stream", parent_id=folder_id)
            
            # Verify hash if possible (Google provides sha256Checksum for some files, otherwise we skip or handle)
            remote_hash = remote_meta.get("hash")
            
            cloud_file = self.db.query(CloudFile).filter(CloudFile.document_id == doc.id).first()
            if not cloud_file:
                cloud_file = CloudFile(
                    owner_id=doc.owner_id,
                    document_id=doc.id,
                    provider="GOOGLE_DRIVE",
                )
                self.db.add(cloud_file)
                
            cloud_file.remote_id = remote_meta.get("id")
            cloud_file.remote_path = remote_name
            cloud_file.hash = remote_hash
            cloud_file.last_synced_at = datetime.utcnow()
            
            doc.sync_status = "SYNCED"
            doc.cloud_provider = "GOOGLE_DRIVE"
            doc.cloud_file_id = remote_meta.get("id")
            doc.cloud_folder_id = folder_id
            doc.encrypted = True
            
            job.status = "SYNCED"
            job.last_attempt_at = datetime.utcnow()
            self.db.commit()
            
        finally:
            import os
            if os.path.exists(encrypted_path):
                os.remove(encrypted_path)

    def _process_delete(self, job: SyncJob, google_provider: GoogleDriveProvider):
        cloud_file = self.db.query(CloudFile).filter(CloudFile.document_id == job.document_id).first()
        if cloud_file and cloud_file.remote_id:
            google_provider.delete_file(cloud_file.remote_id)
            self.db.delete(cloud_file)
            
        job.status = "SYNCED"
        job.last_attempt_at = datetime.utcnow()
        self.db.commit()
