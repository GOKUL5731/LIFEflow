from fastapi import APIRouter, Depends, UploadFile, File, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional

from app.dependencies import current_user
from app.models import User
from app.database.session import get_db
from app.services.speech_service import get_speech_service
from app.temporal.service import extract_due_at
from app.tasks.service import create_task
from app.models import Task, Reminder
from datetime import datetime, timedelta
import tempfile
import os

router = APIRouter()


class TranscriptionRequest(BaseModel):
    audio_format: str = "wav"
    language: str = "en"


@router.post("/api/speech/transcribe")
async def transcribe_audio(
    audio: UploadFile = File(...),
    language: str = "en",
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    """Transcribe uploaded audio file"""
    service = get_speech_service()
    
    if service is None:
        raise HTTPException(
            status_code=503,
            detail="Speech recognition not available - Whisper library failed to load (DLL blocked by Application Control policy)"
        )
    
    # Save uploaded file temporarily
    with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as temp_file:
        temp_path = temp_file.name
        content = await audio.read()
        temp_file.write(content)
    
    try:
        result = service.transcribe_file(temp_path, language)
        
        if not result["success"]:
            raise HTTPException(status_code=500, detail=result.get("error", "Transcription failed"))
        
        return {
            "success": True,
            "text": result["text"],
            "language": result.get("language"),
            "duration": result.get("duration"),
        }
    finally:
        # Clean up temp file
        if os.path.exists(temp_path):
            os.unlink(temp_path)


@router.post("/api/speech/process")
async def process_voice_command(
    audio: UploadFile = File(...),
    language: str = "en",
    auto_create: bool = False,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    """Transcribe and process voice command into task/reminder"""
    service = get_speech_service()
    
    if service is None:
        raise HTTPException(
            status_code=503,
            detail="Speech recognition not available - Whisper library failed to load (DLL blocked by Application Control policy)"
        )
    
    # Save uploaded file temporarily
    with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as temp_file:
        temp_path = temp_file.name
        content = await audio.read()
        temp_file.write(content)
    
    try:
        # Transcribe
        result = service.transcribe_file(temp_path, language)
        
        if not result["success"]:
            raise HTTPException(status_code=500, detail=result.get("error", "Transcription failed"))
        
        text = result["text"]
        
        # Extract temporal information
        due_at, temporal_info = extract_due_at(text)
        
        # Create task if auto_create is enabled
        task_id = None
        reminder_id = None
        
        if auto_create and due_at:
            # Create task
            task = create_task(
                db=db,
                user=user,
                title=text,
                description=f"Voice command: {text}",
                due_at=due_at,
            )
            task_id = task.id
            
            # Create reminder
            if due_at > datetime.utcnow():
                reminder = Reminder(
                    owner_id=user.id,
                    task_id=task_id,
                    remind_at=due_at,
                    status="SCHEDULED",
                )
                db.add(reminder)
                db.commit()
                reminder_id = reminder.id
        
        return {
            "success": True,
            "text": text,
            "language": result.get("language"),
            "duration": result.get("duration"),
            "due_at": due_at.isoformat() if due_at else None,
            "temporal_info": temporal_info,
            "task_id": task_id,
            "reminder_id": reminder_id,
            "auto_created": auto_create,
        }
    finally:
        if os.path.exists(temp_path):
            os.unlink(temp_path)
