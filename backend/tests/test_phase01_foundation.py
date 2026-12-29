from io import BytesIO
from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def auth_headers() -> dict[str, str]:
    email = f"{uuid4()}@example.com"
    client.post("/auth/register", json={"email": email, "password": "correct horse battery staple"})
    response = client.post("/auth/login", json={"email": email, "password": "correct horse battery staple"})
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_health_and_ready():
    health = client.get("/health")
    ready = client.get("/ready")

    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert ready.status_code == 200
    assert ready.json()["status"] == "ready"
    assert ready.json()["ai"]["ocr"] == "not_configured"


def test_document_upload_retrieval_and_delete_integration():
    headers = auth_headers()
    upload = client.post(
        "/api/documents/upload",
        files={"upload": ("note.txt", BytesIO(b"Project certificate text"), "text/plain")},
        headers=headers,
    )

    assert upload.status_code == 200
    body = upload.json()
    assert body["ocr_status"] == "completed"
    assert body["ocr_text"] == "Project certificate text"

    listed = client.get("/api/documents", headers=headers)
    assert listed.status_code == 200
    assert listed.json()[0]["id"] == body["id"]

    fetched = client.get(f"/api/documents/{body['id']}", headers=headers)
    assert fetched.status_code == 200
    assert fetched.json()["ocr_text"] == "Project certificate text"

    deleted = client.delete(f"/api/documents/{body['id']}", headers=headers)
    assert deleted.status_code == 200
    assert deleted.json()["status"] == "ARCHIVED"

    missing = client.get(f"/api/documents/{body['id']}", headers=headers)
    assert missing.status_code == 404


def test_binary_document_upload_reports_ocr_unavailable():
    headers = auth_headers()
    upload = client.post(
        "/api/documents/upload",
        files={"upload": ("scan.png", BytesIO(b"\x89PNG\r\n\x1a\nfake"), "image/png")},
        headers=headers,
    )

    assert upload.status_code == 200
    assert upload.json()["ocr_status"] == "unavailable"
    assert upload.json()["ocr_text"] == ""


def test_invalid_file_upload_rejected():
    headers = auth_headers()
    upload = client.post(
        "/api/documents/upload",
        files={"upload": ("script.exe", BytesIO(b"not allowed"), "application/x-msdownload")},
        headers=headers,
    )

    assert upload.status_code == 400
    assert upload.json()["detail"]["error"]["code"] == "INVALID_UPLOAD"


def test_task_creation_status_update_and_missing_fields():
    headers = auth_headers()
    bad = client.post("/api/tasks", json={"description": "No title"}, headers=headers)
    assert bad.status_code == 422

    created = client.post("/api/tasks", json={"title": "Submit report"}, headers=headers)
    assert created.status_code == 200
    task_id = created.json()["id"]

    patched = client.patch(
        f"/api/tasks/{task_id}",
        json={"status": "IN_PROGRESS", "reason": "Started working"},
        headers=headers,
    )
    assert patched.status_code == 200
    assert patched.json()["status"] == "IN_PROGRESS"


def test_text_to_task_extraction_via_api_capture_text():
    headers = auth_headers()
    response = client.post(
        "/api/capture/text",
        json={"text": "Remind me to submit the project on Friday at 5 PM."},
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["intent"] == "TASK"
    task = client.get("/api/tasks", headers=headers).json()[0]
    assert "submit the project" in task["title"].lower()
    assert task["due_at"] is not None

