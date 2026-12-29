from datetime import datetime
from uuid import uuid4

from fastapi.testclient import TestClient

from app.database.session import SessionLocal
from app.main import app
from app.models import Reminder
from app.temporal.service import understand_time


client = TestClient(app)


def auth_headers() -> dict[str, str]:
    email = f"{uuid4()}@example.com"
    client.post("/auth/register", json={"email": email, "password": "correct horse battery staple"})
    token = client.post("/auth/login", json={"email": email, "password": "correct horse battery staple"}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_share_analysis_creates_action_candidate_only_then_confirmation_creates_task_and_reminder():
    headers = auth_headers()
    analyzed = client.post(
        "/api/share/analyze",
        json={"text": "Bro, submit the project report Friday before 5 PM and bring the printed copy."},
        headers=headers,
    ).json()

    assert analyzed["intent"] == "TASK"
    assert analyzed["id"]
    assert analyzed["requirements"] == ["printed copy"]
    assert analyzed["confidence_breakdown"]["intent_confidence"] > 0.8
    assert client.get("/api/tasks", headers=headers).json() == []

    confirmed = client.post("/api/actions/confirm", json={"candidate_id": analyzed["id"], "create_reminder": True}, headers=headers).json()
    assert "task" in confirmed["created"]
    assert "reminder" in confirmed["created"]
    assert client.get("/api/tasks", headers=headers).json()[0]["source_id"]
    assert client.get("/api/reminders", headers=headers).json()[0]["status"] == "SCHEDULED"


def test_requirement_event_and_recurring_task_detection():
    headers = auth_headers()
    req = client.post("/api/share/analyze", json={"text": "Bring the printed report and college ID."}, headers=headers).json()
    event = client.post("/api/share/analyze", json={"text": "Meeting tomorrow at 3 PM."}, headers=headers).json()
    recurring = client.post("/api/share/analyze", json={"text": "Every Sunday evening work on the project."}, headers=headers).json()

    assert req["intent"] == "REQUIREMENT"
    assert req["requirements"] == ["printed report", "college ID"]
    assert event["intent"] == "EVENT"
    assert event["start_at"] is not None
    assert recurring["intent"] == "RECURRING_TASK"
    assert recurring["recurrence"] == "WEEKLY:SUNDAY"


def test_dependent_reminder_does_not_invent_independent_date():
    headers = auth_headers()
    analyzed = client.post(
        "/api/share/analyze",
        json={"text": "Remind me three days before the project submission."},
        headers=headers,
    ).json()

    assert analyzed["due_at"] is None
    assert analyzed["recurrence"].startswith("DEPENDENT:project submission")
    assert analyzed["ambiguities"]


def test_duplicate_and_conflict_detection():
    headers = auth_headers()
    first = client.post("/api/share/analyze", json={"text": "Submit final report Friday at 5 PM."}, headers=headers).json()
    client.post("/api/actions/confirm", json={"candidate_id": first["id"]}, headers=headers)

    duplicate = client.post("/api/share/analyze", json={"text": "Project final report Friday before 5 PM."}, headers=headers).json()
    conflict = client.post("/api/share/analyze", json={"text": "Submit final report Monday at 5 PM."}, headers=headers).json()

    assert duplicate["duplicate_candidates"]
    assert conflict["conflict_ids"]
    assert client.get("/api/conflicts", headers=headers).json()


def test_temporal_edge_cases():
    now = datetime(2026, 8, 20, 10, 0)
    assert understand_time("Friday at 5", now).due_at == datetime(2026, 8, 21, 5, 0)
    assert understand_time("this Friday", now).due_at == datetime(2026, 8, 21, 0, 0)
    assert understand_time("next Friday", now).due_at == datetime(2026, 8, 28, 0, 0)
    assert understand_time("in 2 days", now).due_at == datetime(2026, 8, 22, 0, 0)
    assert understand_time("every second Monday", now).recurrence == "EVERY_SECOND_MONDAY"
    assert understand_time("tomorrow at 8", now).ambiguities


def test_reminder_schedule_persists_across_new_database_session():
    headers = auth_headers()
    analyzed = client.post("/api/share/analyze", json={"text": "Submit project report Friday at 5 PM."}, headers=headers).json()
    confirmed = client.post("/api/actions/confirm", json={"candidate_id": analyzed["id"]}, headers=headers).json()
    reminder_id = confirmed["reminder_id"]

    db = SessionLocal()
    try:
        reminder = db.get(Reminder, reminder_id)
        assert reminder is not None
        assert reminder.status == "SCHEDULED"
    finally:
        db.close()

