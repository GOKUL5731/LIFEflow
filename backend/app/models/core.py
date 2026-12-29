from datetime import datetime
from typing import Any
from uuid import uuid4

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from app.common.enums import LifecycleStatus, SourceType, TaskStatus
from app.database.base import Base


def new_id() -> str:
    return str(uuid4())


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    email: Mapped[str] = mapped_column(String, unique=True, index=True)
    password_hash: Mapped[str | None] = mapped_column(String, nullable=True)
    google_id: Mapped[str | None] = mapped_column(String, nullable=True, unique=True, index=True)
    google_name: Mapped[str | None] = mapped_column(String, nullable=True)
    google_picture: Mapped[str | None] = mapped_column(String, nullable=True)
    timezone: Mapped[str] = mapped_column(String, default="Asia/Calcutta")


class Source(Base, TimestampMixin):
    __tablename__ = "sources"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    source_type: Mapped[str] = mapped_column(String, default=SourceType.MANUAL)
    original_name: Mapped[str | None] = mapped_column(String, nullable=True)
    content_hash: Mapped[str | None] = mapped_column(String, nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)


class Document(Base, TimestampMixin):
    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String)
    type: Mapped[str] = mapped_column(String, default="UNKNOWN")
    category: Mapped[str | None] = mapped_column(String, nullable=True)
    original_path: Mapped[str] = mapped_column(String)
    storage_mode: Mapped[str] = mapped_column(String, default="LOCAL_ONLY")
    local_path: Mapped[str | None] = mapped_column(String, nullable=True)
    cloud_provider: Mapped[str | None] = mapped_column(String, nullable=True)
    cloud_file_id: Mapped[str | None] = mapped_column(String, nullable=True)
    cloud_folder_id: Mapped[str | None] = mapped_column(String, nullable=True)
    encrypted: Mapped[bool] = mapped_column(Boolean, default=False)
    encryption_version: Mapped[str | None] = mapped_column(String, nullable=True)
    sync_status: Mapped[str] = mapped_column(String, default="LOCAL_ONLY")
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    remote_hash: Mapped[str | None] = mapped_column(String, nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    enhanced_path: Mapped[str | None] = mapped_column(String, nullable=True)
    mime_type: Mapped[str] = mapped_column(String, default="application/octet-stream")
    ocr_text: Mapped[str] = mapped_column(Text, default="")
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    hash: Mapped[str] = mapped_column(String, index=True)
    source_id: Mapped[str] = mapped_column(ForeignKey("sources.id"))
    lifecycle_status: Mapped[str] = mapped_column(String, default=LifecycleStatus.ACTIVE)
    processing_method: Mapped[str] = mapped_column(String, default="deterministic")
    processing_version: Mapped[str] = mapped_column(String, default="v1-foundation")
    versions: Mapped[list["DocumentVersion"]] = relationship(cascade="all, delete-orphan")


class DocumentVersion(Base, TimestampMixin):
    __tablename__ = "document_versions"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id"), index=True)
    version_number: Mapped[int] = mapped_column(Integer)
    original_path: Mapped[str] = mapped_column(String)
    content_hash: Mapped[str] = mapped_column(String)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class Expense(Base, TimestampMixin):
    __tablename__ = "expenses"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    amount: Mapped[float] = mapped_column(Float)
    currency: Mapped[str] = mapped_column(String, default="INR")
    merchant: Mapped[str | None] = mapped_column(String, nullable=True)
    category: Mapped[str | None] = mapped_column(String, nullable=True)
    transaction_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    payment_method: Mapped[str | None] = mapped_column(String, nullable=True)
    recurring: Mapped[bool] = mapped_column(Boolean, default=False)
    source_id: Mapped[str | None] = mapped_column(ForeignKey("sources.id"), nullable=True)
    linked_asset_id: Mapped[str | None] = mapped_column(String, nullable=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)


class Asset(Base, TimestampMixin):
    __tablename__ = "assets"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String)
    brand: Mapped[str | None] = mapped_column(String, nullable=True)
    model: Mapped[str | None] = mapped_column(String, nullable=True)
    serial_number: Mapped[str | None] = mapped_column(String, nullable=True)
    purchase_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    purchase_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    seller: Mapped[str | None] = mapped_column(String, nullable=True)
    status: Mapped[str] = mapped_column(String, default="OWNED")


