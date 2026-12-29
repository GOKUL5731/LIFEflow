import hashlib
import re
import unicodedata
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.common.enums import LifecycleStatus, SourceType
from app.extraction.service import classify_document_text, extract_document_fields
from app.models import AuditLog, Document, Evidence, Memory, Relationship, Source, User
from app.services.drive_content import DriveContentResult


PROCESSING_VERSION = "drive-memory-v1"


def _tokens(text: str) -> set[str]:
    # Keep combining vowel signs attached to their base letters in Indic scripts.
    normalized = unicodedata.normalize("NFKC", text).casefold()
    words = "".join(c if unicodedata.category(c)[0] in "LMN" else " " for c in normalized)
    return {word for word in words.split() if len(word) > 1 and any(c.isalnum() for c in word)}


def keyword_embedding(text: str) -> dict[str, float]:
    terms = _tokens(text)
    if not terms:
        return {}
    weight = 1.0 / len(terms)
    return {term: weight for term in sorted(terms)}


def semantic_score(query: str, *parts: str) -> float:
    query_terms = _tokens(query)
    if not query_terms:
        return 0.0
    haystack_terms = _tokens(" ".join(part for part in parts if part))
    if not haystack_terms:
        return 0.0
    overlap = query_terms & haystack_terms
    return len(overlap) / len(query_terms)


def summarize_text(text: str, limit: int = 320) -> str:
    cleaned = re.sub(r"\s+", " ", text).strip()
    if len(cleaned) <= limit:
        return cleaned
    return cleaned[: limit - 3].rstrip() + "..."


