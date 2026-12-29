from fastapi.testclient import TestClient
from uuid import uuid4

from app.main import app


client = TestClient(app)


def auth_headers(email: str | None = None) -> dict[str, str]:
    email = email or f"{uuid4()}@example.com"
    client.post("/auth/register", json={"email": email, "password": "correct horse battery staple"})
    response = client.post("/auth/login", json={"email": email, "password": "correct horse battery staple"})
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_share_message_creates_task_and_reminder():
    headers = auth_headers()
    response = client.post(
        "/capture/share",
        json={"text": "Project report must be submitted Friday at 5 pm", "source_app": "test"},
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["intent"] == "TASK"

    tasks = client.get("/tasks", headers=headers).json()
    reminders = client.get("/reminders", headers=headers).json()

    assert len(tasks) == 1
    assert len(reminders) == 1


def test_high_confidence_evidence_completes_matching_task():
    headers = auth_headers()
    task = client.post("/tasks", json={"title": "Submit project report"}, headers=headers).json()

    response = client.post(
        "/evidence",
        json={"evidence_type": "SUBMISSION_CONFIRMATION", "source_object": "Submitted project report successfully", "confidence": 0.75},
        headers=headers,
    )

    assert response.status_code == 200
    updated = client.get("/tasks", headers=headers).json()
    updated_task = next(item for item in updated if item["id"] == task["id"])
    assert updated_task["status"] == "COMPLETED"
