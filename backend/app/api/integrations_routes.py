from datetime import datetime, timedelta
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.auth.google_oauth import (
    build_google_auth_url,
    build_identity_auth_url,
    build_drive_auth_url,
    build_gmail_auth_url,
    build_photos_auth_url,
    build_full_auth_url,
    exchange_code_for_tokens,
    generate_oauth_state,
    get_user_info,
    GoogleOAuthNotConfigured,
)
from app.auth.security import create_access_token
from app.auth.token_store import TokenStore, get_or_create_encryption_key
from app.config import settings
from app.database.session import get_db
from app.dependencies import current_user, get_optional_user
from app.models import LifeImportJob, StorageConnection, User
from app.services.gmail_service import GmailService
from app.services.photos_service import PhotosService
from app.storage.google_drive import GoogleDriveStorageProvider, google_drive_configured
from app.services.life_import import LifeImportService


router = APIRouter()


SCOPES = {
    "openid": ["openid", "email", "profile"],
    "drive": ["https://www.googleapis.com/auth/drive"],
    "gmail": ["https://www.googleapis.com/auth/gmail.readonly"],
    "photos": ["https://www.googleapis.com/auth/photoslibrary.readonly"],
}


def get_token_store() -> TokenStore:
    key = get_or_create_encryption_key(settings.encryption_key_file)
    return TokenStore(key)


def get_connection(db: Session, user: User, provider: str, service: str = "default") -> StorageConnection | None:
    return db.query(StorageConnection).filter(
        StorageConnection.owner_id == user.id,
        StorageConnection.provider == provider,
        StorageConnection.service == service,
    ).first()


def resolve_token_path(token_reference: str) -> Path:
    path = Path(token_reference)
    return path if path.is_absolute() else settings.storage_root / path


@router.get("/integrations/status")
def get_integrations_status(user: User = Depends(current_user), db: Session = Depends(get_db)):
    drive_conn = get_connection(db, user, "google_drive")
    gmail_conn = get_connection(db, user, "google", "gmail")
    photos_conn = get_connection(db, user, "google", "photos")
    
    return {
        "google_account": {
            "connected": bool(user.google_id),
            "email": user.email,
            "name": user.google_name,
            "picture": user.google_picture,
        },
        "google_drive": {
            "configured": google_drive_configured(),
            "connected": bool(drive_conn and drive_conn.status == "CONNECTED"),
            "status": drive_conn.status if drive_conn else "NOT_CONNECTED",
            "account_id": drive_conn.account_id if drive_conn else None,
            "last_sync_at": drive_conn.last_sync_at if drive_conn else None,
        },
        "gmail": {
            "configured": google_drive_configured(),
            "connected": bool(gmail_conn and gmail_conn.status == "CONNECTED"),
            "status": gmail_conn.status if gmail_conn else "NOT_CONNECTED",
            "account_id": gmail_conn.account_id if gmail_conn else None,
            "last_sync_at": gmail_conn.last_sync_at if gmail_conn else None,
        },
        "photos": {
            "configured": google_drive_configured(),
            "connected": bool(photos_conn and photos_conn.status == "CONNECTED"),
            "status": photos_conn.status if photos_conn else "NOT_CONNECTED",
            "account_id": photos_conn.account_id if photos_conn else None,
            "last_sync_at": photos_conn.last_sync_at if photos_conn else None,
        },
    }


@router.post("/integrations/google/auth")
def start_google_auth(service: str = Query("openid"), db: Session = Depends(get_db), user: User | None = Depends(get_optional_user)):
    if not google_drive_configured():
        raise HTTPException(status_code=400, detail="Google OAuth is not configured")
    
    state = generate_oauth_state()
    redirect_uri = f"http://localhost:8000/api/integrations/google/callback?service={service}"
    
    # Use service-specific auth URLs
    if service == "openid":
        auth_url = build_identity_auth_url(redirect_uri, state)
    elif service == "drive":
        auth_url = build_drive_auth_url(redirect_uri, state)
    elif service == "gmail":
        auth_url = build_gmail_auth_url(redirect_uri, state)
    elif service == "photos":
        auth_url = build_photos_auth_url(redirect_uri, state)
    elif service == "all":
        auth_url = build_full_auth_url(redirect_uri, state)
    else:
        auth_url = build_identity_auth_url(redirect_uri, state)
    
    if user:
        conn = get_connection(db, user, "google", service)
        if conn is None:
            conn = StorageConnection(
                owner_id=user.id,
                provider="google",
                service=service,
                status="OAUTH_PENDING",
            )
            db.add(conn)
        conn.token_reference = f"oauth-state:{state}"
        db.commit()
    
    return {"authorization_url": auth_url, "state": state}