def build_memory_payload(result: DriveContentResult) -> dict[str, Any]:
    classification = classify_document_text(result.text, result.name)
    fields = extract_document_fields(result.text, classification["document_type"])
    text_hash = hashlib.sha256(result.text.encode("utf-8", errors="ignore")).hexdigest()
    metadata = result.metadata or {}
    return {
        "drive_file_id": result.file_id,
        "name": result.name,
        "mime_type": result.mime_type,
        "folder_ids": metadata.get("parents", []),
        "modified_time": metadata.get("modifiedTime"),
        "size": metadata.get("size"),
        "web_view_link": metadata.get("webViewLink"),
        "web_content_link": metadata.get("webContentLink"),
        "document_type": classification["document_type"],
        "classification": classification,
        "extracted_fields": fields,
        "entities": {
            "dates": re.findall(r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b", result.text),
            "amounts": re.findall(r"(?:rs\.?|inr|₹|\$)\s*[0-9,]+(?:\.[0-9]{1,2})?", result.text, flags=re.I),
            "serial_numbers": re.findall(r"(?:serial\s*(?:number|no)[:\s#-]*)([A-Z0-9-]+)", result.text, flags=re.I),
        },
        "embedding": keyword_embedding(f"{result.name} {result.text}"),
        "text_hash": text_hash,
        "text_length": len(result.text),
        "source": result.source,
        "processing_version": PROCESSING_VERSION,
        "indexed_at": datetime.utcnow().isoformat(),
    }


def upsert_drive_document_memory(db: Session, user: User, result: DriveContentResult) -> Document:
    payload = build_memory_payload(result)
    digest = payload["text_hash"]
    title = result.name or f"Drive file {result.file_id}"
    source = (
        db.query(Source)
        .filter(
            Source.owner_id == user.id,
            Source.source_type == SourceType.CLOUD,
            Source.content_hash == result.file_id,
        )
        .first()
    )
    if source is None:
        source = Source(
            owner_id=user.id,
            source_type=SourceType.CLOUD,
            original_name=title,
            content_hash=result.file_id,
            metadata_json={"provider": "google_drive", **payload},
        )
        db.add(source)
        db.flush()
    else:
        source.original_name = title
        source.metadata_json = {"provider": "google_drive", **payload}

    doc = (
        db.query(Document)
        .filter(
            Document.owner_id == user.id,
            Document.cloud_provider == "google_drive",
            Document.cloud_file_id == result.file_id,
        )
        .first()
    )
    if doc is None:
        doc = Document(
            owner_id=user.id,
            title=title,
            type=payload["document_type"],
            category=payload["document_type"],
            original_path=f"gdrive://{result.file_id}",
            storage_mode="GOOGLE_DRIVE",
            cloud_provider="google_drive",
            cloud_file_id=result.file_id,
            cloud_folder_id=(payload["folder_ids"] or [None])[0],
            sync_status="INDEXED",
            last_synced_at=datetime.utcnow(),
            remote_hash=digest,
            mime_type=result.mime_type,
            ocr_text=result.text,
            metadata_json=payload,
            confidence=payload["classification"]["confidence"] if result.text else 0.2,
            hash=digest,
            source_id=source.id,
            lifecycle_status=LifecycleStatus.ACTIVE,
            processing_method=result.source,
            processing_version=PROCESSING_VERSION,
        )
        db.add(doc)
        db.flush()
    else:
        doc.title = title
        doc.type = payload["document_type"]
        doc.category = payload["document_type"]
        doc.cloud_folder_id = (payload["folder_ids"] or [None])[0]
        doc.sync_status = "INDEXED"
        doc.last_synced_at = datetime.utcnow()
        doc.remote_hash = digest
        doc.mime_type = result.mime_type
        doc.ocr_text = result.text
        doc.metadata_json = payload
        doc.confidence = payload["classification"]["confidence"] if result.text else 0.2
        doc.hash = digest
        doc.processing_method = result.source
        doc.processing_version = PROCESSING_VERSION

    memory = (
        db.query(Memory)
        .filter(Memory.owner_id == user.id, Memory.source_id == source.id, Memory.title == title)
        .first()
    )
    body = summarize_text(result.text) if result.text else f"Indexed Drive file {title} without readable text."
    if memory is None:
        memory = Memory(owner_id=user.id, title=title, body=body, source_id=source.id, confidence=doc.confidence)
        db.add(memory)
        db.flush()
    else:
        memory.body = body
        memory.confidence = doc.confidence

    existing_relationship = (
        db.query(Relationship)
        .filter(
            Relationship.owner_id == user.id,
            Relationship.from_type == "Document",
            Relationship.from_id == doc.id,
            Relationship.to_type == "Memory",
            Relationship.to_id == memory.id,
        )
        .first()
    )
    if existing_relationship is None:
        db.add(Relationship(owner_id=user.id, from_type="Document", from_id=doc.id, to_type="Memory", to_id=memory.id, relationship_type="INDEXED_AS", confidence=doc.confidence, source_id=source.id))

    evidence = (
        db.query(Evidence)
        .filter(Evidence.owner_id == user.id, Evidence.source_object_type == "Document", Evidence.source_object_id == doc.id)
        .first()
    )
    if evidence is None:
        db.add(Evidence(owner_id=user.id, type="DOCUMENT", evidence_type=payload["document_type"].upper(), source_object_id=doc.id, source_object_type="Document", source_object=title, content_reference=f"gdrive://{result.file_id}", hash=digest, metadata_json=payload, confidence=doc.confidence, source_id=source.id))
    else:
        evidence.evidence_type = payload["document_type"].upper()
        evidence.source_object = title
        evidence.content_reference = f"gdrive://{result.file_id}"
        evidence.hash = digest
        evidence.metadata_json = payload
        evidence.confidence = doc.confidence

    db.add(AuditLog(owner_id=user.id, action="DRIVE_DOCUMENT_INDEXED", object_type="Document", object_id=doc.id, source_id=source.id, new_value_json={"drive_file_id": result.file_id, "document_type": doc.type, "text_length": len(result.text)}))
    return doc


def search_memory(db: Session, user: User, query: str, limit: int = 10) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    docs = db.query(Document).filter(Document.owner_id == user.id, Document.lifecycle_status == LifecycleStatus.ACTIVE).all()
    for doc in docs:
        metadata = doc.metadata_json or {}
        score = semantic_score(query, doc.title, doc.ocr_text, str(metadata.get("extracted_fields", {})), str(metadata.get("entities", {})))
        if score:
            rows.append({
                "type": "document",
                "id": doc.id,
                "title": doc.title,
                "score": round(score, 4),
                "source": doc.source_id,
                "drive_file_id": doc.cloud_file_id,
                "mime_type": doc.mime_type,
                "document_type": doc.type,
                "snippet": summarize_text(doc.ocr_text, 180),
                "verified_source": bool(doc.cloud_file_id),
            })
    memories = db.query(Memory).filter(Memory.owner_id == user.id).all()
    for memory in memories:
        score = semantic_score(query, memory.title, memory.body)
        if score:
            rows.append({
                "type": "memory",
                "id": memory.id,
                "title": memory.title,
                "score": round(score, 4),
                "source": memory.source_id,
                "snippet": summarize_text(memory.body, 180),
                "verified_source": bool(memory.source_id),
            })
    return sorted(rows, key=lambda item: item["score"], reverse=True)[:limit]
