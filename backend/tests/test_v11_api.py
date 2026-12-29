from io import BytesIO
from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def auth_headers() -> dict[str, str]:
    email = f"{uuid4()}@example.com"
    client.post("/auth/register", json={"email": email, "password": "correct horse battery staple"})
    token = client.post("/auth/login", json={"email": email, "password": "correct horse battery staple"}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_share_analyze_does_not_create_task():
    headers = auth_headers()
    response = client.post(
        "/api/share/analyze",
        json={"text": "Submit the project report on Friday before 5 PM. Bring the printed copy and presentation."},
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["intent"] == "TASK"
    assert response.json()["actions"]
    assert client.get("/api/tasks", headers=headers).json() == []


def test_dashboard_timeline_search_assistant_and_evidence_endpoints():
    headers = auth_headers()
    upload = client.post(
        "/api/documents/upload",
        files={"upload": ("aws-certificate.txt", BytesIO(b"Certificate ID: AWS-123 issued by AWS Academy"), "text/plain")},
        headers=headers,
    ).json()
    client.post("/api/capture/text", json={"text": "Remind me to submit certificate Friday at 5 PM"}, headers=headers)
    client.post(
        "/evidence",
        json={"evidence_type": "DOCUMENT", "source_object": "certificate submitted", "confidence": 0.6},
        headers=headers,
    )

    dashboard = client.get("/api/dashboard", headers=headers)
    timeline = client.get("/api/timeline", headers=headers)
    search = client.post("/api/search", json={"query": "AWS certificate"}, headers=headers)
    assistant = client.post("/api/assistant/query", json={"query": "What certificates do I have?"}, headers=headers)
    evidence = client.get("/api/evidence", headers=headers)

    assert dashboard.status_code == 200
    assert dashboard.json()["documents"] >= 1
    assert timeline.status_code == 200
    assert any(item["id"] == upload["id"] for item in timeline.json())
    assert search.status_code == 200
    assert search.json()["results"]
    assert assistant.status_code == 200
    assert assistant.json()["sources"]
    assert evidence.status_code == 200


def test_document_upload_classifies_and_extracts_fields():
    headers = auth_headers()
    response = client.post(
        "/api/documents/upload",
        files={
            "upload": (
                "certificate.txt",
                BytesIO(b"This certificate is issued by XYZ Academy. Certificate ID: ABC-123"),
                "text/plain",
            )
        },
        headers=headers,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["document_type"] == "Certificate"
    assert body["extracted_fields"]["certificate_id"] == "ABC-123"