class Warranty(Base, TimestampMixin):
    __tablename__ = "warranties"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    asset_id: Mapped[str] = mapped_column(ForeignKey("assets.id"), index=True)
    provider: Mapped[str | None] = mapped_column(String, nullable=True)
    start_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    end_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    duration: Mapped[str | None] = mapped_column(String, nullable=True)
    warranty_type: Mapped[str | None] = mapped_column(String, nullable=True)
    source_id: Mapped[str | None] = mapped_column(ForeignKey("sources.id"), nullable=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(String, default="NOT_STARTED")  # NOT_STARTED, ACTIVE, EXPIRING_SOON, EXPIRED, CLAIM_IN_PROGRESS, REPAIRED, REPLACED, CANCELLED
    serial_number: Mapped[str | None] = mapped_column(String, nullable=True)
    terms: Mapped[str | None] = mapped_column(Text, nullable=True)
    document_id: Mapped[str | None] = mapped_column(ForeignKey("documents.id"), nullable=True)
    derived_from: Mapped[str | None] = mapped_column(String, nullable=True)  # How the date was calculated
    claim_history_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=list)
    reminder_days: Mapped[int] = mapped_column(Integer, default=30)  # Days before expiry to remind
    processing_method: Mapped[str] = mapped_column(String, default="manual")
    processing_version: Mapped[str] = mapped_column(String, default="v1.4")


class Repair(Base, TimestampMixin):
    __tablename__ = "repairs"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    asset_id: Mapped[str] = mapped_column(ForeignKey("assets.id"), index=True)
    date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    service_provider: Mapped[str | None] = mapped_column(String, nullable=True)
    description: Mapped[str] = mapped_column(Text, default="")
    cost: Mapped[float | None] = mapped_column(Float, nullable=True)
    warranty_claim: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String, default="SCHEDULED")  # SCHEDULED, IN_PROGRESS, COMPLETED, CANCELLED
    source_id: Mapped[str | None] = mapped_column(ForeignKey("sources.id"), nullable=True)
    document_id: Mapped[str | None] = mapped_column(ForeignKey("documents.id"), nullable=True)
    linked_expense_id: Mapped[str | None] = mapped_column(String, nullable=True)
    service_type: Mapped[str] = mapped_column(String, default="REPAIR")  # REPAIR, MAINTENANCE, REPLACEMENT, INSPECTION
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    processing_method: Mapped[str] = mapped_column(String, default="manual")
    processing_version: Mapped[str] = mapped_column(String, default="v1.4")


class Bill(Base, TimestampMixin):
    __tablename__ = "bills"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    provider: Mapped[str] = mapped_column(String)
    bill_number: Mapped[str | None] = mapped_column(String, nullable=True)
    amount: Mapped[float] = mapped_column(Float)
    currency: Mapped[str] = mapped_column(String, default="INR")
    due_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    billing_period_start: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    billing_period_end: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String, default="PENDING")  # PENDING, PAID, OVERDUE, CANCELLED
    source_id: Mapped[str | None] = mapped_column(ForeignKey("sources.id"), nullable=True)
    document_id: Mapped[str | None] = mapped_column(ForeignKey("documents.id"), nullable=True)
    linked_expense_id: Mapped[str | None] = mapped_column(String, nullable=True)
    payment_match_confidence: Mapped[float] = mapped_column(Float, default=0.0)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    category: Mapped[str | None] = mapped_column(String, nullable=True)
    processing_method: Mapped[str] = mapped_column(String, default="manual")
    processing_version: Mapped[str] = mapped_column(String, default="v1.4")


