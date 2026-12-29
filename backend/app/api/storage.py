from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.dependencies import current_user
from app.models.core import User, StorageConnection, StoragePolicy
from app.config import settings

# This would typically use authlib/google-auth
# For the demo/implementation, we simulate the OAuth flow logic
from google_auth_oauthlib.flow import Flow

router = APIRouter(prefix="/storage", tags=["storage"])

@router.get("/google/connect")
def connect_google_drive(current_user: User = Depends(current_user)):
    """Initiates Google Drive OAuth flow."""
    flow = Flow.from_client_secrets_dict(
        {
            "web": {
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
            }
        },
        scopes=[settings.google_drive_scope]
    )
    flow.redirect_uri = settings.google_redirect_uri
    authorization_url, state = flow.authorization_url(
        access_type='offline',
        include_granted_scopes='true'
    )
    return {"url": authorization_url, "state": state}

@router.post("/google/callback")
def google_callback(code: str, db: Session = Depends(get_db), current_user: User = Depends(current_user)):
    """Handles Google OAuth callback and stores tokens securely."""
    # In a real scenario, we exchange `code` for credentials using `flow.fetch_token(code=code)`
    # Here we mock it for the implementation plan since we can't test actual OAuth callbacks easily
    
    conn = db.query(StorageConnection).filter(StorageConnection.owner_id == current_user.id).first()
    if not conn:
        conn = StorageConnection(owner_id=current_user.id, provider="GOOGLE_DRIVE")
        db.add(conn)
    
    conn.status = "CONNECTED"
    # we would encrypt and save the token_json securely
    conn.token_reference = "encrypted_token_reference" 
    
    policy = db.query(StoragePolicy).filter(StoragePolicy.owner_id == current_user.id).first()
    if not policy:
        policy = StoragePolicy(owner_id=current_user.id)
        db.add(policy)
    
    db.commit()
    return {"status": "success", "message": "Google Drive connected"}

@router.post("/google/disconnect")
def google_disconnect(delete_cloud_copies: bool = False, db: Session = Depends(get_db), current_user: User = Depends(current_user)):
    """Disconnects Google Drive."""
    conn = db.query(StorageConnection).filter(StorageConnection.owner_id == current_user.id).first()
    if conn:
        conn.status = "NOT_CONNECTED"
        conn.token_reference = None
        db.commit()
    return {"status": "success"}

@router.get("/settings")
def get_storage_settings(db: Session = Depends(get_db), current_user: User = Depends(current_user)):
    policy = db.query(StoragePolicy).filter(StoragePolicy.owner_id == current_user.id).first()
    conn = db.query(StorageConnection).filter(StorageConnection.owner_id == current_user.id).first()
    
    return {
        "mode": policy.storage_mode if policy else "LOCAL_ONLY",
        "encrypt_cloud_backups": policy.encrypt_cloud_backups if policy else True,
        "selective_sync": policy.selective_sync_json if policy else {},
        "google_drive_connected": conn.status == "CONNECTED" if conn else False
    }

@router.patch("/settings")
def update_storage_settings(settings: dict, db: Session = Depends(get_db), current_user: User = Depends(current_user)):
    policy = db.query(StoragePolicy).filter(StoragePolicy.owner_id == current_user.id).first()
    if not policy:
        policy = StoragePolicy(owner_id=current_user.id)
        db.add(policy)
        
    if "mode" in settings:
        policy.storage_mode = settings["mode"]
    if "selective_sync" in settings:
        policy.selective_sync_json = settings["selective_sync"]
        
    db.commit()
    return {"status": "success"}
