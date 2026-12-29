import os
from datetime import datetime
from fastapi import APIRouter, Depends, File, Query, UploadFile
from fastapi.responses import FileResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.api.schemas import (
    ActionConfirmRequest,
    ActionRejectRequest,
    AssetCreate,
    ConflictResolveRequest,
    EvidenceCreate,
    EventCreate,
    ExpenseCreate,
    GoogleDisconnectRequest,
    LoginRequest,
    ObligationCreate,
    RegisterRequest,
    ReminderCreate,
    SearchRequest,
    ShareRequest,
    ShareLinkCreate,
    StorageSettingsPatch,
    TaskCreate,
    TaskPatch,
    TextCaptureRequest,
    WarrantyCreate,
)
from app.auth.security import create_access_token, hash_password, verify_password
from app.api.storage import router as storage_router
from app.api.shares import router as shares_router
from app.api.obligations_routes import router as obligations_router
from app.api.proactive_routes import router as proactive_router
from app.api.workflow_routes import router as workflow_router

from app.common.enums import LifecycleStatus, SourceType, TaskStatus
from app.common.errors import api_error
from app.config import settings
from app.database.session import get_db
from app.dependencies import current_user
from app.evidence.service import add_evidence, EvidenceGraph, EvidenceVerifier
from app.extraction.service import classify_document_text, classify_text, extract_document_fields
from app.capture.service import process_shared_text
from app.finance.service import (
    calculate_ownership_cost,
    create_asset,
    create_asset_from_receipt,
    create_bill_from_extraction,
    create_expense,
    create_expense_from_receipt,
    create_repair,
    create_return_window,
    create_warranty,
    create_warranty_from_receipt,
    detect_duplicate_expense,
    detect_subscription,
    expense_summary,
    get_asset_protection_status,
    match_payment_to_bill,
    transition_warranty,
    update_return_window_status,
)
from app.finance.warranty_reminder import (
    create_bill_reminder,
    create_return_window_reminder,
    create_warranty_reminder,
    update_warranty_status_based_on_date,
    update_warranty_reminders,
)
from app.finance.proof_generator import (
    generate_expense_proof,
    generate_proof_package,
    get_warranty_claim_assistance,
)
from app.finance.receipt_processor import (
    ProductExtraction,
    ReceiptExtraction,
    extract_product_from_item,
    extract_receipt,
)
from app.models import ActionCandidate, Asset, AuditLog, Bill, Conflict, Document, DocumentVersion, Event, Evidence, Expense, Obligation, Reminder, Repair, ReturnWindow, ShareLink, Source, Subscription, Task, User, Warranty
from app.ocr.service import extract_text
from app.search.service import lexical_search
from app.share.service import analyze_to_candidate, confirm_candidate, reject_candidate
from app.storage.filesystem import sha256_bytes, store_upload
from app.storage.sync_manager import (
    complete_google_callback,
    create_share_link,
    delete_account_data,
    disconnect_google,
    export_user_data,
    get_or_create_policy,
    google_status,
    process_sync_jobs,
    queue_document_sync,
    start_google_connect,
    sync_status,
    validate_share_token,
)
from app.tasks.service import create_task, transition_task
from app.services.scan_processor import ScanProcessor, DocumentQualityChecker
from app.services.document_studio import DocumentStudio, RequirementProcessor
from app.services.email_intelligence import EmailIntelligence
from app.api.integrations_routes import router as integrations_router
from app.api.drive_routes import router as drive_router
from app.api.timeline_routes import router as timeline_router
from app.api.intelligence_routes import router as intelligence_router
from app.api.speech_routes import router as speech_router

router = APIRouter()
router.include_router(storage_router, prefix="/api")
router.include_router(shares_router, prefix="/api")
router.include_router(obligations_router, prefix="/api")
router.include_router(proactive_router, prefix="/api")
router.include_router(integrations_router, prefix="/api")
router.include_router(drive_router)
router.include_router(timeline_router, prefix="/api")
router.include_router(intelligence_router, prefix="/api")
router.include_router(speech_router, prefix="/api")


def action_candidate_response(candidate: ActionCandidate) -> dict:
    return {
        "id": candidate.id,
        "intent": candidate.intent,
        "title": candidate.title,
        "description": candidate.description,
        "due_at": candidate.due_at,
        "deadline": candidate.due_at,
        "start_at": candidate.start_at,
        "end_at": candidate.end_at,
        "recurrence": candidate.recurrence,
        "priority": candidate.priority,
        "requirements": candidate.requirements_json,
        "actions": candidate.requirements_json or ([candidate.title] if candidate.intent in {"TASK", "REMINDER", "DEADLINE", "RECURRING_TASK"} else []),
        "entities": candidate.entities_json,
        "source_id": candidate.source_id,
        "confidence": candidate.confidence,
        "confidence_breakdown": candidate.confidence_json,
        "ambiguities": candidate.ambiguities_json,
        "duplicate_candidates": candidate.duplicate_candidates_json,
        "conflict_ids": candidate.conflict_ids_json,
        "status": candidate.status,
        "extraction_version": candidate.extraction_version,
    }


@router.post("/auth/register")
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == payload.email).first():
        raise api_error(409, "EMAIL_EXISTS", "An account with this email already exists.")
    user = User(email=payload.email, password_hash=hash_password(payload.password))
    db.add(user)
    db.commit()
    return {"id": user.id, "email": user.email}