class Subscription(Base, TimestampMixin):
    __tablename__ = "subscriptions"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    provider: Mapped[str] = mapped_column(String)
    amount: Mapped[float] = mapped_column(Float)
    currency: Mapped[str] = mapped_column(String, default="INR")
    frequency: Mapped[str] = mapped_column(String)  # MONTHLY, YEARLY, WEEKLY, QUARTERLY
    next_expected_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String, default="ACTIVE")  # ACTIVE, PAUSED, CANCELLED, EXPIRED
    source_id: Mapped[str | None] = mapped_column(ForeignKey("sources.id"), nullable=True)
    service_name: Mapped[str | None] = mapped_column(String, nullable=True)
    category: Mapped[str | None] = mapped_column(String, nullable=True)
    annualized_cost: Mapped[float | None] = mapped_column(Float, nullable=True)
    linked_expense_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    processing_method: Mapped[str] = mapped_column(String, default="manual")
    processing_version: Mapped[str] = mapped_column(String, default="v1.4")


class ReturnWindow(Base, TimestampMixin):
    __tablename__ = "return_windows"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    asset_id: Mapped[str] = mapped_column(ForeignKey("assets.id"), index=True)
    expense_id: Mapped[str | None] = mapped_column(ForeignKey("expenses.id"), nullable=True)
    return_start: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    return_end: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String, default="RETURN_AVAILABLE")  # RETURN_AVAILABLE, RETURN_EXPIRING, RETURN_EXPIRED, RETURN_COMPLETED
    policy_reference: Mapped[str | None] = mapped_column(String, nullable=True)
    source_id: Mapped[str | None] = mapped_column(ForeignKey("sources.id"), nullable=True)
    document_id: Mapped[str | None] = mapped_column(ForeignKey("documents.id"), nullable=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    processing_method: Mapped[str] = mapped_column(String, default="manual")
    processing_version: Mapped[str] = mapped_column(String, default="v1.4")


class Obligation(Base, TimestampMixin):
    __tablename__ = "obligations"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String, default="New Obligation")
    description: Mapped[str] = mapped_column(Text)
    type: Mapped[str] = mapped_column(String, default="OTHER") # TASK, PAYMENT, SUBMISSION, etc.
    deadline: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String, default="PENDING") # PENDING, PARTIAL, COMPLETED, etc.
    priority: Mapped[str] = mapped_column(String, default="NORMAL")
    source_id: Mapped[str | None] = mapped_column(ForeignKey("sources.id"), nullable=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    completion_confidence: Mapped[float] = mapped_column(Float, default=0.0)
    required_evidence_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completion_method: Mapped[str | None] = mapped_column(String, nullable=True)
    state: Mapped[str] = mapped_column(String, default="ACTIVE")


class Task(Base, TimestampMixin):
    __tablename__ = "tasks"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String)
    description: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String, default=TaskStatus.PENDING)
    priority: Mapped[str] = mapped_column(String, default="NORMAL")
    due_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    recurrence: Mapped[str | None] = mapped_column(String, nullable=True)
    source_id: Mapped[str | None] = mapped_column(ForeignKey("sources.id"), nullable=True)
    obligation_id: Mapped[str | None] = mapped_column(ForeignKey("obligations.id"), nullable=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)


class Reminder(Base, TimestampMixin):
    __tablename__ = "reminders"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    task_id: Mapped[str | None] = mapped_column(ForeignKey("tasks.id"), nullable=True)
    event_id: Mapped[str | None] = mapped_column(ForeignKey("events.id"), nullable=True)
    remind_at: Mapped[datetime] = mapped_column(DateTime)
    recurrence: Mapped[str | None] = mapped_column(String, nullable=True)
    status: Mapped[str] = mapped_column(String, default="SCHEDULED")
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    retryable: Mapped[bool] = mapped_column(Boolean, default=False)
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    dependency_type: Mapped[str | None] = mapped_column(String, nullable=True)
    dependency_id: Mapped[str | None] = mapped_column(String, nullable=True)
    offset_days: Mapped[int | None] = mapped_column(Integer, nullable=True)


class Event(Base, TimestampMixin):
    __tablename__ = "events"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String)
    description: Mapped[str] = mapped_column(Text, default="")
    starts_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    source_id: Mapped[str | None] = mapped_column(ForeignKey("sources.id"), nullable=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)