@router.get("/integrations/google/callback")
async def google_callback(
    code: str | None = None,
    error: str | None = None,
    state: str | None = None,
    service: str = Query("openid"),
    db: Session = Depends(get_db),
):
    if error:
        raise HTTPException(status_code=400, detail=f"OAuth denied: {error}")
    
    if not code or not state:
        raise HTTPException(status_code=400, detail="Missing code or state")
    
    conn = db.query(StorageConnection).filter(
        StorageConnection.token_reference == f"oauth-state:{state}"
    ).first()
    
    if not conn:
        raise HTTPException(status_code=400, detail="Invalid state")
    
    try:
        redirect_uri = f"http://localhost:8000/api/integrations/google/callback?service={service}"
        tokens = await exchange_code_for_tokens(code, redirect_uri)
        user_info = await get_user_info(tokens["access_token"])
        
        user = db.query(User).filter(User.google_id == user_info.get("id")).first()
        
        if not user:
            user = db.query(User).filter(User.email == user_info.get("email")).first()
            if user:
                user.google_id = user_info.get("id")
                user.google_name = user_info.get("name")
                user.google_picture = user_info.get("picture")
            else:
                user = User(
                    email=user_info.get("email"),
                    google_id=user_info.get("id"),
                    google_name=user_info.get("name"),
                    google_picture=user_info.get("picture"),
                )
                db.add(user)
                db.flush()
        else:
            user.google_name = user_info.get("name")
            user.google_picture = user_info.get("picture")
        
        conn.status = "CONNECTED"
        conn.connected_at = datetime.utcnow()
        conn.account_id = user_info.get("email")
        conn.scopes_json = SCOPES.get(service, SCOPES["openid"])
        
        if service == "drive":
            conn.provider = "google_drive"
            conn.service = "default"
        else:
            conn.provider = "google"
            conn.service = service
        
        tokens["expires_at"] = (datetime.utcnow() + timedelta(seconds=tokens.get("expires_in", 3600))).isoformat()
        
        token_store = get_token_store()
        token_path = settings.storage_root / "tokens" / user.id / f"{conn.provider}_{conn.service}.json"
        token_store.store_token(token_path, tokens)
        conn.token_reference = token_path.relative_to(settings.storage_root).as_posix()
        
        db.commit()
        
        access_token = create_access_token(user.id)
        
        return {
            "status": "CONNECTED",
            "access_token": access_token,
            "token_type": "bearer",
            "user": {
                "id": user.id,
                "email": user.email,
                "name": user.google_name,
                "picture": user.google_picture,
            },
        }
    except Exception as e:
        conn.status = "FAILED"
        db.commit()
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/integrations/{provider}/disconnect")
def disconnect_integration(
    provider: str,
    service: str = Query("default"),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    conn = get_connection(db, user, provider, service)
    if not conn:
        raise HTTPException(status_code=404, detail="Connection not found")
    
    if conn.token_reference:
        token_store = get_token_store()
        token_path = resolve_token_path(conn.token_reference)
        token_store.delete_token(token_path)
    
    conn.status = "DISCONNECTED"
    conn.token_reference = None
    db.commit()
    
    return {"status": "DISCONNECTED"}


@router.post("/integrations/gmail/sync")
async def sync_gmail(
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    conn = get_connection(db, user, "google", "gmail")
    if not conn or conn.status != "CONNECTED":
        raise HTTPException(status_code=400, detail="Gmail not connected")
    
    token_store = get_token_store()
    token_path = resolve_token_path(conn.token_reference)
    token_data = token_store.load_token(token_path)
    
    if not token_data:
        raise HTTPException(status_code=400, detail="Token not found")
    
    gmail = GmailService(token_data)
    emails = await gmail.search_important_emails(days=7)
    
    conn.last_sync_at = datetime.utcnow()
    db.commit()
    
    return {"status": "SYNCED", "emails_processed": len(emails)}


@router.post("/integrations/photos/sync")
async def sync_photos(
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    conn = get_connection(db, user, "google", "photos")
    if not conn or conn.status != "CONNECTED":
        raise HTTPException(status_code=400, detail="Photos not connected")
    
    token_store = get_token_store()
    token_path = resolve_token_path(conn.token_reference)
    token_data = token_store.load_token(token_path)
    
    if not token_data:
        raise HTTPException(status_code=400, detail="Token not found")
    
    photos = PhotosService(token_data)
    media_items = await photos.list_media_items(page_size=25)
    
    conn.last_sync_at = datetime.utcnow()
    db.commit()
    
    return {"status": "SYNCED", "media_items": len(media_items)}


@router.post("/integrations/life-import")
async def run_life_import(
    sources: list[str] = Query([]),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    if not sources:
        sources = []
        if get_connection(db, user, "google_drive") and get_connection(db, user, "google_drive").status == "CONNECTED":
            sources.append("drive")
        if get_connection(db, user, "google", "gmail") and get_connection(db, user, "google", "gmail").status == "CONNECTED":
            sources.append("gmail")
        if get_connection(db, user, "google", "photos") and get_connection(db, user, "google", "photos").status == "CONNECTED":
            sources.append("photos")
    
    if not sources:
        raise HTTPException(status_code=400, detail="No connected sources available")
    
    import_service = LifeImportService(db, user)
    result = await import_service.run_import(sources)
    
    return result


@router.get("/integrations/life-import/{job_id}")
def get_import_job(
    job_id: str,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    job = db.query(LifeImportJob).filter(
        LifeImportJob.id == job_id,
        LifeImportJob.owner_id == user.id,
    ).first()
    
    if not job:
        raise HTTPException(status_code=404, detail="Import job not found")
    
    return {
        "id": job.id,
        "status": job.status,
        "progress": job.progress,
        "items_found": job.items_found,
        "items_processed": job.items_processed,
        "created_records": job.created_records_json,
        "errors": job.errors_json,
        "started_at": job.started_at,
        "completed_at": job.completed_at,
    }
