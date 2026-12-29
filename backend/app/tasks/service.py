from datetime import datetime

from sqlalchemy.orm import Session

from app.common.enums import TaskStatus
from app.models import LifecycleEvent, Obligation, Reminder, Source, Task, User


VALID_TRANSITIONS = {
    TaskStatus.PENDING: {TaskStatus.IN_PROGRESS, TaskStatus.BLOCKED, TaskStatus.PARTIAL, TaskStatus.COMPLETED, TaskStatus.EXPIRED, TaskStatus.CANCELLED},
    TaskStatus.IN_PROGRESS: {TaskStatus.BLOCKED, TaskStatus.PARTIAL, TaskStatus.COMPLETED, TaskStatus.CANCELLED},
    TaskStatus.BLOCKED: {TaskStatus.IN_PROGRESS, TaskStatus.CANCELLED},
    TaskStatus.PARTIAL: {TaskStatus.IN_PROGRESS, TaskStatus.COMPLETED, TaskStatus.BLOCKED, TaskStatus.CANCELLED},
    TaskStatus.COMPLETED: set(),
    TaskStatus.EXPIRED: set(),
    TaskStatus.CANCELLED: set(),
}


def create_task(
    db: Session,
    user: User,
    title: str,
    description: str = "",
    due_at: datetime | None = None,
    source: Source | None = None,
    confidence: float = 1.0,
) -> Task:
    obligation = Obligation(owner_id=user.id, description=title, deadline=due_at, source_id=source.id if source else None)
    db.add(obligation)
    db.flush()
    task = Task(
        owner_id=user.id,
        title=title,
        description=description,
        due_at=due_at,
        source_id=source.id if source else None,
        obligation_id=obligation.id,
        confidence=confidence,
    )
    db.add(task)
    if due_at:
        db.add(Reminder(owner_id=user.id, task_id=task.id, remind_at=due_at))
    db.commit()
    db.refresh(task)
    return task


def transition_task(db: Session, user: User, task: Task, status: TaskStatus, reason: str) -> Task:
    current = TaskStatus(task.status)
    if status not in VALID_TRANSITIONS[current]:
        raise ValueError(f"Invalid transition from {current} to {status}")
    db.add(LifecycleEvent(owner_id=user.id, object_type="Task", object_id=task.id, from_state=current, to_state=status, reason=reason))
    task.status = status
    if task.obligation_id:
        obligation = db.get(Obligation, task.obligation_id)
        if obligation:
            obligation.status = status
            obligation.completion_confidence = 1.0 if status == TaskStatus.COMPLETED else obligation.completion_confidence
    db.commit()
    db.refresh(task)
    return task