class Memory(Base, TimestampMixin):
    __tablename__ = "memories"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String)
    body: Mapped[str] = mapped_column(Text)
    source_id: Mapped[str | None] = mapped_column(ForeignKey("sources.id"), nullable=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)


class ActionCandidate(Base, TimestampMixin):
    __tablename__ = "action_candidates"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    intent: Mapped[str] = mapped_column(String)
    title: Mapped[str] = mapped_column(String)
    description: Mapped[str] = mapped_column(Text, default="")
    due_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    start_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    end_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    recurrence: Mapped[str | None] = mapped_column(String, nullable=True)
    priority: Mapped[str] = mapped_column(String, default="MEDIUM")
    requirements_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    entities_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    source_id: Mapped[str] = mapped_column(ForeignKey("sources.id"))
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    confidence_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    ambiguities_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    duplicate_candidates_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    conflict_ids_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String, default="PENDING")
    extraction_version: Mapped[str] = mapped_column(String, default="v1.2-rules")


class Requirement(Base, TimestampMixin):
    __tablename__ = "requirements"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String, default="Requirement")
    text: Mapped[str] = mapped_column(String)
    status: Mapped[str] = mapped_column(String, default="PENDING") # MISSING, PENDING, FOUND, VERIFIED, NOT_APPLICABLE
    required: Mapped[bool] = mapped_column(Boolean, default=True)
    weight: Mapped[float] = mapped_column(Float, default=1.0)
    task_id: Mapped[str | None] = mapped_column(ForeignKey("tasks.id"), nullable=True)
    obligation_id: Mapped[str | None] = mapped_column(ForeignKey("obligations.id"), nullable=True)
    workflow_step_id: Mapped[str | None] = mapped_column(String, nullable=True) # Will map to workflows if needed
    event_id: Mapped[str | None] = mapped_column(ForeignKey("events.id"), nullable=True)
    source_id: Mapped[str | None] = mapped_column(ForeignKey("sources.id"), nullable=True)
    evidence_ids_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)


class TaskDependency(Base, TimestampMixin):
    __tablename__ = "task_dependencies"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    predecessor_task_id: Mapped[str] = mapped_column(ForeignKey("tasks.id"))
    successor_task_id: Mapped[str] = mapped_column(ForeignKey("tasks.id"))
    dependency_type: Mapped[str] = mapped_column(String, default="BLOCKS")
    source_id: Mapped[str | None] = mapped_column(ForeignKey("sources.id"), nullable=True)


class Conflict(Base, TimestampMixin):
    __tablename__ = "conflicts"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    conflict_type: Mapped[str] = mapped_column(String)
    object_type: Mapped[str] = mapped_column(String)
    object_id: Mapped[str | None] = mapped_column(String, nullable=True)
    existing_value: Mapped[str] = mapped_column(Text)
    new_value: Mapped[str] = mapped_column(Text)
    source_id: Mapped[str | None] = mapped_column(ForeignKey("sources.id"), nullable=True)
    severity: Mapped[str] = mapped_column(String, default="MEDIUM")
    status: Mapped[str] = mapped_column(String, default="OPEN")
    resolution: Mapped[str | None] = mapped_column(Text, nullable=True)


class AuditLog(Base, TimestampMixin):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    action: Mapped[str] = mapped_column(String)
    object_type: Mapped[str] = mapped_column(String)
    object_id: Mapped[str | None] = mapped_column(String, nullable=True)
    source_id: Mapped[str | None] = mapped_column(ForeignKey("sources.id"), nullable=True)
    old_value_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    new_value_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)


class StorageConnection(Base, TimestampMixin):
    __tablename__ = "storage_connections"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    provider: Mapped[str] = mapped_column(String)
    service: Mapped[str] = mapped_column(String, default="default")
    account_id: Mapped[str | None] = mapped_column(String, nullable=True)
    status: Mapped[str] = mapped_column(String, default="NOT_CONNECTED")
    connected_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_sync_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    scopes_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    folder_ids_json: Mapped[dict[str, str]] = mapped_column(JSON, default=dict)
    token_reference: Mapped[str | None] = mapped_column(String, nullable=True)


