from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.dependencies import current_user
from app.models.core import User, Workflow, WorkflowStep, WorkflowEvidence, Evidence
from app.intelligence.readiness_engine import calculate_workflow_readiness
from pydantic import BaseModel
from typing import List, Optional

router = APIRouter(prefix="/workflows", tags=["workflows"])


class StepCreate(BaseModel):
    title: str
    order: int = 0
    required: bool = True
    weight: float = 1.0
    dependency_ids: List[str] = []


class WorkflowCreate(BaseModel):
    name: str
    description: Optional[str] = None
    deadline: Optional[str] = None
    priority: str = "NORMAL"
    steps: List[StepCreate] = []


@router.get("/")
def list_workflows(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return db.query(Workflow).filter(Workflow.owner_id == user.id).order_by(Workflow.created_at.desc()).all()


@router.post("/")
def create_workflow(payload: WorkflowCreate, db: Session = Depends(get_db), user: User = Depends(current_user)):
    import dateutil.parser
    deadline = dateutil.parser.parse(payload.deadline) if payload.deadline else None

    wf = Workflow(
        owner_id=user.id,
        name=payload.name,
        description=payload.description,
        deadline=deadline,
        priority=payload.priority,
    )
    db.add(wf)
    db.flush()

    for step in payload.steps:
        s = WorkflowStep(
            workflow_id=wf.id,
            title=step.title,
            order=step.order,
            required=step.required,
            weight=step.weight,
            dependency_ids_json=step.dependency_ids,
        )
        db.add(s)

    db.commit()
    return wf


@router.get("/{wf_id}")
def get_workflow(wf_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    wf = db.query(Workflow).filter(Workflow.id == wf_id, Workflow.owner_id == user.id).first()
    if not wf:
        raise HTTPException(404, "Workflow not found")

    steps = db.query(WorkflowStep).filter(WorkflowStep.workflow_id == wf_id).order_by(WorkflowStep.order).all()
    readiness = calculate_workflow_readiness(db, wf_id)

    return {
        "workflow": wf,
        "steps": steps,
        "readiness": readiness,
    }


@router.patch("/{wf_id}")
def update_workflow(wf_id: str, payload: dict, db: Session = Depends(get_db), user: User = Depends(current_user)):
    wf = db.query(Workflow).filter(Workflow.id == wf_id, Workflow.owner_id == user.id).first()
    if not wf:
        raise HTTPException(404, "Workflow not found")

    for key in ("name", "description", "status", "priority"):
        if key in payload:
            setattr(wf, key, payload[key])

    db.commit()
    return wf


@router.patch("/steps/{step_id}")
def update_step(step_id: str, payload: dict, db: Session = Depends(get_db), user: User = Depends(current_user)):
    step = db.get(WorkflowStep, step_id)
    if not step:
        raise HTTPException(404, "Step not found")

    # Check ownership via workflow
    wf = db.get(Workflow, step.workflow_id)
    if not wf or wf.owner_id != user.id:
        raise HTTPException(403, "Forbidden")

    # Check for blocked dependencies
    if payload.get("status") == "COMPLETED" and step.dependency_ids_json:
        for dep_id in step.dependency_ids_json:
            dep = db.get(WorkflowStep, dep_id)
            if dep and dep.status != "COMPLETED":
                # Allow explicit user override, but warn
                pass

    for key in ("title", "status", "weight", "required"):
        if key in payload:
            setattr(step, key, payload[key])

    db.commit()
    return step


@router.get("/{wf_id}/readiness")
def workflow_readiness(wf_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    wf = db.query(Workflow).filter(Workflow.id == wf_id, Workflow.owner_id == user.id).first()
    if not wf:
        raise HTTPException(404, "Workflow not found")

    return calculate_workflow_readiness(db, wf_id)
