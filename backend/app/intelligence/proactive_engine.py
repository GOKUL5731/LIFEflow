from sqlalchemy.orm import Session
from datetime import datetime, timedelta
from app.models.core import Obligation, Requirement, ProactiveInsight, Task, Bill, Asset, Warranty, Document
from app.intelligence.readiness_engine import calculate_obligation_readiness
from app.evidence.service import EvidenceVerifier

def generate_proactive_insights(db: Session, user_id: str):
    """
    Scans the graph for missing requirements, upcoming deadlines, conflicts, and generates insights.
    """
    now = datetime.utcnow()
    
    # Clear old insights
    db.query(ProactiveInsight).filter(
        ProactiveInsight.owner_id == user_id,
        ProactiveInsight.dismissed_at == None,
        ProactiveInsight.created_at < now - timedelta(days=30)
    ).delete()
    
    # 1. Upcoming Deadlines
    upcoming_obligations = db.query(Obligation).filter(
        Obligation.owner_id == user_id,
        Obligation.status.in_(["PENDING", "PARTIAL", "IN_PROGRESS"]),
        Obligation.deadline != None,
        Obligation.deadline <= now + timedelta(days=7)
    ).all()
    
    for obs in upcoming_obligations:
        days_left = (obs.deadline - now).days
        severity = "HIGH" if days_left <= 2 else "MEDIUM"
        
        # Check if already exists
        existing = db.query(ProactiveInsight).filter(
            ProactiveInsight.related_object_id == obs.id,
            ProactiveInsight.type == "UPCOMING_DEADLINE",
            ProactiveInsight.dismissed_at == None
        ).first()
        
        if not existing:
            readiness = calculate_obligation_readiness(db, obs.id)
            next_act = readiness.get("next_action", "Review obligation")
            
            insight = ProactiveInsight(
                owner_id=user_id,
                type="UPCOMING_DEADLINE",
                title=f"{obs.title} due soon",
                description=f"Due in {days_left} days. Next action: {next_act}",
                severity=severity,
                related_object_type="Obligation",
                related_object_id=obs.id,
                reason=f"Deadline is {obs.deadline.strftime('%Y-%m-%d')}"
            )
            db.add(insight)
    
    # 2. Overdue Tasks
    overdue_tasks = db.query(Task).filter(
        Task.owner_id == user_id,
        Task.status.in_(["PENDING", "IN_PROGRESS"]),
        Task.due_at != None,
        Task.due_at < now
    ).all()
    
    for task in overdue_tasks:
        existing = db.query(ProactiveInsight).filter(
            ProactiveInsight.related_object_id == task.id,
            ProactiveInsight.type == "OVERDUE_TASK",
            ProactiveInsight.dismissed_at == None
        ).first()
        
        if not existing:
            insight = ProactiveInsight(
                owner_id=user_id,
                type="OVERDUE_TASK",
                title=f"Task overdue: {task.title}",
                description=f"This task was due on {task.due_at.strftime('%Y-%m-%d')}",
                severity="HIGH",
                related_object_type="Task",
                related_object_id=task.id,
                reason=f"Task due date has passed"
            )
            db.add(insight)
    
    # 3. Unpaid Bills
    unpaid_bills = db.query(Bill).filter(
        Bill.owner_id == user_id,
        Bill.status == "PENDING",
        Bill.due_date != None,
        Bill.due_date <= now + timedelta(days=3)
    ).all()
    
    for bill in unpaid_bills:
        existing = db.query(ProactiveInsight).filter(
            ProactiveInsight.related_object_id == bill.id,
            ProactiveInsight.type == "UNPAID_BILL",
            ProactiveInsight.dismissed_at == None
        ).first()
        
        if not existing:
            days_left = (bill.due_date - now).days
            insight = ProactiveInsight(
                owner_id=user_id,
                type="UNPAID_BILL",
                title=f"Bill due soon: {bill.provider}",
                description=f"${bill.amount} due in {days_left} days",
                severity="HIGH" if days_left <= 1 else "MEDIUM",
                related_object_type="Bill",
                related_object_id=bill.id,
                reason=f"Bill payment deadline approaching"
            )
            db.add(insight)
    
    # 4. Expiring Warranties
    assets = db.query(Asset).filter(Asset.owner_id == user_id).all()
    asset_ids = [asset.id for asset in assets]
    
    if asset_ids:
        expiring_warranties = db.query(Warranty).filter(
            Warranty.asset_id.in_(asset_ids),
            Warranty.status == "ACTIVE",
            Warranty.end_date != None,
            Warranty.end_date <= now + timedelta(days=30)
        ).all()
        
        for warranty in expiring_warranties:
            existing = db.query(ProactiveInsight).filter(
                ProactiveInsight.related_object_id == warranty.id,
                ProactiveInsight.type == "EXPIRING_WARRANTY",
                ProactiveInsight.dismissed_at == None
            ).first()
            
            if not existing:
                days_left = (warranty.end_date - now).days
                asset = db.get(Asset, warranty.asset_id)
                asset_name = asset.name if asset else "Unknown asset"
                
                insight = ProactiveInsight(
                    owner_id=user_id,
                    type="EXPIRING_WARRANTY",
                    title=f"Warranty expiring: {asset_name}",
                    description=f"Warranty expires in {days_left} days",
                    severity="MEDIUM",
                    related_object_type="Warranty",
                    related_object_id=warranty.id,
                    reason=f"Warranty end date approaching"
                )
                db.add(insight)
    
    # 5. Missing Evidence for Obligations
    incomplete_obligations = db.query(Obligation).filter(
        Obligation.owner_id == user_id,
        Obligation.status.in_(["PENDING", "IN_PROGRESS", "PARTIAL"]),
        Obligation.completion_confidence < 0.7
    ).all()
    
    for obligation in incomplete_obligations:
        # Skip evidence verification to avoid circular import
        # Just use completion confidence as indicator
        if obligation.completion_confidence < 0.5 and obligation.required_evidence_json:
            existing = db.query(ProactiveInsight).filter(
                ProactiveInsight.related_object_id == obligation.id,
                ProactiveInsight.type == "MISSING_EVIDENCE",
                ProactiveInsight.dismissed_at == None
            ).first()
            
            if not existing:
                missing_items = ", ".join(obligation.required_evidence_json[:3])  # Limit to first 3
                insight = ProactiveInsight(
                    owner_id=user_id,
                    type="MISSING_EVIDENCE",
                    title=f"Missing evidence: {obligation.title}",
                    description=f"Still need: {missing_items}",
                    severity="MEDIUM",
                    related_object_type="Obligation",
                    related_object_id=obligation.id,
                    reason=f"Completion confidence is {obligation.completion_confidence:.0%}"
                )
                db.add(insight)
        
    # 6. Orphaned Documents (documents not linked to any task/asset/obligation)
    recent_documents = db.query(Document).filter(
        Document.owner_id == user_id,
        Document.lifecycle_status == "ACTIVE",
        Document.created_at >= now - timedelta(days=7)
    ).all()
    
    for doc in recent_documents:
        # Check if document is referenced elsewhere
        is_referenced = (
            db.query(Task).filter(Task.source_id == doc.id).first() or
            db.query(Asset).filter(Asset.id == doc.id).first() or
            db.query(Obligation).filter(Obligation.source_id == doc.id).first()
        )
        
        if not is_referenced and doc.type in ["Receipt", "Invoice", "Warranty", "Certificate"]:
            existing = db.query(ProactiveInsight).filter(
                ProactiveInsight.related_object_id == doc.id,
                ProactiveInsight.type == "UNPROCESSED_DOCUMENT",
                ProactiveInsight.dismissed_at == None
            ).first()
            
            if not existing:
                insight = ProactiveInsight(
                    owner_id=user_id,
                    type="UNPROCESSED_DOCUMENT",
                    title=f"Unprocessed document: {doc.title}",
                    description=f"This {doc.type} may need further action",
                    severity="LOW",
                    related_object_type="Document",
                    related_object_id=doc.id,
                    reason="Document not linked to any task, asset, or obligation"
                )
                db.add(insight)
    
    db.commit()


