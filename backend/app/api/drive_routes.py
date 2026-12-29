from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.integrations_routes import get_connection, get_token_store, resolve_token_path
from app.database.session import get_db
from app.dependencies import current_user
from app.models import AuditLog, Document, User
from app.services.document_memory import search_memory, upsert_drive_document_memory
from app.services.drive_content import DriveContentError, DriveContentService


router = APIRouter(prefix="/api/drive", tags=["drive"])


class CreateFolderRequest(BaseModel):
    name: str
    parent_id: str | None = None


class CreateTextFileRequest(BaseModel):
    name: str
    text: str
    parent_id: str | None = None


class RenameRequest(BaseModel):
    name: str


class MoveRequest(BaseModel):
    parent_id: str


class DeleteRequest(BaseModel):
    confirmation: str


class ScanRequest(BaseModel):
    query: str = "trashed = false"
    limit: int = 25


class AgentRequest(BaseModel):
    query: str
    confirmed: bool = False
    target_folder_id: str | None = None


def drive_service_for_user(db: Session, user: User) -> DriveContentService:
    conn = get_connection(db, user, "google_drive")
    if not conn or conn.status != "CONNECTED" or not conn.token_reference:
        raise HTTPException(status_code=400, detail={"code": "DRIVE_NOT_CONNECTED", "message": "Google Drive is not connected."})
    token_store = get_token_store()
    token_path = resolve_token_path(conn.token_reference)
    token_data = token_store.load_token(token_path)
    if not token_data:
        raise HTTPException(status_code=400, detail={"code": "TOKEN_UNAVAILABLE", "message": "Stored Google token was not found."})

    def save_refreshed(next_token_data):
        token_store.store_token(token_path, next_token_data)

    return DriveContentService(token_data, on_token_refresh=save_refreshed)


def audit(db: Session, user: User, action: str, object_id: str | None, payload: dict):
    db.add(AuditLog(owner_id=user.id, action=action, object_type="GoogleDriveFile", object_id=object_id, new_value_json=payload))
    db.commit()


def handle_drive_error(exc: DriveContentError):
    raise HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": str(exc)}) from exc


