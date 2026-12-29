import re
from datetime import timedelta
from difflib import SequenceMatcher

from sqlalchemy.orm import Session

from app.common.enums import SourceType, TaskStatus
from app.models import (
    ActionCandidate,
    AuditLog,
    Conflict,
    Event,
    Obligation,
    Relationship,
    Reminder,
    Requirement,
    Source,
    Task,
    User,
)
from app.storage.filesystem import sha256_bytes
from app.temporal.service import understand_time


ACTION_WORDS = {"submit", "finish", "complete", "pay", "upload", "call", "renew", "study", "work", "review", "print"}
REQUIREMENT_WORDS = {"bring", "carry", "need", "required", "requirements"}
EVENT_WORDS = {"meeting", "appointment", "interview", "class", "session"}
PURCHASE_WORDS = {"invoice", "receipt", "purchase", "paid"}
PAYMENT_WORDS = {"payment", "upi", "paid"}


def analyze_to_candidate(db: Session, user: User, text: str, source_type: str = SourceType.SHARE) -> ActionCandidate:
    source = Source(
        owner_id=user.id,
        source_type=source_type,
        original_name="shared-text",
        content_hash=sha256_bytes(text.encode("utf-8")),
        metadata_json={"content_reference": text[:240], "authority": "personal_note"},
    )
    db.add(source)
    db.flush()

    temporal = understand_time(text, timezone=user.timezone)
    intent, intent_confidence = detect_intent(text, temporal.recurrence)
    requirements, requirement_confidence = extract_requirements(text)
    title = extract_title(text, intent)
    priority = suggest_priority(text, temporal.due_at)
    entities = extract_entities(text)

    duplicate_candidates = find_duplicates(db, user, title, temporal.due_at)
    conflicts = find_conflicts(db, user, title, temporal.due_at, source.id)
    candidate = ActionCandidate(
        owner_id=user.id,
        intent=intent,
        title=title,
        description=text,
        due_at=temporal.due_at,
        start_at=temporal.due_at if intent == "EVENT" else None,
        recurrence=temporal.recurrence,
        priority=priority,
        requirements_json=requirements,
        entities_json=entities,
        source_id=source.id,
        confidence=min(0.97, (intent_confidence + max(temporal.confidence.values()) + requirement_confidence) / 3),
        confidence_json={
            "intent_confidence": intent_confidence,
            "date_confidence": temporal.confidence["date"],
            "time_confidence": temporal.confidence["time"],
            "requirements_confidence": requirement_confidence,
        },
        ambiguities_json=temporal.ambiguities,
        duplicate_candidates_json=duplicate_candidates,
        conflict_ids_json=[conflict.id for conflict in conflicts],
    )
    if temporal.dependency:
        candidate.ambiguities_json = candidate.ambiguities_json + [f"Reminder dependency: {temporal.dependency['target']} ({temporal.dependency['offset_days']} days)."]
        candidate.recurrence = candidate.recurrence or f"DEPENDENT:{temporal.dependency['target']}:{temporal.dependency['offset_days']}"
    db.add(candidate)
    db.add(AuditLog(owner_id=user.id, action="ACTION_CANDIDATE_CREATED", object_type="ActionCandidate", object_id=candidate.id, source_id=source.id, new_value_json={"intent": intent, "title": title}))
    db.commit()
    db.refresh(candidate)
    return candidate


