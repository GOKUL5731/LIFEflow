from sqlalchemy.orm import Session
from typing import Dict, Any
from app.models.core import Obligation, EvidenceMatch

def verify_completion(db: Session, obligation_id: str) -> Dict[str, Any]:
    """
    Determines if an obligation is complete based on matched evidence.
    Returns the new status and confidence, and whether it needs user confirmation.
    """
    obligation = db.get(Obligation, obligation_id)
    if not obligation:
        raise ValueError("Obligation not found")
        
    matches = db.query(EvidenceMatch).filter(
        EvidenceMatch.obligation_id == obligation.id,
        EvidenceMatch.status != "REJECTED"
    ).all()
    
    if not matches:
        return {
            "status": "PENDING",
            "completion_confidence": 0.0,
            "explanation": "No evidence matches found."
        }
        
    max_confidence = max([m.confidence for m in matches])
    
    if max_confidence >= 0.90:
        return {
            "status": "COMPLETED",
            "completion_confidence": max_confidence,
            "explanation": "Strong evidence found.",
            "requires_confirmation": False
        }
    elif max_confidence >= 0.60:
        return {
            "status": "UNCERTAIN",
            "completion_confidence": max_confidence,
            "explanation": "Possible evidence found, but requires user confirmation.",
            "requires_confirmation": True
        }
    else:
        return {
            "status": "PENDING",
            "completion_confidence": max_confidence,
            "explanation": "Evidence confidence is too low to affect status.",
            "requires_confirmation": False
        }