@router.get("/files")
async def list_drive_files(
    q: str = Query("trashed = false"),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    service = drive_service_for_user(db, user)
    try:
        return {"files": await service.list_files(q)}
    except DriveContentError as exc:
        handle_drive_error(exc)


@router.get("/files/{file_id}")
async def get_drive_metadata(file_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    service = drive_service_for_user(db, user)
    try:
        return await service.get_file_metadata(file_id)
    except DriveContentError as exc:
        handle_drive_error(exc)


@router.get("/files/{file_id}/read")
async def read_drive_file(file_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    service = drive_service_for_user(db, user)
    try:
        result = await service.read_text_content(file_id)
        audit(db, user, "DRIVE_FILE_READ", file_id, {"mime_type": result.mime_type, "source": result.source})
        return {
            "id": result.file_id,
            "name": result.name,
            "mime_type": result.mime_type,
            "text": result.text,
            "text_length": len(result.text),
            "source": result.source,
            "metadata": result.metadata,
        }
    except DriveContentError as exc:
        handle_drive_error(exc)


@router.post("/scan")
async def scan_drive_documents(payload: ScanRequest, user: User = Depends(current_user), db: Session = Depends(get_db)):
    service = drive_service_for_user(db, user)
    try:
        files = await service.list_files(payload.query, page_size=min(max(payload.limit, 1), 100))
        indexed = []
        errors = []
        for item in files[: payload.limit]:
            if item.get("mimeType") == "application/vnd.google-apps.folder":
                continue
            try:
                content = await service.read_text_content(item["id"])
                doc = upsert_drive_document_memory(db, user, content)
                indexed.append({
                    "document_id": doc.id,
                    "drive_file_id": doc.cloud_file_id,
                    "name": doc.title,
                    "document_type": doc.type,
                    "text_length": len(doc.ocr_text),
                    "confidence": doc.confidence,
                })
            except DriveContentError as exc:
                errors.append({"drive_file_id": item.get("id"), "name": item.get("name"), "code": exc.code, "message": str(exc)})
        db.commit()
        audit(db, user, "DRIVE_SCAN_COMPLETED", None, {"query": payload.query, "indexed": len(indexed), "errors": errors})
        return {"indexed": indexed, "errors": errors, "total_seen": len(files)}
    except DriveContentError as exc:
        db.rollback()
        handle_drive_error(exc)


@router.post("/files/{file_id}/index")
async def index_drive_file(file_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    service = drive_service_for_user(db, user)
    try:
        content = await service.read_text_content(file_id)
        doc = upsert_drive_document_memory(db, user, content)
        db.commit()
        db.refresh(doc)
        return {"document_id": doc.id, "drive_file_id": doc.cloud_file_id, "name": doc.title, "document_type": doc.type, "text_length": len(doc.ocr_text), "confidence": doc.confidence}
    except DriveContentError as exc:
        db.rollback()
        handle_drive_error(exc)


@router.get("/memory/search")
def search_drive_memory(q: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return {"results": search_memory(db, user, q), "method": "drive-memory-keyword", "warnings": ["Embeddings are deterministic keyword vectors until an embedding provider is configured."]}


@router.get("/documents/{document_id}/retrieve")
async def retrieve_indexed_document(document_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    doc = db.get(Document, document_id)
    if doc is None or doc.owner_id != user.id:
        raise HTTPException(status_code=404, detail={"code": "DOCUMENT_NOT_FOUND", "message": "Document was not found."})
    if not doc.cloud_file_id:
        return {"document": doc, "verified_drive": False, "content": doc.ocr_text}
    service = drive_service_for_user(db, user)
    try:
        content = await service.read_text_content(doc.cloud_file_id)
        return {
            "document": {
                "id": doc.id,
                "title": doc.title,
                "document_type": doc.type,
                "drive_file_id": doc.cloud_file_id,
                "mime_type": doc.mime_type,
                "metadata": doc.metadata_json,
            },
            "verified_drive": True,
            "content": content.text,
            "source_metadata": content.metadata,
        }
    except DriveContentError as exc:
        handle_drive_error(exc)


@router.post("/agent")
async def drive_agent(payload: AgentRequest, user: User = Depends(current_user), db: Session = Depends(get_db)):
    query = payload.query.strip()
    lowered = query.lower()
    service = drive_service_for_user(db, user)
    try:
        if "create" in lowered and "folder" in lowered:
            name = query.split("called", 1)[-1].strip(" .'\"") if "called" in lowered else query.replace("create", "").replace("folder", "").strip(" .'\"")
            if not name:
                raise HTTPException(status_code=400, detail={"code": "FOLDER_NAME_REQUIRED", "message": "Folder name is required."})
            folder = await service.create_folder(name)
            audit(db, user, "AGENT_DRIVE_FOLDER_CREATED", folder["id"], {"query": query, "name": name})
            return {"answer": f"Created Drive folder: {folder['name']}", "tool": "drive.create_folder", "result": folder, "verified": True}

        results = search_memory(db, user, query, limit=5)
        if not results:
            return {"answer": "I could not find a matching indexed Drive document. Run a Drive scan first.", "sources": [], "method": "drive-agent-retrieval"}

        top = next((item for item in results if item["type"] == "document" and item.get("drive_file_id")), results[0])
        doc = db.get(Document, top["id"]) if top["type"] == "document" else None
        if doc is None or doc.owner_id != user.id:
            raise HTTPException(status_code=404, detail={"code": "DOCUMENT_NOT_FOUND", "message": "The selected source was not found."})

        if "move" in lowered:
            if not payload.confirmed:
                return {"requires_confirmation": True, "risk": "MOVE_DRIVE_FILE", "message": "Confirm before moving this Drive file.", "source": top}
            if not payload.target_folder_id:
                raise HTTPException(status_code=400, detail={"code": "TARGET_FOLDER_REQUIRED", "message": "target_folder_id is required to move a file."})
            moved = await service.move_file(doc.cloud_file_id, payload.target_folder_id)
            doc.cloud_folder_id = payload.target_folder_id
            db.add(AuditLog(owner_id=user.id, action="AGENT_DRIVE_FILE_MOVED", object_type="Document", object_id=doc.id, source_id=doc.source_id, new_value_json={"drive_file_id": doc.cloud_file_id, "target_folder_id": payload.target_folder_id}))
            db.commit()
            return {"answer": f"Moved {doc.title}.", "tool": "drive.move", "result": moved, "verified": payload.target_folder_id in moved.get("parents", [])}

        if "delete" in lowered or "trash" in lowered:
            if not payload.confirmed:
                return {"requires_confirmation": True, "risk": "TRASH_DRIVE_FILE", "message": "Confirm before trashing this Drive file.", "source": top}
            trashed = await service.trash_file(doc.cloud_file_id)
            db.add(AuditLog(owner_id=user.id, action="AGENT_DRIVE_FILE_TRASHED", object_type="Document", object_id=doc.id, source_id=doc.source_id, new_value_json={"drive_file_id": doc.cloud_file_id}))
            db.commit()
            return {"answer": f"Moved {doc.title} to trash.", "tool": "drive.trash", "result": trashed, "verified": bool(trashed.get("trashed"))}

        content = await service.read_text_content(doc.cloud_file_id)
        audit(db, user, "AGENT_DRIVE_FILE_READ", doc.cloud_file_id, {"query": query, "document_id": doc.id})
        return {
            "answer": content.text[:800] if content.text else "The file was found, but no readable text was extracted.",
            "tool": "drive.read",
            "sources": [top],
            "verified": True,
            "document": {"id": doc.id, "drive_file_id": doc.cloud_file_id, "title": doc.title, "mime_type": doc.mime_type},
        }
    except DriveContentError as exc:
        handle_drive_error(exc)


@router.post("/folders")
async def create_drive_folder(payload: CreateFolderRequest, user: User = Depends(current_user), db: Session = Depends(get_db)):
    service = drive_service_for_user(db, user)
    try:
        folder = await service.create_folder(payload.name, payload.parent_id)
        audit(db, user, "DRIVE_FOLDER_CREATED", folder["id"], folder)
        return folder
    except DriveContentError as exc:
        handle_drive_error(exc)


@router.post("/files/text")
async def create_text_file(payload: CreateTextFileRequest, user: User = Depends(current_user), db: Session = Depends(get_db)):
    service = drive_service_for_user(db, user)
    try:
        created = await service.create_text_file(payload.name, payload.text, payload.parent_id)
        audit(db, user, "DRIVE_TEXT_FILE_CREATED", created["id"], {"name": payload.name})
        return created
    except DriveContentError as exc:
        handle_drive_error(exc)


@router.patch("/files/{file_id}/rename")
async def rename_drive_file(file_id: str, payload: RenameRequest, user: User = Depends(current_user), db: Session = Depends(get_db)):
    service = drive_service_for_user(db, user)
    try:
        renamed = await service.rename_file(file_id, payload.name)
        audit(db, user, "DRIVE_FILE_RENAMED", file_id, {"name": payload.name})
        return renamed
    except DriveContentError as exc:
        handle_drive_error(exc)


@router.patch("/files/{file_id}/move")
async def move_drive_file(file_id: str, payload: MoveRequest, user: User = Depends(current_user), db: Session = Depends(get_db)):
    service = drive_service_for_user(db, user)
    try:
        moved = await service.move_file(file_id, payload.parent_id)
        audit(db, user, "DRIVE_FILE_MOVED", file_id, {"parent_id": payload.parent_id})
        return moved
    except DriveContentError as exc:
        handle_drive_error(exc)


@router.patch("/files/{file_id}/trash")
async def trash_drive_file(file_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    service = drive_service_for_user(db, user)
    try:
        trashed = await service.trash_file(file_id)
        audit(db, user, "DRIVE_FILE_TRASHED", file_id, {})
        return trashed
    except DriveContentError as exc:
        handle_drive_error(exc)


@router.patch("/files/{file_id}/restore")
async def restore_drive_file(file_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    service = drive_service_for_user(db, user)
    try:
        restored = await service.restore_file(file_id)
        audit(db, user, "DRIVE_FILE_RESTORED", file_id, {})
        return restored
    except DriveContentError as exc:
        handle_drive_error(exc)


@router.delete("/files/{file_id}")
async def delete_drive_file(file_id: str, payload: DeleteRequest, user: User = Depends(current_user), db: Session = Depends(get_db)):
    service = drive_service_for_user(db, user)
    try:
        deleted = await service.delete_file(file_id, payload.confirmation)
        audit(db, user, "DRIVE_FILE_PERMANENTLY_DELETED", file_id, {})
        return deleted
    except DriveContentError as exc:
        handle_drive_error(exc)