class StoragePolicy(Base, TimestampMixin):
    __tablename__ = "storage_policies"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), unique=True, index=True)
    storage_mode: Mapped[str] = mapped_column(String, default="LOCAL_ONLY")
    selective_sync_json: Mapped[dict[str, bool]] = mapped_column(JSON, default=dict)
    folder_mapping_json: Mapped[dict[str, str]] = mapped_column(JSON, default=dict)
    encrypt_cloud_backups: Mapped[bool] = mapped_column(Boolean, default=True)


class CloudFile(Base, TimestampMixin):
    __tablename__ = "cloud_files"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id"), index=True)
    provider: Mapped[str] = mapped_column(String)
    remote_id: Mapped[str | None] = mapped_column(String, nullable=True)
    remote_path: Mapped[str | None] = mapped_column(String, nullable=True)
    hash: Mapped[str | None] = mapped_column(String, nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class SyncJob(Base, TimestampMixin):
    __tablename__ = "sync_jobs"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    document_id: Mapped[str | None] = mapped_column(ForeignKey("documents.id"), nullable=True)
    operation: Mapped[str] = mapped_column(String)
    provider: Mapped[str] = mapped_column(String)
    status: Mapped[str] = mapped_column(String, default="PENDING")
    attempt_count: Mapped[int] = mapped_column(Integer, default=0)
    last_attempt_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    error_code: Mapped[str | None] = mapped_column(String, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)


class ShareLink(Base, TimestampMixin):
    __tablename__ = "share_links"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)


class PredictiveObligationProfile(Base, TimestampMixin):
    __tablename__ = "predictive_obligation_profiles"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    obligation_type: Mapped[str] = mapped_column(String, index=True)
    historical_completion_times: Mapped[list[datetime]] = mapped_column(JSON, default=list)
    average_delay_hours: Mapped[float] = mapped_column(Float, default=0.0)
    completion_variance: Mapped[float] = mapped_column(Float, default=0.0)
    preferred_action_time: Mapped[str | None] = mapped_column(String, nullable=True)
    preferred_channel: Mapped[str | None] = mapped_column(String, nullable=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    sample_count: Mapped[int] = mapped_column(Integer, default=0)
    min_sample_threshold: Mapped[int] = mapped_column(Integer, default=3)


class SharedObligation(Base, TimestampMixin):
    __tablename__ = "shared_obligations"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    currency: Mapped[str] = mapped_column(String, default="INR")
    deadline: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String, default="PENDING")
    share_code: Mapped[str] = mapped_column(String, unique=True, index=True)


class SharedObligationParticipant(Base, TimestampMixin):
    __tablename__ = "shared_obligation_participants"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    obligation_id: Mapped[str] = mapped_column(ForeignKey("shared_obligations.id"), index=True)
    user_reference: Mapped[str] = mapped_column(String, index=True)
    role: Mapped[str] = mapped_column(String, default="PARTICIPANT")
    contribution: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String, default="PENDING")
    permissions_json: Mapped[dict[str, bool]] = mapped_column(JSON, default=dict)


class ActionPermission(Base, TimestampMixin):
    __tablename__ = "action_permissions"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), unique=True, index=True)
    document_organization: Mapped[str] = mapped_column(String, default="SAFE_AUTOMATION")
    reminder_creation: Mapped[str] = mapped_column(String, default="SAFE_AUTOMATION")
    pdf_generation: Mapped[str] = mapped_column(String, default="SAFE_AUTOMATION")
    draft_messages: Mapped[str] = mapped_column(String, default="SAFE_AUTOMATION")
    send_messages: Mapped[str] = mapped_column(String, default="CONFIRM_BEFORE_EXECUTION")
    share_documents: Mapped[str] = mapped_column(String, default="CONFIRM_BEFORE_EXECUTION")
    submit_forms: Mapped[str] = mapped_column(String, default="NEVER_AUTOMATE")
    payments: Mapped[str] = mapped_column(String, default="NEVER_AUTOMATE")