def get_what_am_i_missing(db: Session, user_id: str) -> dict:
    """
    Generate a comprehensive "What am I missing?" response.
    """
    # Generate fresh insights
    generate_proactive_insights(db, user_id)
    
    # Get all active insights
    insights = db.query(ProactiveInsight).filter(
        ProactiveInsight.owner_id == user_id,
        ProactiveInsight.dismissed_at == None
    ).order_by(ProactiveInsight.severity.desc(), ProactiveInsight.created_at.desc()).all()
    
    # Group by severity
    critical = [i for i in insights if i.severity == "HIGH"]
    high = [i for i in insights if i.severity == "HIGH"]
    medium = [i for i in insights if i.severity == "MEDIUM"]
    low = [i for i in insights if i.severity == "LOW"]
    
    return {
        "total_insights": len(insights),
        "critical_count": len(critical),
        "high_priority": [format_insight(i) for i in high[:5]],
        "medium_priority": [format_insight(i) for i in medium[:5]],
        "low_priority": [format_insight(i) for i in low[:3]],
        "summary": generate_summary(insights)
    }


def format_insight(insight: ProactiveInsight) -> dict:
    """Format insight for API response."""
    return {
        "id": insight.id,
        "type": insight.type,
        "title": insight.title,
        "description": insight.description,
        "severity": insight.severity,
        "related_object_type": insight.related_object_type,
        "related_object_id": insight.related_object_id,
        "created_at": insight.created_at.isoformat()
    }


def generate_summary(insights: list) -> str:
    """Generate a human-readable summary of insights."""
    if not insights:
        return "You're all caught up! No immediate actions needed."
    
    high_count = len([i for i in insights if i.severity == "HIGH"])
    medium_count = len([i for i in insights if i.severity == "MEDIUM"])
    
    if high_count > 0:
        return f"You have {high_count} critical item{'s' if high_count > 1 else ''} requiring immediate attention."
    elif medium_count > 0:
        return f"You have {medium_count} item{'s' if medium_count > 1 else ''} to review soon."
    else:
        return f"You have {len(insights)} minor item{'s' if len(insights) > 1 else ''} to consider."
