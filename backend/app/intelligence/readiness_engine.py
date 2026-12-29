from sqlalchemy.orm import Session
from typing import Dict, Any, List
from app.models.core import Workflow, WorkflowStep, Requirement, Obligation

def calculate_workflow_readiness(db: Session, workflow_id: str) -> Dict[str, Any]:
    workflow = db.get(Workflow, workflow_id)
    if not workflow:
        return {}
        
    steps = db.query(WorkflowStep).filter(WorkflowStep.workflow_id == workflow_id).all()
    
    total_weight = sum([s.weight for s in steps if s.required])
    if total_weight == 0:
        return {"readiness_score": 100, "status": "COMPLETED"}
        
    completed_weight = sum([s.weight for s in steps if s.status == "COMPLETED" and s.required])
    
    score = (completed_weight / total_weight) * 100
    
    missing_steps = [s for s in steps if s.status == "PENDING" and s.required]
    
    return {
        "workflow_id": workflow_id,
        "readiness_score": round(score, 2),
        "missing_steps": [s.title for s in missing_steps],
        "next_action": missing_steps[0].title if missing_steps else None
    }

def calculate_obligation_readiness(db: Session, obligation_id: str) -> Dict[str, Any]:
    obligation = db.get(Obligation, obligation_id)
    if not obligation:
        return {}
        
    requirements = db.query(Requirement).filter(Requirement.obligation_id == obligation_id).all()
    
    if not requirements:
        return {
            "obligation_id": obligation_id,
            "readiness_score": 100 if obligation.status == "COMPLETED" else 0,
            "missing": []
        }
        
    total_weight = sum([r.weight for r in requirements if r.required])
    if total_weight == 0:
        return {"readiness_score": 100}
        
    completed_weight = sum([r.weight for r in requirements if r.status in ["FOUND", "VERIFIED"] and r.required])
    score = (completed_weight / total_weight) * 100
    
    missing_reqs = [r for r in requirements if r.status in ["MISSING", "PENDING"] and r.required]
    
    return {
        "obligation_id": obligation_id,
        "readiness_score": round(score, 2),
        "missing_requirements": [r.title for r in missing_reqs],
        "next_action": missing_reqs[0].title if missing_reqs else "Complete obligation"
    }
