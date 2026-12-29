from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.dependencies import current_user
from app.models.core import User, ProactiveInsight
from app.intelligence.proactive_engine import generate_proactive_insights, get_what_am_i_missing

router = APIRouter(prefix="/proactive", tags=["proactive"])

@router.get("/insights")
def get_insights(db: Session = Depends(get_db), user: User = Depends(current_user)):
    generate_proactive_insights(db, user.id) # trigger generation inline for demo
    
    insights = db.query(ProactiveInsight).filter(
        ProactiveInsight.owner_id == user.id,
        ProactiveInsight.dismissed_at == None
    ).order_by(ProactiveInsight.severity.desc()).all()
    
    return insights

@router.get("/what-am-i-missing")
def what_am_i_missing(db: Session = Depends(get_db), user: User = Depends(current_user)):
    """Get proactive intelligence about what the user is missing."""
    return get_what_am_i_missing(db, user.id)

@router.patch("/insights/{insight_id}/dismiss")
def dismiss_insight(insight_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    from datetime import datetime
    insight = db.query(ProactiveInsight).filter(ProactiveInsight.id == insight_id, ProactiveInsight.owner_id == user.id).first()
    if insight:
        insight.dismissed_at = datetime.utcnow()
        db.commit()
    return {"status": "success"}