def confirm_candidate(db: Session, user: User, candidate: ActionCandidate, create_reminder: bool = True) -> dict:
    if candidate.owner_id != user.id:
        raise ValueError("Action candidate was not found.")
    if candidate.status != "PENDING":
        raise ValueError("Action candidate has already been handled.")

    created: dict = {"candidate_id": candidate.id, "created": []}
    obligation = Obligation(owner_id=user.id, title=candidate.title, description=candidate.title, deadline=candidate.due_at, status=TaskStatus.PENDING, priority=candidate.priority, source_id=candidate.source_id)
    db.add(obligation)
    db.flush()

    task: Task | None = None
    event: Event | None = None
    if candidate.intent in {"TASK", "REMINDER", "DEADLINE", "REQUIREMENT", "RECURRING_TASK"}:
        task = Task(
            owner_id=user.id,
            title=candidate.title,
            description=candidate.description,
            due_at=candidate.due_at,
            recurrence=candidate.recurrence,
            priority=candidate.priority,
            source_id=candidate.source_id,
            obligation_id=obligation.id,
            confidence=candidate.confidence,
        )
        db.add(task)
        db.flush()
        created["task_id"] = task.id
        created["created"].append("task")
    elif candidate.intent == "EVENT":
        event = Event(owner_id=user.id, title=candidate.title, description=candidate.description, starts_at=candidate.start_at, source_id=candidate.source_id, confidence=candidate.confidence)
        db.add(event)
        db.flush()
        created["event_id"] = event.id
        created["created"].append("event")

    for requirement in candidate.requirements_json:
        db.add(Requirement(owner_id=user.id, text=requirement, task_id=task.id if task else None, event_id=event.id if event else None, source_id=candidate.source_id, confidence=candidate.confidence_json.get("requirements_confidence", 0.0)))

    if create_reminder and (task or event):
        reminder_time = candidate.due_at
        offset_days = None
        dependency_id = None
        dependency_type = None
        if candidate.recurrence and candidate.recurrence.startswith("DEPENDENT:"):
            dependency_type = "UNRESOLVED_ACTION"
            dependency_id = candidate.recurrence
        if reminder_time and candidate.priority in {"HIGH", "CRITICAL"}:
            reminder_time = reminder_time - timedelta(days=1)
            offset_days = -1
        if reminder_time:
            reminder = Reminder(
                owner_id=user.id,
                task_id=task.id if task else None,
                event_id=event.id if event else None,
                remind_at=reminder_time,
                recurrence=candidate.recurrence,
                dependency_type=dependency_type,
                dependency_id=dependency_id,
                offset_days=offset_days,
            )
            db.add(reminder)
            db.flush()
            created["reminder_id"] = reminder.id
            created["created"].append("reminder")

    candidate.status = "CONFIRMED"
    if task:
        db.add(Relationship(owner_id=user.id, from_type="Source", from_id=candidate.source_id, to_type="Task", to_id=task.id, relationship_type="CREATED_TASK", confidence=candidate.confidence, source_id=candidate.source_id))
    db.add(AuditLog(owner_id=user.id, action="ACTION_CANDIDATE_CONFIRMED", object_type="ActionCandidate", object_id=candidate.id, source_id=candidate.source_id, new_value_json=created))
    db.commit()
    return created


def reject_candidate(db: Session, user: User, candidate: ActionCandidate, reason: str = "") -> ActionCandidate:
    if candidate.owner_id != user.id:
        raise ValueError("Action candidate was not found.")
    candidate.status = "REJECTED"
    db.add(AuditLog(owner_id=user.id, action="ACTION_CANDIDATE_REJECTED", object_type="ActionCandidate", object_id=candidate.id, source_id=candidate.source_id, new_value_json={"reason": reason}))
    db.commit()
    db.refresh(candidate)
    return candidate


def detect_intent(text: str, recurrence: str | None) -> tuple[str, float]:
    lowered = text.lower()
    words = set(re.findall(r"[a-z]+", lowered))
    if recurrence:
        return "RECURRING_TASK", 0.92
    if words & EVENT_WORDS:
        return "EVENT", 0.88
    if words & REQUIREMENT_WORDS and not words & ACTION_WORDS:
        return "REQUIREMENT", 0.86
    if "deadline" in words or "due" in words or "expires" in words:
        return "DEADLINE", 0.84
    if "remind" in words:
        return "REMINDER", 0.9
    if words & PURCHASE_WORDS:
        return "PURCHASE", 0.78
    if words & PAYMENT_WORDS:
        return "PAYMENT", 0.76
    if "document" in words or "certificate" in words:
        return "DOCUMENT", 0.72
    if words & ACTION_WORDS:
        return "TASK", 0.88
    if text.strip():
        return "INFORMATION", 0.55
    return "UNKNOWN", 0.1


