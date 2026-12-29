from datetime import datetime

from pydantic import BaseModel, EmailStr


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TaskCreate(BaseModel):
    title: str
    description: str = ""
    due_at: datetime | None = None
    priority: str = "NORMAL"


class TaskPatch(BaseModel):
    status: str
    reason: str = "User requested status change."


class ReminderCreate(BaseModel):
    task_id: str | None = None
    remind_at: datetime
    recurrence: str | None = None


class EvidenceCreate(BaseModel):
    evidence_type: str
    source_object: str
    confidence: float = 0.0


class ShareRequest(BaseModel):
    text: str
    source_app: str | None = None


class SearchRequest(BaseModel):
    query: str


class TextCaptureRequest(BaseModel):
    text: str
    source_app: str | None = "manual-text"


class ActionConfirmRequest(BaseModel):
    candidate_id: str
    create_reminder: bool = True


class ActionRejectRequest(BaseModel):
    candidate_id: str
    reason: str = ""


class ConflictResolveRequest(BaseModel):
    resolution: str


class EventCreate(BaseModel):
    title: str
    description: str = ""
    starts_at: datetime | None = None
    ends_at: datetime | None = None


class ObligationCreate(BaseModel):
    description: str
    deadline: datetime | None = None
    priority: str = "MEDIUM"


class StorageSettingsPatch(BaseModel):
    storage_mode: str | None = None
    selective_sync: dict[str, bool] | None = None
    folder_mapping: dict[str, str] | None = None
    encrypt_cloud_backups: bool | None = None


class GoogleDisconnectRequest(BaseModel):
    delete_cloud_copies: bool = False


class ShareLinkCreate(BaseModel):
    document_id: str
    expires_hours: int = 24
    download_allowed: bool = True


class DeleteAccountPreviewRequest(BaseModel):
    include_google_drive_files: bool = False
    confirmation: str | None = None


class ExpenseCreate(BaseModel):
    amount: float
    merchant: str | None = None
    category: str | None = None


class AssetCreate(BaseModel):
    name: str
    purchase_price: float | None = None
    seller: str | None = None


class WarrantyCreate(BaseModel):
    asset_id: str
    duration_months: int
    provider: str | None = None
