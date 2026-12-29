import secrets
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.dependencies import current_user
from app.models.core import User, ShareLink, Document

router = APIRouter(prefix="/shares", tags=["shares"])

@router.post("/")
def create_share_link(document_id: str, expires_in_hours: int = 24, download_allowed: bool = True, db: Session = Depends(get_db), current_user: User = Depends(current_user)):
    doc = db.query(Document).filter(Document.id == document_id, Document.owner_id == current_user.id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
        
    token = secrets.token_urlsafe(32)
    
    import hashlib
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    
    share = ShareLink(
        owner_id=current_user.id,
        document_id=document_id,
        token_hash=token_hash,
        expires_at=datetime.utcnow() + timedelta(hours=expires_in_hours),
        download_allowed=download_allowed
    )
    db.add(share)
    db.commit()
    
    return {
        "share_id": share.id,
        "token": token,  # Only shown once
        "expires_at": share.expires_at,
        "url": f"/share/{token}"
    }

@router.get("/")
def list_shares(db: Session = Depends(get_db), current_user: User = Depends(current_user)):
    shares = db.query(ShareLink).filter(ShareLink.owner_id == current_user.id, ShareLink.revoked_at == None).all()
    return [{
        "id": s.id,
        "document_id": s.document_id,
        "expires_at": s.expires_at,
        "download_allowed": s.download_allowed,
        "download_count": s.download_count
    } for s in shares]

@router.delete("/{share_id}")
def revoke_share(share_id: str, db: Session = Depends(get_db), current_user: User = Depends(current_user)):
    share = db.query(ShareLink).filter(ShareLink.id == share_id, ShareLink.owner_id == current_user.id).first()
    if not share:
        raise HTTPException(status_code=404, detail="Share not found")
        
    share.revoked_at = datetime.utcnow()
    db.commit()
    return {"status": "success", "message": "Share link revoked"}
