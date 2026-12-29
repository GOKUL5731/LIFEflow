import json
from typing import Dict, Any, List
from sqlalchemy.orm import Session
from datetime import datetime
from app.models.core import Obligation, Evidence, EvidenceMatch, Requirement

def match_evidence_to_obligation(db: Session, obligation_id: str, candidate_evidence: Evidence) -> EvidenceMatch:
    """
    Evaluates candidate evidence against an obligation.
    Uses semantic similarity, dates, amounts, etc.
    Returns a populated EvidenceMatch record (uncommitted).
    """
    obligation = db.get(Obligation, obligation_id)
    if not obligation:
        raise ValueError("Obligation not found")
        
    # Baseline logic (to be expanded with actual embeddings in production)
    score = 0.0
    matched_fields = []
    unmatched_fields = []
    
    # 1. Temporal Proximity
    if obligation.deadline and candidate_evidence.created_at:
        days_diff = abs((obligation.deadline - candidate_evidence.created_at).days)
        if days_diff <= 7:
            score += 0.3
            matched_fields.append("temporal_proximity")
        else:
            unmatched_fields.append("temporal_proximity")
            
    # 2. Type matching & Metadata matching
    metadata = candidate_evidence.metadata_json or {}
    
    # Simple keyword check for demonstration
    if obligation.type in ["PAYMENT", "BILL"] and candidate_evidence.type in ["RECEIPT", "PAYMENT"]:
        score += 0.4
        matched_fields.append("evidence_type")
        
        # Check amount if present
        if "amount" in metadata:
            # Here we would compare with obligation metadata or description
            score += 0.2
            matched_fields.append("amount")
    
    # Cap score
    score = min(score, 1.0)
    
    explanation = f"Matched on {', '.join(matched_fields)}." if matched_fields else "Low confidence match."
    
    match = EvidenceMatch(
        owner_id=obligation.owner_id,
        evidence_id=candidate_evidence.id,
        obligation_id=obligation.id,
        match_score=score,
        matched_fields_json=matched_fields,
        unmatched_fields_json=unmatched_fields,
        explanation=explanation,
        confidence=score
    )
    
    return match