class UserSettings(Base, TimestampMixin):
    __tablename__ = "user_settings"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), unique=True, index=True)
    privacy_mode: Mapped[str] = mapped_column(String, default="HYBRID")
    ambient_voice_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    ambient_voice_auto_save: Mapped[bool] = mapped_column(Boolean, default=False)
    min_prediction_samples: Mapped[int] = mapped_column(Integer, default=3)
    confidence_threshold_high: Mapped[float] = mapped_column(Float, default=0.85)
    confidence_threshold_medium: Mapped[float] = mapped_column(Float, default=0.60)


class ObligationTemplate(Base, TimestampMixin):
    __tablename__ = "obligation_templates"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str] = mapped_column(String, default="CUSTOM")
    is_public: Mapped[bool] = mapped_column(Boolean, default=False)
    usage_count: Mapped[int] = mapped_column(Integer, default=0)


class TemplateStep(Base, TimestampMixin):
    __tablename__ = "template_steps"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    template_id: Mapped[str] = mapped_column(ForeignKey("obligation_templates.id"), index=True)
    step_number: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    estimated_duration_hours: Mapped[float | None] = mapped_column(Float, nullable=True)


class TemplateRequirement(Base, TimestampMixin):
    __tablename__ = "template_requirements"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    template_id: Mapped[str] = mapped_column(ForeignKey("obligation_templates.id"), index=True)
    title: Mapped[str] = mapped_column(String)
    required: Mapped[bool] = mapped_column(Boolean, default=True)
    weight: Mapped[float] = mapped_column(Float, default=1.0)


class TemplateEvidenceRule(Base, TimestampMixin):
    __tablename__ = "template_evidence_rules"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    template_id: Mapped[str] = mapped_column(ForeignKey("obligation_templates.id"), index=True)
    evidence_type: Mapped[str] = mapped_column(String)
    required: Mapped[bool] = mapped_column(Boolean, default=True)


class TemplateReminderRule(Base, TimestampMixin):
    __tablename__ = "template_reminder_rules"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    template_id: Mapped[str] = mapped_column(ForeignKey("obligation_templates.id"), index=True)
    days_before_deadline: Mapped[int] = mapped_column(Integer)
    message_template: Mapped[str] = mapped_column(String)


