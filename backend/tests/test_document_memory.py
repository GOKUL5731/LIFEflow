from app.models import AuditLog, Document, Evidence, Memory, Relationship, Source, User
from app.services.document_memory import search_memory, upsert_drive_document_memory
from app.services.drive_content import DriveContentResult


def test_upsert_drive_document_memory_creates_source_document_memory_and_evidence(db_session):
    user = User(email="drive-memory@example.com", password_hash="x")
    db_session.add(user)
    db_session.commit()

    result = DriveContentResult(
        file_id="drive-aws-cert",
        name="AWS Certificate.txt",
        mime_type="text/plain",
        text="Certificate ID: AWS-123 issued by AWS Academy awarded to Gokul",
        source="download",
        metadata={"parents": ["folder-1"], "modifiedTime": "2026-09-13T10:00:00Z"},
    )

    doc = upsert_drive_document_memory(db_session, user, result)
    db_session.commit()

    assert doc.cloud_file_id == "drive-aws-cert"
    assert doc.storage_mode == "GOOGLE_DRIVE"
    assert doc.type == "Certificate"
    assert doc.metadata_json["extracted_fields"]["certificate_id"] == "AWS-123"
    assert db_session.query(Source).filter(Source.owner_id == user.id).count() == 1
    assert db_session.query(Memory).filter(Memory.owner_id == user.id).count() == 1
    assert db_session.query(Relationship).filter(Relationship.owner_id == user.id).count() == 1
    assert db_session.query(Evidence).filter(Evidence.owner_id == user.id).count() == 1
    assert db_session.query(AuditLog).filter(AuditLog.action == "DRIVE_DOCUMENT_INDEXED").count() == 1


def test_search_memory_is_user_scoped_and_returns_drive_source(db_session):
    user_a = User(email="a@example.com", password_hash="x")
    user_b = User(email="b@example.com", password_hash="x")
    db_session.add_all([user_a, user_b])
    db_session.commit()

    upsert_drive_document_memory(
        db_session,
        user_a,
        DriveContentResult(
            file_id="drive-a",
            name="Laptop Invoice.txt",
            mime_type="text/plain",
            text="Invoice total INR 82000 merchant ABC Electronics laptop",
            source="download",
            metadata={},
        ),
    )
    upsert_drive_document_memory(
        db_session,
        user_b,
        DriveContentResult(
            file_id="drive-b",
            name="Private Certificate.txt",
            mime_type="text/plain",
            text="AWS certificate private user",
            source="download",
            metadata={},
        ),
    )
    db_session.commit()

    results = search_memory(db_session, user_a, "laptop invoice")

    assert results
    assert results[0]["drive_file_id"] == "drive-a"
    assert all(item.get("drive_file_id") != "drive-b" for item in results)
    assert db_session.query(Document).filter(Document.owner_id == user_b.id).count() == 1
