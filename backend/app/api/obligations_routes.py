from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.dependencies import current_user
from app.models.core import User, Obligation, Requirement
from pydantic import BaseModel
from typing import List, Optional

router = APIRouter(prefix="/obligations", tags=["obligations"])

class RequirementCreate(BaseModel):
    title: str
    required: bool = True
    weight: float = 1.0

class ObligationCreate(BaseModel):
    title: str
    description: str
    type: str = "OTHER"
    deadline: Optional[str] = None
    requirements: List[RequirementCreate] = []

@router.get("/")
def list_obligations(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return db.query(Obligation).filter(Obligation.owner_id == user.id).all()

@router.post("/")
def create_obligation(payload: ObligationCreate, db: Session = Depends(get_db), user: User = Depends(current_user)):
    import dateutil.parser
    deadline = dateutil.parser.parse(payload.deadline) if payload.deadline else None
    
    ob = Obligation(
        owner_id=user.id,
        title=payload.title,
        description=payload.description,
        type=payload.type,
        deadline=deadline
    )
    db.add(ob)
    db.flush()
    
    for req in payload.requirements:
        r = Requirement(
            owner_id=user.id,
            obligation_id=ob.id,
            title=req.title,
            required=req.required,
            weight=req.weight
        )
        db.add(r)
        
    db.commit()
    return ob

@router.get("/{ob_id}")
def get_obligation(ob_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    ob = db.query(Obligation).filter(Obligation.id == ob_id, Obligation.owner_id == user.id).first()
    if not ob:
        raise HTTPException(404, "Not found")
    
    reqs = db.query(Requirement).filter(Requirement.obligation_id == ob.id).all()
    
    from app.intelligence.readiness_engine import calculate_obligation_readiness
    readiness = calculate_obligation_readiness(db, ob.id)
    
    return {
        "obligation": ob,
        "requirements": reqs,
        "readiness": readiness
    }