class LifeImportJob(Base, TimestampMixin):
    __tablename__ = "life_import_jobs"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    status: Mapped[str] = mapped_column(String, default="PENDING")
    sources_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    progress: Mapped[float] = mapped_column(Float, default=0.0)
    items_found: Mapped[int] = mapped_column(Integer, default=0)
    items_processed: Mapped[int] = mapped_column(Integer, default=0)
    errors_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    created_records_json: Mapped[dict[str, int]] = mapped_column(JSON, default=dict)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String, unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    download_allowed: Mapped[bool] = mapped_column(Boolean, default=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    download_count: Mapped[int] = mapped_column(Integer, default=0)


class EncryptionMetadata(Base, TimestampMixin):
    __tablename__ = "encryption_metadata"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id"), index=True)
    algorithm: Mapped[str] = mapped_column(String, default="AES-256-GCM")
    encryption_version: Mapped[str] = mapped_column(String, default="v1")
    nonce_hex: Mapped[str] = mapped_column(String)
    ciphertext_hash: Mapped[str] = mapped_column(String)
    key_reference: Mapped[str] = mapped_column(String)


class Evidence(Base, TimestampMixin):
    __tablename__ = "evidence"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    type: Mapped[str] = mapped_column(String, default="DOCUMENT") # DOCUMENT, IMAGE, RECEIPT, PAYMENT, EMAIL, MESSAGE, SCREENSHOT, VOICE, CONFIRMATION, USER_ASSERTION
    evidence_type: Mapped[str] = mapped_column(String)
    source_object_id: Mapped[str | None] = mapped_column(String, nullable=True)
    source_object_type: Mapped[str | None] = mapped_column(String, nullable=True)
    source_object: Mapped[str] = mapped_column(String) # Backwards compatibility
    content_reference: Mapped[str | None] = mapped_column(Text, nullable=True)
    hash: Mapped[str | None] = mapped_column(String, nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    matched_object: Mapped[str | None] = mapped_column(String, nullable=True)
    source_id: Mapped[str | None] = mapped_column(ForeignKey("sources.id"), nullable=True)


class Relationship(Base, TimestampMixin):
    __tablename__ = "relationships"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    from_type: Mapped[str] = mapped_column(String)
    from_id: Mapped[str] = mapped_column(String)
    to_type: Mapped[str] = mapped_column(String)
    to_id: Mapped[str] = mapped_column(String)
    relationship_type: Mapped[str] = mapped_column(String)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    source_id: Mapped[str | None] = mapped_column(ForeignKey("sources.id"), nullable=True)


class LifecycleEvent(Base, TimestampMixin):
    __tablename__ = "lifecycle_events"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    object_type: Mapped[str] = mapped_column(String)
    object_id: Mapped[str] = mapped_column(String)
    from_state: Mapped[str | None] = mapped_column(String, nullable=True)
    to_state: Mapped[str] = mapped_column(String)
    reason: Mapped[str] = mapped_column(Text, default="")

class EvidenceMatch(Base, TimestampMixin):
    __tablename__ = "evidence_matches"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    evidence_id: Mapped[str] = mapped_column(ForeignKey("evidence.id"), index=True)
    obligation_id: Mapped[str | None] = mapped_column(ForeignKey("obligations.id"), nullable=True)
    requirement_id: Mapped[str | None] = mapped_column(ForeignKey("requirements.id"), nullable=True)
    match_score: Mapped[float] = mapped_column(Float, default=0.0)
    matched_fields_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    unmatched_fields_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(String, default="PENDING") # PENDING, VERIFIED, REJECTED
    # Multimodal support
    visual_similarity: Mapped[float] = mapped_column(Float, default=0.0)
    text_similarity: Mapped[float] = mapped_column(Float, default=0.0)
    metadata_similarity: Mapped[float] = mapped_column(Float, default=0.0)
    temporal_match: Mapped[bool] = mapped_column(Boolean, default=False)
    graph_context_score: Mapped[float] = mapped_column(Float, default=0.0)
    modality_weights_json: Mapped[dict[str, float]] = mapped_column(JSON, default=dict)

class Workflow(Base, TimestampMixin):
    __tablename__ = "workflows"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    deadline: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String, default="PENDING")
    priority: Mapped[str] = mapped_column(String, default="NORMAL")
    source_id: Mapped[str | None] = mapped_column(ForeignKey("sources.id"), nullable=True)

class WorkflowStep(Base, TimestampMixin):
    __tablename__ = "workflow_steps"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    workflow_id: Mapped[str] = mapped_column(ForeignKey("workflows.id"), index=True)
    title: Mapped[str] = mapped_column(String)
    order: Mapped[int] = mapped_column(Integer, default=0)
    required: Mapped[bool] = mapped_column(Boolean, default=True)
    weight: Mapped[float] = mapped_column(Float, default=1.0)
    status: Mapped[str] = mapped_column(String, default="PENDING")
    dependency_ids_json: Mapped[list[str]] = mapped_column(JSON, default=list)

class WorkflowEvidence(Base, TimestampMixin):
    __tablename__ = "workflow_evidence"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    workflow_step_id: Mapped[str] = mapped_column(ForeignKey("workflow_steps.id"), index=True)
    evidence_id: Mapped[str] = mapped_column(ForeignKey("evidence.id"), index=True)

class ProactiveInsight(Base, TimestampMixin):
    __tablename__ = "proactive_insights"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    type: Mapped[str] = mapped_column(String) # MISSING_REQUIREMENT, UPCOMING_DEADLINE, UNVERIFIED_ACTION, CONFLICT, EXPIRING_ITEM, OVERDUE_ITEM, PENDING_ACTION
    title: Mapped[str] = mapped_column(String)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    severity: Mapped[str] = mapped_column(String, default="LOW") # LOW, MEDIUM, HIGH, CRITICAL
    related_object_type: Mapped[str | None] = mapped_column(String, nullable=True)
    related_object_id: Mapped[str | None] = mapped_column(String, nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    dismissed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    snoozed_until: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