@router.post("/auth/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email).first()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise api_error(401, "BAD_CREDENTIALS", "Email or password is incorrect.")
    return {"access_token": create_access_token(user.id), "token_type": "bearer"}


@router.post("/capture/upload")
async def upload_document(upload: UploadFile = File(...), user: User = Depends(current_user), db: Session = Depends(get_db)):
    try:
        path, digest, size = await store_upload(user.id, upload)
    except ValueError as exc:
        raise api_error(400, "INVALID_UPLOAD", str(exc), retryable=False) from exc
    ocr = await extract_text(path, upload.content_type or "application/octet-stream")
    classification = classify_document_text(ocr.text, upload.filename or "")
    fields = extract_document_fields(ocr.text, classification["document_type"])
    
    # Check document quality
    quality_check = DocumentQualityChecker.check_quality(ocr.text, upload.filename or "")
    
    source = Source(owner_id=user.id, source_type=SourceType.UPLOAD, original_name=upload.filename, content_hash=digest, metadata_json={"size": size})
    db.add(source)
    db.flush()
    doc = Document(
        owner_id=user.id,
        title=upload.filename or "Uploaded document",
        type=classification["document_type"],
        category=classification["document_type"],
        original_path=path,
        local_path=path,
        mime_type=upload.content_type or "application/octet-stream",
        ocr_text=ocr.text,
        hash=digest,
        source_id=source.id,
        confidence=max(ocr.confidence, classification["confidence"] if ocr.text else 0.0),
        processing_method=ocr.provider,
        processing_version=settings.processing_version,
        metadata_json={
            "warnings": ocr.warnings,
            "ocr_status": ocr.status,
            "classification": classification,
            "extracted_fields": fields,
            "quality": quality_check,
        },
    )
    db.add(doc)
    db.flush()
    db.add(DocumentVersion(document_id=doc.id, version_number=1, original_path=path, content_hash=digest, active=True))
    
    # Process scan results for intelligent actions
    scan_result = await ScanProcessor.process_scan_result(db, user, ocr.text, upload.filename or "", doc, source)
    
    queue_document_sync(db, user, doc)
    db.commit()
    db.refresh(doc)
    
    return {
        "id": doc.id,
        "status": "STORED",
        "hash": digest,
        "ocr_status": ocr.status,
        "ocr_text": ocr.text,
        "document_type": classification["document_type"],
        "extracted_fields": fields,
        "confidence": doc.confidence,
        "storage_mode": doc.storage_mode,
        "sync_status": doc.sync_status,
        "warnings": doc.metadata_json["warnings"],
        "quality": quality_check,
        "scan_result": scan_result,
    }


@router.post("/capture/share")
def share(payload: ShareRequest, user: User = Depends(current_user), db: Session = Depends(get_db)):
    digest = sha256_bytes(payload.text.encode("utf-8"))
    source = Source(owner_id=user.id, source_type=SourceType.SHARE, original_name=payload.source_app, content_hash=digest, metadata_json={"text_length": len(payload.text)})
    db.add(source)
    db.flush()
    result = classify_text(payload.text)
    created = {"source_id": source.id, "intent": result.intent, "warnings": result.warnings, "confidence": result.confidence}
    if result.intent == "TASK":
        task = create_task(db, user, result.title, payload.text, result.due_at, source, result.confidence)
        created["task_id"] = task.id
    elif result.intent == "PURCHASE":
        created.update(process_shared_text(db, user, source, payload.text))
    else:
        db.commit()
    return created


@router.post("/api/capture/text")
def capture_text(payload: TextCaptureRequest, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return share(ShareRequest(text=payload.text, source_app=payload.source_app), user, db)


@router.post("/api/share/analyze")
def share_analyze(payload: TextCaptureRequest, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return action_candidate_response(analyze_to_candidate(db, user, payload.text, SourceType.SHARE))


@router.get("/api/action-candidates/{candidate_id}")
def get_action_candidate(candidate_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    candidate = db.get(ActionCandidate, candidate_id)
    if candidate is None or candidate.owner_id != user.id:
        raise api_error(404, "ACTION_CANDIDATE_NOT_FOUND", "Action candidate was not found.")
    return action_candidate_response(candidate)


@router.post("/api/actions/confirm")
def api_confirm_action(payload: ActionConfirmRequest, user: User = Depends(current_user), db: Session = Depends(get_db)):
    candidate = db.get(ActionCandidate, payload.candidate_id)
    if candidate is None or candidate.owner_id != user.id:
        raise api_error(404, "ACTION_CANDIDATE_NOT_FOUND", "Action candidate was not found.")
    try:
        return confirm_candidate(db, user, candidate, payload.create_reminder)
    except ValueError as exc:
        raise api_error(409, "ACTION_CANDIDATE_INVALID", str(exc)) from exc


@router.post("/api/actions/reject")
def api_reject_action(payload: ActionRejectRequest, user: User = Depends(current_user), db: Session = Depends(get_db)):
    candidate = db.get(ActionCandidate, payload.candidate_id)
    if candidate is None or candidate.owner_id != user.id:
        raise api_error(404, "ACTION_CANDIDATE_NOT_FOUND", "Action candidate was not found.")
    return reject_candidate(db, user, candidate, payload.reason)


@router.post("/capture/voice")
def voice(payload: ShareRequest, user: User = Depends(current_user), db: Session = Depends(get_db)):
    response = share(ShareRequest(text=payload.text, source_app="voice-transcript"), user, db)
    response["warnings"] = response.get("warnings", []) + ["Speech-to-text provider is not configured; accepted supplied transcript only."]
    return response


@router.get("/documents")
def list_documents(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return (
        db.query(Document)
        .filter(Document.owner_id == user.id, Document.lifecycle_status == LifecycleStatus.ACTIVE)
        .order_by(Document.created_at.desc())
        .all()
    )


@router.get("/api/documents")
def api_list_documents(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    document_type: str | None = None,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Document).filter(Document.owner_id == user.id, Document.lifecycle_status == LifecycleStatus.ACTIVE)
    if document_type:
        query = query.filter(Document.type == document_type)
    return query.order_by(Document.created_at.desc()).offset(offset).limit(limit).all()


@router.get("/documents/{document_id}")
def get_document(document_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    doc = db.get(Document, document_id)
    if doc is None or doc.owner_id != user.id or doc.lifecycle_status != LifecycleStatus.ACTIVE:
        raise api_error(404, "DOCUMENT_NOT_FOUND", "Document was not found.")
    return doc


@router.get("/api/documents/{document_id}")
def api_get_document(document_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return get_document(document_id, user, db)


@router.get("/documents/{document_id}/download")
def download_document(document_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    doc = db.get(Document, document_id)
    if doc is None or doc.owner_id != user.id or doc.lifecycle_status != LifecycleStatus.ACTIVE:
        raise api_error(404, "DOCUMENT_NOT_FOUND", "Document was not found.")
    return FileResponse(doc.original_path, media_type=doc.mime_type, filename=doc.title)


@router.post("/api/documents/upload")
async def api_upload_document(upload: UploadFile = File(...), user: User = Depends(current_user), db: Session = Depends(get_db)):
    return await upload_document(upload, user, db)


@router.delete("/documents/{document_id}")
def delete_document(document_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    doc = db.get(Document, document_id)
    if doc is None or doc.owner_id != user.id or doc.lifecycle_status != LifecycleStatus.ACTIVE:
        raise api_error(404, "DOCUMENT_NOT_FOUND", "Document was not found.")
    doc.lifecycle_status = LifecycleStatus.ARCHIVED
    db.commit()
    return {"id": document_id, "status": "ARCHIVED"}


@router.delete("/api/documents/{document_id}")
def api_delete_document(document_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return delete_document(document_id, user, db)


@router.post("/api/documents/{document_id}/reminder")
def api_document_reminder(document_id: str, payload: ReminderCreate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    doc = db.get(Document, document_id)
    if doc is None or doc.owner_id != user.id or doc.lifecycle_status != LifecycleStatus.ACTIVE:
        raise api_error(404, "DOCUMENT_NOT_FOUND", "Document was not found.")
    return post_reminder(payload, user, db)


@router.get("/tasks")
def list_tasks(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return db.query(Task).filter(Task.owner_id == user.id).order_by(Task.created_at.desc()).all()


@router.get("/api/tasks")
def api_list_tasks(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return list_tasks(user, db)


@router.post("/tasks")
def post_task(payload: TaskCreate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return create_task(db, user, payload.title, payload.description, payload.due_at)


@router.post("/api/tasks")
def api_post_task(payload: TaskCreate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return post_task(payload, user, db)


@router.patch("/tasks/{task_id}")
def patch_task(task_id: str, payload: TaskPatch, user: User = Depends(current_user), db: Session = Depends(get_db)):
    task = db.get(Task, task_id)
    if task is None or task.owner_id != user.id:
        raise api_error(404, "TASK_NOT_FOUND", "Task was not found.")
    try:
        return transition_task(db, user, task, TaskStatus(payload.status), payload.reason)
    except ValueError as exc:
        raise api_error(409, "INVALID_TASK_TRANSITION", str(exc)) from exc


@router.patch("/api/tasks/{task_id}")
def api_patch_task(task_id: str, payload: TaskPatch, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return patch_task(task_id, payload, user, db)


@router.get("/api/events")
def api_list_events(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return db.query(Event).filter(Event.owner_id == user.id).order_by(Event.created_at.desc()).all()


@router.post("/api/events")
def api_post_event(payload: EventCreate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    event = Event(owner_id=user.id, title=payload.title, description=payload.description, starts_at=payload.starts_at, ends_at=payload.ends_at, confidence=1.0)
    db.add(event)
    db.flush()
    db.add(AuditLog(owner_id=user.id, action="EVENT_CREATED", object_type="Event", object_id=event.id, new_value_json=payload.model_dump(mode="json")))
    db.commit()
    db.refresh(event)
    return event


@router.get("/api/obligations")
def api_list_obligations(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return db.query(Obligation).filter(Obligation.owner_id == user.id).order_by(Obligation.created_at.desc()).all()


@router.post("/api/obligations")
def api_post_obligation(payload: ObligationCreate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    obligation = Obligation(owner_id=user.id, description=payload.description, deadline=payload.deadline, priority=payload.priority)
    db.add(obligation)
    db.flush()
    db.add(AuditLog(owner_id=user.id, action="OBLIGATION_CREATED", object_type="Obligation", object_id=obligation.id, new_value_json=payload.model_dump(mode="json")))
    db.commit()
    db.refresh(obligation)
    return obligation


@router.get("/reminders")
def list_reminders(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return db.query(Reminder).filter(Reminder.owner_id == user.id).order_by(Reminder.remind_at.asc()).all()


@router.get("/api/reminders")
def api_list_reminders(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return list_reminders(user, db)


@router.get("/expenses")
def list_expenses(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return db.query(Expense).filter(Expense.owner_id == user.id).order_by(Expense.created_at.desc()).all()


@router.get("/api/expenses")
def api_list_expenses(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return list_expenses(user, db)


@router.get("/bills")
def list_bills(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return db.query(Bill).filter(Bill.owner_id == user.id).order_by(Bill.created_at.desc()).all()


@router.get("/api/bills")
def api_list_bills(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return list_bills(user, db)


@router.post("/expenses")
def post_expense(payload: ExpenseCreate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return create_expense(db, user, payload.amount, merchant=payload.merchant, category=payload.category)


@router.get("/expenses/summary")
def get_expense_summary(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return expense_summary(db, user)


@router.get("/assets")
def list_assets(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return db.query(Asset).filter(Asset.owner_id == user.id).order_by(Asset.created_at.desc()).all()


@router.get("/api/assets")
def api_list_assets(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return list_assets(user, db)


@router.post("/assets")
def post_asset(payload: AssetCreate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return create_asset(db, user, payload.name, purchase_price=payload.purchase_price, seller=payload.seller)


@router.get("/assets/{asset_id}")
def get_asset(asset_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    asset = db.get(Asset, asset_id)
    if asset is None or asset.owner_id != user.id:
        raise api_error(404, "ASSET_NOT_FOUND", "Asset was not found.")
    return asset


@router.get("/warranties")
def list_warranties(user: User = Depends(current_user), db: Session = Depends(get_db)):
    assets = db.query(Asset).filter(Asset.owner_id == user.id).all()
    asset_ids = [asset.id for asset in assets]
    if not asset_ids:
        return []
    return db.query(Warranty).filter(Warranty.asset_id.in_(asset_ids)).order_by(Warranty.created_at.desc()).all()


@router.get("/api/warranties")
def api_list_warranties(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return list_warranties(user, db)


@router.post("/warranties")
def post_warranty(payload: WarrantyCreate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    asset = db.get(Asset, payload.asset_id)
    if asset is None or asset.owner_id != user.id:
        raise api_error(404, "ASSET_NOT_FOUND", "Asset was not found.")
    return create_warranty(db, asset, payload.duration_months, provider=payload.provider)


@router.post("/reminders")
def post_reminder(payload: ReminderCreate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    reminder = Reminder(owner_id=user.id, task_id=payload.task_id, remind_at=payload.remind_at, recurrence=payload.recurrence)
    db.add(reminder)
    db.commit()
    db.refresh(reminder)
    return reminder


@router.post("/api/reminders")
def api_post_reminder(payload: ReminderCreate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return post_reminder(payload, user, db)


@router.patch("/api/reminders/{reminder_id}")
def api_patch_reminder(reminder_id: str, status: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    reminder = db.get(Reminder, reminder_id)
    if reminder is None or reminder.owner_id != user.id:
        raise api_error(404, "REMINDER_NOT_FOUND", "Reminder was not found.")
    if status not in {"SCHEDULED", "SENT", "FAILED", "CANCELLED"}:
        raise api_error(400, "INVALID_REMINDER_STATUS", "Reminder status is invalid.")
    old = reminder.status
    reminder.status = status
    db.add(AuditLog(owner_id=user.id, action="REMINDER_STATUS_CHANGED", object_type="Reminder", object_id=reminder.id, old_value_json={"status": old}, new_value_json={"status": status}))
    db.commit()
    db.refresh(reminder)
    return reminder


@router.delete("/api/reminders/{reminder_id}")
def api_delete_reminder(reminder_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    reminder = db.get(Reminder, reminder_id)
    if reminder is None or reminder.owner_id != user.id:
        raise api_error(404, "REMINDER_NOT_FOUND", "Reminder was not found.")
    reminder.status = "CANCELLED"
    db.add(AuditLog(owner_id=user.id, action="REMINDER_CANCELLED", object_type="Reminder", object_id=reminder.id))
    db.commit()
    return {"id": reminder_id, "status": "CANCELLED"}


@router.get("/api/conflicts")
def api_list_conflicts(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return db.query(Conflict).filter(Conflict.owner_id == user.id).order_by(Conflict.created_at.desc()).all()


@router.post("/api/conflicts/{conflict_id}/resolve")
def api_resolve_conflict(conflict_id: str, payload: ConflictResolveRequest, user: User = Depends(current_user), db: Session = Depends(get_db)):
    conflict = db.get(Conflict, conflict_id)
    if conflict is None or conflict.owner_id != user.id:
        raise api_error(404, "CONFLICT_NOT_FOUND", "Conflict was not found.")
    conflict.status = "RESOLVED"
    conflict.resolution = payload.resolution
    db.add(AuditLog(owner_id=user.id, action="CONFLICT_RESOLVED", object_type="Conflict", object_id=conflict.id, source_id=conflict.source_id, new_value_json={"resolution": payload.resolution}))
    db.commit()
    db.refresh(conflict)
    return conflict


@router.get("/evidence")
def list_evidence(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return db.query(Evidence).filter(Evidence.owner_id == user.id).order_by(Evidence.created_at.desc()).all()


@router.get("/api/evidence")
def api_list_evidence(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return list_evidence(user, db)


@router.post("/evidence")
def post_evidence(payload: EvidenceCreate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return add_evidence(db, user, payload.evidence_type, payload.source_object, payload.confidence)


@router.get("/api/evidence/graph")
def api_evidence_graph(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Get the user's evidence graph showing relationships between objects."""
    return EvidenceGraph.build_graph(db, user)


@router.get("/api/evidence/related/{object_id}")
def api_related_objects(object_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Get objects related to a specific object in the evidence graph."""
    return EvidenceGraph.get_related_objects(db, user, object_id, "unknown")


@router.get("/api/evidence/verify/obligation/{obligation_id}")
def api_verify_obligation(obligation_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Verify if an obligation is complete based on evidence."""
    return EvidenceVerifier.verify_obligation_completion(db, user, obligation_id)


@router.get("/api/evidence/verify/payment/{bill_id}")
def api_verify_payment(bill_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Verify if a bill has been paid by matching with expenses."""
    return EvidenceVerifier.verify_payment_completion(db, user, bill_id)


@router.post("/search")
def search(payload: SearchRequest, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return {"results": lexical_search(db, user, payload.query), "method": "lexical-baseline", "warnings": ["Vector search is not configured yet."]}


@router.post("/api/search")
def api_search(payload: SearchRequest, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return search(payload, user, db)


@router.post("/assistant/query")
def assistant_query(payload: SearchRequest, user: User = Depends(current_user), db: Session = Depends(get_db)):
    from app.intelligence.predictive_service import PredictiveObligationService
    from app.intelligence.shared_obligation_service import SharedObligationService
    from app.intelligence.autonomous_action_service import AutonomousActionService
    from app.models import Obligation

    query = payload.query.lower()

    # Handle predictive questions
    if "what do i usually" in query or "predict" in query or "expecting" in query:
        # Find most recent obligation of relevant type
        obligation = db.query(Obligation).filter(
            Obligation.owner_id == user.id,
            Obligation.status == "PENDING"
        ).first()

        if obligation:
            service = PredictiveObligationService(db, user)
            prediction = service.predict_resolution(obligation)
            recommendation = service.get_recommendation(obligation)

            if recommendation:
                return {
                    "answer": recommendation.get("message", "No prediction available."),
                    "sources": [],
                    "method": "predictive",
                    "confidence": prediction.get("confidence", 0),
                }

    # Handle shared obligation questions
    if "shared" in query or "shared with" in query:
        service = SharedObligationService(db, user)
        shared = service.get_user_shared_obligations()
        return {
            "answer": f"You have {len(shared)} shared obligation(s).",
            "sources": shared,
            "method": "shared-obligations",
        }

    # Handle permission questions
    if "permission" in query or "can you" in query or "automatic" in query:
        service = AutonomousActionService(db, user)
        permissions = service.get_all_permissions()
        return {
            "answer": "Here are your current automation permissions.",
            "sources": [permissions],
            "method": "permissions",
        }

    # Default to search
    results = lexical_search(db, user, payload.query)
    if not results:
        return {"answer": "I couldn't find a matching record.", "sources": [], "method": "retrieval-only"}
    return {"answer": "I found matching personal records. LLM reasoning is not configured, so I am returning grounded sources only.", "sources": results[:5], "method": "retrieval-only"}


@router.post("/api/assistant/query")
def api_assistant_query(payload: SearchRequest, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return assistant_query(payload, user, db)


@router.get("/dashboard")
def dashboard(user: User = Depends(current_user), db: Session = Depends(get_db)):
    active_docs = db.query(Document).filter(Document.owner_id == user.id, Document.lifecycle_status == LifecycleStatus.ACTIVE)
    pending_tasks = db.query(Task).filter(Task.owner_id == user.id, Task.status != TaskStatus.COMPLETED)
    assets = db.query(Asset).filter(Asset.owner_id == user.id)
    return {
        "documents": active_docs.count(),
        "tasks_pending": pending_tasks.count(),
        "reminders": db.query(Reminder).filter(Reminder.owner_id == user.id).count(),
        "assets": assets.count(),
        "active_warranties": len(list_warranties(user, db)),
        "recent": timeline(user, db)[:5],
    }


@router.get("/api/dashboard")
def api_dashboard(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return dashboard(user, db)


@router.get("/timeline")
def timeline(user: User = Depends(current_user), db: Session = Depends(get_db)):
    tasks = db.query(Task).filter(Task.owner_id == user.id).all()
    docs = db.query(Document).filter(Document.owner_id == user.id).all()
    return sorted(
        [{"type": "task", "id": item.id, "title": item.title, "created_at": item.created_at} for item in tasks]
        + [{"type": "document", "id": item.id, "title": item.title, "created_at": item.created_at} for item in docs],
        key=lambda item: item["created_at"],
        reverse=True,
    )


@router.get("/api/timeline")
def api_timeline(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return timeline(user, db)


@router.get("/api/storage/providers")
def api_storage_providers():
    return {
        "providers": [
            {"id": "local", "name": "Local Vault", "available": True, "modes": ["LOCAL_ONLY"]},
            {"id": "google_drive", "name": "Google Drive", "available": True, "optional": True, "scope": settings.google_drive_scope},
        ]
    }


@router.get("/api/storage/google/status")
def api_google_status(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return google_status(db, user)


@router.post("/api/storage/google/connect")
def api_google_connect(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return start_google_connect(db, user)


@router.get("/api/storage/google/callback")
def api_google_callback(state: str, code: str | None = None, error: str | None = None, db: Session = Depends(get_db)):
    try:
        result = complete_google_callback(db, state, code, error)
    except ValueError as exc:
        raise api_error(400, "GOOGLE_OAUTH_INVALID", str(exc)) from exc
    return result


@router.post("/api/storage/google/disconnect")
def api_google_disconnect(payload: GoogleDisconnectRequest, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return disconnect_google(db, user, payload.delete_cloud_copies)


@router.get("/api/storage/settings")
def api_storage_settings(user: User = Depends(current_user), db: Session = Depends(get_db)):
    policy = get_or_create_policy(db, user)
    return {
        "storage_mode": policy.storage_mode,
        "selective_sync": policy.selective_sync_json,
        "folder_mapping": policy.folder_mapping_json,
        "encrypt_cloud_backups": policy.encrypt_cloud_backups,
    }


@router.patch("/api/storage/settings")
def api_patch_storage_settings(payload: StorageSettingsPatch, user: User = Depends(current_user), db: Session = Depends(get_db)):
    policy = get_or_create_policy(db, user)
    if payload.storage_mode is not None:
        if payload.storage_mode not in {"LOCAL_ONLY", "GOOGLE_DRIVE_BACKUP", "GOOGLE_DRIVE_STORAGE"}:
            raise api_error(400, "INVALID_STORAGE_MODE", "Storage mode is invalid.")
        policy.storage_mode = payload.storage_mode
    if payload.selective_sync is not None:
        policy.selective_sync_json = payload.selective_sync
    if payload.folder_mapping is not None:
        policy.folder_mapping_json = payload.folder_mapping
    if payload.encrypt_cloud_backups is not None:
        policy.encrypt_cloud_backups = payload.encrypt_cloud_backups
    db.commit()
    return api_storage_settings(user, db)


@router.post("/api/storage/sync")
def api_storage_sync(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return {"results": process_sync_jobs(db, user)}


@router.get("/api/storage/sync/status")
def api_storage_sync_status(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return sync_status(db, user)


@router.get("/api/storage/shares")
def api_storage_shares(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return db.query(ShareLink).filter(ShareLink.owner_id == user.id).order_by(ShareLink.created_at.desc()).all()


@router.post("/api/storage/shares")
def api_create_storage_share(payload: ShareLinkCreate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    doc = db.get(Document, payload.document_id)
    if doc is None or doc.owner_id != user.id or doc.lifecycle_status != LifecycleStatus.ACTIVE:
        raise api_error(404, "DOCUMENT_NOT_FOUND", "Document was not found.")
    return create_share_link(db, user, doc, payload.expires_hours, payload.download_allowed)


@router.delete("/api/storage/shares/{share_id}")
def api_revoke_storage_share(share_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    share = db.get(ShareLink, share_id)
    if share is None or share.owner_id != user.id:
        raise api_error(404, "SHARE_NOT_FOUND", "Share link was not found.")
    from datetime import datetime

    share.revoked_at = datetime.utcnow()
    db.commit()
    return {"id": share_id, "status": "REVOKED"}


@router.get("/share/{token}")
def public_share_download(token: str, db: Session = Depends(get_db)):
    try:
        share = validate_share_token(db, token)
    except TimeoutError as exc:
        raise api_error(410, "SHARE_EXPIRED", str(exc)) from exc
    except PermissionError as exc:
        raise api_error(403, "SHARE_REVOKED", str(exc)) from exc
    except ValueError as exc:
        raise api_error(404, "SHARE_NOT_FOUND", str(exc)) from exc
    if not share.download_allowed:
        raise api_error(403, "DOWNLOAD_DISABLED", "Download is disabled for this share link.")
    doc = db.get(Document, share.document_id)
    if doc is None or doc.lifecycle_status != LifecycleStatus.ACTIVE:
        raise api_error(404, "DOCUMENT_NOT_FOUND", "Document was not found.")
    share.download_count += 1
    db.commit()
    return FileResponse(doc.original_path, media_type=doc.mime_type, filename=doc.title)


@router.post("/api/storage/export")
def api_storage_export(user: User = Depends(current_user), db: Session = Depends(get_db)):
    path = export_user_data(db, user)
    return {"status": "READY", "path": str(path), "filename": path.name}


@router.post("/api/storage/delete-account")
def api_delete_account_preview(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return delete_account_data(db, user)


# V1.4 Finance & Asset Intelligence Routes

@router.post("/api/finance/receipts/extract")
def api_extract_receipt(text: str, filename: str = "", user: User = Depends(current_user)):
    """Extract structured information from receipt text."""
    receipt = extract_receipt(text, filename)
    return {
        "merchant": receipt.merchant,
        "purchase_date": receipt.purchase_date.isoformat() if receipt.purchase_date else None,
        "invoice_number": receipt.invoice_number,
        "items": receipt.items,
        "subtotal": receipt.subtotal,
        "tax": receipt.tax,
        "discount": receipt.discount,
        "total": receipt.total,
        "currency": receipt.currency,
        "payment_method": receipt.payment_method,
        "payment_reference": receipt.payment_reference,
        "confidence": receipt.confidence,
        "warnings": receipt.warnings,
        "method": receipt.method,
    }


@router.post("/api/finance/expenses/from-receipt")
def api_create_expense_from_receipt(
    text: str,
    filename: str = "",
    document_id: str = None,
    user: User = Depends(current_user),
    db: Session = Depends(get_db)
):
    """Create expense from receipt text with duplicate detection."""
    from app.models import Source
    
    receipt = extract_receipt(text, filename)
    
    # Create source
    source = Source(
        owner_id=user.id,
        source_type=SourceType.MANUAL,
        original_name=filename or "receipt-text",
        content_hash=sha256_bytes(text.encode("utf-8")),
        metadata_json={"method": "receipt-extraction", "confidence": receipt.confidence}
    )
    db.add(source)
    db.flush()
    
    expense, duplicate_info = create_expense_from_receipt(db, user, receipt, source, document_id)
    
    if duplicate_info:
        return {
            "status": "duplicate_detected",
            "duplicate_info": duplicate_info,
            "expense": None
        }
    
    return {
        "status": "created",
        "expense": {
            "id": expense.id,
            "amount": expense.amount,
            "merchant": expense.merchant,
            "category": expense.category,
            "date": expense.transaction_date.isoformat() if expense.transaction_date else None,
            "confidence": expense.confidence,
        }
    }


@router.post("/api/finance/assets/from-receipt")
def api_create_asset_from_receipt(
    text: str,
    filename: str = "",
    document_id: str = None,
    user: User = Depends(current_user),
    db: Session = Depends(get_db)
):
    """Create asset from receipt text."""
    from app.models import Source
    
    receipt = extract_receipt(text, filename)
    
    # Extract product from first item
    product = None
    if receipt.items:
        product = extract_product_from_item(receipt.items[0], text)
    
    if not product or not product.product_name:
        raise api_error(400, "NO_PRODUCT_FOUND", "No product could be extracted from receipt")
    
    # Create source
    source = Source(
        owner_id=user.id,
        source_type=SourceType.MANUAL,
        original_name=filename or "receipt-text",
        content_hash=sha256_bytes(text.encode("utf-8")),
        metadata_json={"method": "asset-extraction", "confidence": product.confidence}
    )
    db.add(source)
    db.flush()
    
    asset = create_asset_from_receipt(db, user, receipt, product, source, document_id)
    
    return {
        "status": "created",
        "asset": {
            "id": asset.id,
            "name": asset.name,
            "brand": asset.brand,
            "model": asset.model,
            "category": asset.category,
            "purchase_price": asset.purchase_price,
            "purchase_date": asset.purchase_date.isoformat() if asset.purchase_date else None,
            "confidence": asset.confidence,
        }
    }


@router.get("/api/finance/assets/{asset_id}/ownership-cost")
def api_get_ownership_cost(asset_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Calculate total ownership cost for an asset."""
    asset = db.get(Asset, asset_id)
    if asset is None or asset.owner_id != user.id:
        raise api_error(404, "ASSET_NOT_FOUND", "Asset was not found.")
    
    cost_breakdown = calculate_ownership_cost(db, user, asset)
    return cost_breakdown


@router.get("/api/finance/assets/{asset_id}/protection")
def api_get_asset_protection(asset_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Get protection status for an asset."""
    asset = db.get(Asset, asset_id)
    if asset is None or asset.owner_id != user.id:
        raise api_error(404, "ASSET_NOT_FOUND", "Asset was not found.")
    
    protection = get_asset_protection_status(db, asset)
    return protection


@router.post("/api/finance/warranties/{warranty_id}/transition")
def api_transition_warranty(
    warranty_id: str,
    new_status: str,
    reason: str = "",
    user: User = Depends(current_user),
    db: Session = Depends(get_db)
):
    """Transition warranty status."""
    from app.common.enums import WarrantyStatus
    
    warranty = db.get(Warranty, warranty_id)
    if warranty is None:
        raise api_error(404, "WARRANTY_NOT_FOUND", "Warranty was not found.")
    
    # Verify ownership through asset
    asset = db.get(Asset, warranty.asset_id)
    if asset is None or asset.owner_id != user.id:
        raise api_error(403, "FORBIDDEN", "You don't own this warranty.")
    
    try:
        new_status_enum = WarrantyStatus(new_status)
    except ValueError:
        raise api_error(400, "INVALID_STATUS", f"Invalid warranty status: {new_status}")
    
    updated_warranty = transition_warranty(db, warranty, new_status_enum, reason)
    return {
        "id": updated_warranty.id,
        "status": updated_warranty.status,
        "claim_history": updated_warranty.claim_history_json,
    }


@router.post("/api/finance/repairs")
def api_create_repair(
    asset_id: str,
    service_provider: str = None,
    description: str = "",
    cost: float = None,
    service_type: str = "REPAIR",
    user: User = Depends(current_user),
    db: Session = Depends(get_db)
):
    """Create a repair/service record."""
    asset = db.get(Asset, asset_id)
    if asset is None or asset.owner_id != user.id:
        raise api_error(404, "ASSET_NOT_FOUND", "Asset was not found.")
    
    repair = create_repair(db, user, asset, service_provider, description, cost, service_type)
    return {
        "id": repair.id,
        "asset_id": repair.asset_id,
        "service_provider": repair.service_provider,
        "description": repair.description,
        "cost": repair.cost,
        "service_type": repair.service_type,
        "status": repair.status,
    }


@router.post("/api/finance/bills")
def api_create_bill(
    provider: str,
    amount: float,
    bill_number: str = None,
    due_date: str = None,
    billing_period_start: str = None,
    billing_period_end: str = None,
    category: str = None,
    user: User = Depends(current_user),
    db: Session = Depends(get_db)
):
    """Create a bill from extracted information."""
    from datetime import datetime
    
    bill = create_bill_from_extraction(
        db, user, provider, amount, bill_number,
        datetime.fromisoformat(due_date) if due_date else None,
        datetime.fromisoformat(billing_period_start) if billing_period_start else None,
        datetime.fromisoformat(billing_period_end) if billing_period_end else None,
        category=category
    )
    
    return {
        "id": bill.id,
        "provider": bill.provider,
        "amount": bill.amount,
        "due_date": bill.due_date.isoformat() if bill.due_date else None,
        "status": bill.status,
    }


@router.post("/api/finance/bills/{bill_id}/match-payment")
def api_match_payment(bill_id: str, expense_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Manually match a payment (expense) to a bill."""
    bill = db.get(Bill, bill_id)
    expense = db.get(Expense, expense_id)
    
    if bill is None or bill.owner_id != user.id:
        raise api_error(404, "BILL_NOT_FOUND", "Bill was not found.")
    if expense is None or expense.owner_id != user.id:
        raise api_error(404, "EXPENSE_NOT_FOUND", "Expense was not found.")
    
    bill.linked_expense_id = expense.id
    bill.payment_match_confidence = 1.0  # Manual match
    bill.status = "PAID"
    expense.linked_bill_id = bill.id
    
    db.commit()
    
    return {
        "bill_id": bill.id,
        "expense_id": expense.id,
        "match_confidence": 1.0,
        "status": "PAID"
    }


@router.get("/api/finance/subscriptions")
def api_list_subscriptions(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """List all subscriptions."""
    from app.models import Subscription
    return db.query(Subscription).filter(Subscription.owner_id == user.id).all()


@router.post("/api/finance/expenses/{expense_id}/detect-subscription")
def api_detect_subscription(expense_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Detect if expense is part of a subscription."""
    expense = db.get(Expense, expense_id)
    if expense is None or expense.owner_id != user.id:
        raise api_error(404, "EXPENSE_NOT_FOUND", "Expense was not found.")
    
    subscription = detect_subscription(db, user, expense)
    
    if subscription:
        return {
            "detected": True,
            "subscription": {
                "id": subscription.id,
                "provider": subscription.provider,
                "amount": subscription.amount,
                "frequency": subscription.frequency,
                "annualized_cost": subscription.annualized_cost,
            }
        }
    
    return {"detected": False, "subscription": None}


@router.post("/api/finance/return-windows")
def api_create_return_window(
    asset_id: str,
    return_start: str,
    return_end: str,
    policy_reference: str = None,
    expense_id: str = None,
    user: User = Depends(current_user),
    db: Session = Depends(get_db)
):
    """Create a return window."""
    from datetime import datetime
    
    asset = db.get(Asset, asset_id)
    if asset is None or asset.owner_id != user.id:
        raise api_error(404, "ASSET_NOT_FOUND", "Asset was not found.")
    
    return_window = create_return_window(
        db, user, asset,
        datetime.fromisoformat(return_start),
        datetime.fromisoformat(return_end),
        policy_reference,
        expense_id=expense_id
    )
    
    return {
        "id": return_window.id,
        "asset_id": return_window.asset_id,
        "return_start": return_window.return_start.isoformat() if return_window.return_start else None,
        "return_end": return_window.return_end.isoformat() if return_window.return_end else None,
        "status": return_window.status,
    }


@router.post("/api/finance/return-windows/update-status")
def api_update_return_window_status(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Update return window statuses (should be called periodically)."""
    update_return_window_status(db)
    return {"status": "updated"}


@router.post("/api/finance/warranties/{warranty_id}/reminder")
def api_create_warranty_reminder(
    warranty_id: str,
    days_before: int = 30,
    user: User = Depends(current_user),
    db: Session = Depends(get_db)
):
    """Create a reminder for warranty expiry."""
    warranty = db.get(Warranty, warranty_id)
    if warranty is None:
        raise api_error(404, "WARRANTY_NOT_FOUND", "Warranty was not found.")
    
    # Verify ownership through asset
    asset = db.get(Asset, warranty.asset_id)
    if asset is None or asset.owner_id != user.id:
        raise api_error(403, "FORBIDDEN", "You don't own this warranty.")
    
    reminder = create_warranty_reminder(db, user, warranty, days_before)
    
    if reminder:
        return {
            "id": reminder.id,
            "remind_at": reminder.remind_at.isoformat() if reminder.remind_at else None,
            "status": reminder.status,
        }
    
    return {"status": "no_reminder_created"}


@router.post("/api/finance/bills/{bill_id}/reminder")
def api_create_bill_reminder(
    bill_id: str,
    days_before: int = 3,
    user: User = Depends(current_user),
    db: Session = Depends(get_db)
):
    """Create a reminder for bill due date."""
    bill = db.get(Bill, bill_id)
    if bill is None or bill.owner_id != user.id:
        raise api_error(404, "BILL_NOT_FOUND", "Bill was not found.")
    
    if not bill.due_date:
        raise api_error(400, "NO_DUE_DATE", "Bill has no due date.")
    
    reminder = create_bill_reminder(db, user, bill_id, bill.due_date, days_before)
    
    return {
        "id": reminder.id,
        "remind_at": reminder.remind_at.isoformat() if reminder.remind_at else None,
        "status": reminder.status,
    }


@router.post("/api/finance/return-windows/{return_window_id}/reminder")
def api_create_return_window_reminder(
    return_window_id: str,
    days_before: int = 1,
    user: User = Depends(current_user),
    db: Session = Depends(get_db)
):
    """Create a reminder for return window closing."""
    return_window = db.get(ReturnWindow, return_window_id)
    if return_window is None or return_window.owner_id != user.id:
        raise api_error(404, "RETURN_WINDOW_NOT_FOUND", "Return window was not found.")
    
    if not return_window.return_end:
        raise api_error(400, "NO_END_DATE", "Return window has no end date.")
    
    reminder = create_return_window_reminder(db, user, return_window_id, return_window.return_end, days_before)
    
    return {
        "id": reminder.id,
        "remind_at": reminder.remind_at.isoformat() if reminder.remind_at else None,
        "status": reminder.status,
    }


@router.post("/api/finance/warranties/update-status")
def api_update_warranty_status(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Update warranty statuses based on current date (should be called periodically)."""
    update_warranty_status_based_on_date(db)
    return {"status": "updated"}


@router.get("/api/finance/assets/{asset_id}/claim-assistance")
def api_warranty_claim_assistance(
    asset_id: str,
    issue_description: str = "",
    user: User = Depends(current_user),
    db: Session = Depends(get_db)
):
    """Get warranty claim assistance for an asset."""
    assistance = get_warranty_claim_assistance(db, user, asset_id, issue_description)
    return assistance


@router.post("/api/finance/assets/{asset_id}/claim-package")
def api_generate_claim_package(
    asset_id: str,
    issue_description: str = "",
    user: User = Depends(current_user),
    db: Session = Depends(get_db)
):
    """Generate a warranty claim package (ZIP file)."""
    from fastapi.responses import FileResponse
    
    try:
        zip_path = generate_proof_package(db, user, asset_id, issue_description)
        return FileResponse(
            zip_path,
            media_type="application/zip",
            filename=Path(zip_path).name
        )
    except ValueError as e:
        raise api_error(400, "GENERATION_FAILED", str(e))


@router.post("/api/finance/expenses/{expense_id}/proof")
def api_generate_expense_proof(
    expense_id: str,
    user: User = Depends(current_user),
    db: Session = Depends(get_db)
):
    """Generate a proof package for an expense."""
    from fastapi.responses import FileResponse
    
    try:
        zip_path = generate_expense_proof(db, user, expense_id)
        return FileResponse(
            zip_path,
            media_type="application/zip",
            filename=Path(zip_path).name
        )
    except ValueError as e:
        raise api_error(400, "GENERATION_FAILED", str(e))


@router.get("/api/finance/dashboard")
def api_finance_dashboard(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Get finance dashboard summary."""
    from datetime import datetime, timedelta
    from app.models import Bill, Subscription, Warranty
    
    # This month's expenses
    now = datetime.utcnow()
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    
    this_month_expenses = db.query(Expense).filter(
        Expense.owner_id == user.id,
        Expense.transaction_date >= month_start
    ).all()
    
    total_spending = sum(e.amount for e in this_month_expenses)
    
    # Category breakdown
    by_category = {}
    for expense in this_month_expenses:
        cat = expense.category or "Other"
        by_category[cat] = by_category.get(cat, 0) + expense.amount
    
    # Asset count
    asset_count = db.query(Asset).filter(Asset.owner_id == user.id).count()
    
    # Warranty status
    assets = db.query(Asset).filter(Asset.owner_id == user.id).all()
    asset_ids = [a.id for a in assets]
    
    warranties = db.query(Warranty).filter(
        Warranty.asset_id.in_(asset_ids),
        Warranty.status == "ACTIVE"
    ).all()
    
    expiring_soon = db.query(Warranty).filter(
        Warranty.asset_id.in_(asset_ids),
        Warranty.status == "ACTIVE",
        Warranty.end_date <= now + timedelta(days=30)
    ).count()
    
    # Bills
    pending_bills = db.query(Bill).filter(
        Bill.owner_id == user.id,
        Bill.status == "PENDING"
    ).count()
    
    # Subscriptions
    subscriptions = db.query(Subscription).filter(
        Subscription.owner_id == user.id,
        Subscription.status == "ACTIVE"
    ).all()
    
    monthly_subscription_cost = sum(s.amount for s in subscriptions if s.frequency == "MONTHLY")
    
    return {
        "this_month": {
            "total_spending": total_spending,
            "transaction_count": len(this_month_expenses),
            "by_category": by_category,
        },
        "assets": {
            "total": asset_count,
        },
        "warranties": {
            "active": len(warranties),
            "expiring_soon": expiring_soon,
        },
        "bills": {
            "pending": pending_bills,
        },
        "subscriptions": {
            "active": len(subscriptions),
            "monthly_cost": monthly_subscription_cost,
        }
    }


@router.get("/health")
def health():
    return {"status": "ok", "app": settings.app_name}


@router.get("/ready")
def ready():
    settings.storage_root.mkdir(parents=True, exist_ok=True)
    return {"status": "ready", "storage": str(settings.storage_root), "ai": {"ocr": "not_configured", "llm": "not_configured", "speech": "not_configured"}}


@router.post("/api/test/reminder")
def test_reminder(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Test endpoint to create a 10-second reminder."""
    from app.temporal.service import understand_time
    
    # Parse "in 10 seconds"
    temporal_result = understand_time("in 10 seconds")
    due_at = temporal_result.due_at
    
    if due_at:
        task = create_task(db, user, "Test 10-second reminder", "This is a test reminder that should trigger in 10 seconds", due_at)
        return {
            "status": "created",
            "task_id": task.id,
            "due_at": due_at.isoformat(),
            "current_time": datetime.utcnow().isoformat(),
            "seconds_until_due": (due_at - datetime.utcnow()).total_seconds()
        }
    else:
        raise api_error(400, "INVALID_TIME", "Failed to parse time for test reminder")


# Document Studio Routes

@router.get("/api/studio/support")
def api_studio_support():
    """Check which document studio operations are supported."""
    return DocumentStudio.check_support()


@router.post("/api/studio/merge-pdf")
def api_merge_pdf(file_ids: list[str], user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Merge multiple PDFs into one."""
    # Get document paths from IDs
    pdf_paths = []
    for doc_id in file_ids:
        doc = db.get(Document, doc_id)
        if doc and doc.owner_id == user.id and doc.lifecycle_status == LifecycleStatus.ACTIVE:
            pdf_paths.append(doc.original_path)
    
    if not pdf_paths:
        raise api_error(400, "NO_VALID_DOCUMENTS", "No valid documents found")
    
    # Create output path
    output_dir = str(settings.storage_root / "exports")
    os.makedirs(output_dir, exist_ok=True)
    output_path = os.path.join(output_dir, f"merged_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.pdf")
    
    result = DocumentStudio.merge_pdfs(pdf_paths, output_path)
    return result


@router.post("/api/studio/compress-image")
def api_compress_image(document_id: str, quality: int = 85, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Compress an image document."""
    doc = db.get(Document, document_id)
    if not doc or doc.owner_id != user.id or doc.lifecycle_status != LifecycleStatus.ACTIVE:
        raise api_error(404, "DOCUMENT_NOT_FOUND", "Document not found")
    
    # Create output path
    output_dir = str(settings.storage_root / "exports")
    os.makedirs(output_dir, exist_ok=True)
    output_path = os.path.join(output_dir, f"compressed_{doc.id}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}{os.path.splitext(doc.original_path)[1]}")
    
    result = DocumentStudio.compress_image(doc.original_path, output_path, quality)
    return result


@router.post("/api/studio/create-zip")
def api_create_zip(file_ids: list[str], folder_name: str = "documents", user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Create a ZIP file from multiple documents."""
    # Get document paths from IDs
    file_paths = []
    for doc_id in file_ids:
        doc = db.get(Document, doc_id)
        if doc and doc.owner_id == user.id and doc.lifecycle_status == LifecycleStatus.ACTIVE:
            file_paths.append(doc.original_path)
    
    if not file_paths:
        raise api_error(400, "NO_VALID_DOCUMENTS", "No valid documents found")
    
    # Create output path
    output_dir = str(settings.storage_root / "exports")
    os.makedirs(output_dir, exist_ok=True)
    output_path = os.path.join(output_dir, f"{folder_name}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.zip")
    
    result = DocumentStudio.create_zip(file_paths, output_path, folder_name)
    return result


@router.post("/api/studio/parse-requirements")
def api_parse_requirements(requirements_text: str):
    """Parse document requirements from text."""
    requirements = RequirementProcessor.parse_requirements(requirements_text)
    return {"requirements": requirements}


@router.post("/api/studio/validate-document")
def api_validate_document(document_id: str, requirement: dict, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Validate a document against requirements."""
    doc = db.get(Document, document_id)
    if not doc or doc.owner_id != user.id or doc.lifecycle_status != LifecycleStatus.ACTIVE:
        raise api_error(404, "DOCUMENT_NOT_FOUND", "Document not found")
    
    validation = RequirementProcessor.validate_document(doc.original_path, requirement)
    return validation


@router.post("/api/studio/generate-package")
def api_generate_package(requirements_text: str, document_mappings: dict, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Generate a document package based on requirements."""
    requirements = RequirementProcessor.parse_requirements(requirements_text)
    
    # Map document IDs to paths
    mapped_paths = {}
    for doc_type, doc_id in document_mappings.items():
        doc = db.get(Document, doc_id)
        if doc and doc.owner_id == user.id and doc.lifecycle_status == LifecycleStatus.ACTIVE:
            mapped_paths[doc_type] = doc.original_path
    
    # Create output directory
    output_dir = str(settings.storage_root / "exports")
    package_name = f"package_{user.id}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"
    
    result = RequirementProcessor.generate_package(requirements, mapped_paths, output_dir, package_name)
    return result


# Email Intelligence Routes

@router.get("/api/email/support")
def api_email_support():
    """Check if email intelligence is supported."""
    return EmailIntelligence.check_support()


@router.post("/api/email/auth-url")
def api_email_auth_url(client_config: dict):
    """Get OAuth authorization URL for Gmail."""
    try:
        auth_url = EmailIntelligence.get_auth_url("user", client_config)
        return {"auth_url": auth_url}
    except Exception as e:
        raise api_error(500, "AUTH_ERROR", str(e))


@router.post("/api/email/exchange-code")
def api_exchange_code(code: str, client_config: dict):
    """Exchange OAuth code for credentials."""
    try:
        credentials = EmailIntelligence.exchange_code_for_credentials(code, client_config)
        return {"credentials": credentials}
    except Exception as e:
        raise api_error(500, "AUTH_ERROR", str(e))


@router.post("/api/email/classify")
def api_classify_email(email_data: dict):
    """Classify an email without Gmail API (for testing)."""
    classification = EmailIntelligence.classify_email(email_data)
    return {
        "category": classification.category,
        "priority": classification.priority,
        "deadline": classification.deadline.isoformat() if classification.deadline else None,
        "amount": classification.amount,
        "action_required": classification.action_required,
        "confidence": classification.confidence,
        "extracted_data": classification.extracted_data
    }


@router.post("/api/email/scan")
def api_scan_emails(credentials_dict: dict, days: int = 7, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Scan recent emails and process them intelligently."""
    result = EmailIntelligence.scan_recent_emails(db, user, credentials_dict, days)
    return result