def extract_requirements(text: str) -> tuple[list[str], float]:
    lowered = text.lower()
    match = re.search(r"\b(?:bring|carry|need|required) (.+?)(?:\.|$)", lowered)
    if not match:
        return [], 0.0
    fragment = re.sub(r"\band\b", ",", match.group(1))
    items = [clean_requirement(part) for part in fragment.split(",")]
    requirements = [item for item in items if item]
    return requirements, 0.88 if requirements else 0.0


def clean_requirement(value: str) -> str:
    value = re.sub(r"\b(your|the|a|an)\b", "", value, flags=re.I).strip(" .")
    return " ".join("ID" if word.lower() == "id" else word for word in value.split())


def extract_title(text: str, intent: str) -> str:
    lowered = text.strip()
    title = re.sub(r"\b(remind me to|remind me|please|bro,?)\b", "", lowered, flags=re.I)
    title = re.sub(r"\b(on|this|next)?\s*(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b.*", "", title, flags=re.I)
    title = re.sub(r"\b(today|tomorrow|yesterday|at|before|by|in)\b.*", "", title, flags=re.I)
    title = title.strip(" .")
    if intent == "EVENT" and not title.lower().startswith("meeting"):
        return title or text[:80]
    return title[:120] or text[:80] or "Untitled action"


def suggest_priority(text: str, due_at) -> str:
    lowered = text.lower()
    if "urgent" in lowered or "asap" in lowered or "critical" in lowered:
        return "CRITICAL"
    if "today" in lowered or "before" in lowered:
        return "HIGH"
    if due_at:
        return "MEDIUM"
    return "LOW"


def extract_entities(text: str) -> list[str]:
    entities = re.findall(r"\b[A-Z][A-Za-z0-9-]{2,}\b", text)
    return sorted(set(entities))


def find_duplicates(db: Session, user: User, title: str, due_at) -> list[dict]:
    duplicates = []
    tasks = db.query(Task).filter(Task.owner_id == user.id, Task.status != TaskStatus.CANCELLED).all()
    for task in tasks:
        similarity = SequenceMatcher(None, task.title.lower(), title.lower()).ratio()
        same_day = bool(due_at and task.due_at and task.due_at.date() == due_at.date())
        if similarity >= 0.55 or (same_day and overlap_count(task.title, title) >= 2):
            duplicates.append({"id": task.id, "title": task.title, "due_at": task.due_at.isoformat() if task.due_at else None, "similarity": round(similarity, 2)})
    return duplicates


def find_conflicts(db: Session, user: User, title: str, due_at, source_id: str) -> list[Conflict]:
    if due_at is None:
        return []
    conflicts = []
    tasks = db.query(Task).filter(Task.owner_id == user.id, Task.due_at.isnot(None), Task.status != TaskStatus.CANCELLED).all()
    for task in tasks:
        if overlap_count(task.title, title) >= 2 and task.due_at and task.due_at.date() != due_at.date():
            conflict = Conflict(
                owner_id=user.id,
                conflict_type="DEADLINE_CONFLICT",
                object_type="Task",
                object_id=task.id,
                existing_value=task.due_at.isoformat(),
                new_value=due_at.isoformat(),
                source_id=source_id,
                severity="HIGH",
            )
            db.add(conflict)
            db.flush()
            conflicts.append(conflict)
    return conflicts


def overlap_count(left: str, right: str) -> int:
    skip = {"the", "a", "an", "to", "on", "at", "before", "by", "me", "remind"}
    return len((set(left.lower().split()) - skip) & (set(right.lower().split()) - skip))
