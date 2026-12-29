from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.dependencies import current_user
from app.models import Asset, Document, Expense, Task, Warranty, User
from app.database.session import get_db


router = APIRouter()


@router.get("/timeline")
def get_timeline(
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
    limit: int = Query(50),
):
    events = []
    
    # Documents
    documents = db.query(Document).filter(
        Document.owner_id == user.id
    ).order_by(Document.created_at.desc()).limit(limit).all()
    
    for doc in documents:
        events.append({
            "type": "DOCUMENT",
            "date": doc.created_at,
            "title": doc.title,
            "category": doc.category,
            "source": "Uploaded",
            "id": doc.id,
        })
    
    # Expenses
    expenses = db.query(Expense).filter(
        Expense.owner_id == user.id
    ).order_by(Expense.transaction_date.desc()).limit(limit).all()
    
    for exp in expenses:
        events.append({
            "type": "EXPENSE",
            "date": exp.transaction_date or exp.created_at,
            "title": f"{exp.merchant or 'Expense'} - {exp.amount} {exp.currency}",
            "category": exp.category,
            "source": "Extracted",
            "id": exp.id,
        })
    
    # Tasks/Obligations
    tasks = db.query(Task).filter(
        Task.owner_id == user.id
    ).order_by(Task.created_at.desc()).limit(limit).all()
    
    for task in tasks:
        events.append({
            "type": "TASK",
            "date": task.created_at,
            "title": task.title,
            "due_date": task.due_at,
            "source": "Created",
            "id": task.id,
        })
    
    # Warranties
    warranties = db.query(Warranty).join(
        Asset, Asset.id == Warranty.asset_id
    ).filter(
        Asset.owner_id == user.id
    ).order_by(Warranty.start_date.desc()).limit(limit).all()
    
    for warranty in warranties:
        events.append({
            "type": "WARRANTY",
            "date": warranty.start_date or warranty.created_at,
            "title": f"{warranty.provider or 'Warranty'} - {asset.name if (asset := db.get(Asset, warranty.asset_id)) else 'Asset'}",
            "expiry": warranty.end_date,
            "source": "Registered",
            "id": warranty.id,
        })
    
    # Sort by date
    events.sort(key=lambda x: x["date"] if x["date"] else datetime.min, reverse=True)
    
    return events[:limit]


@router.get("/upcoming")
def get_upcoming(
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
    days: int = Query(30),
):
    now = datetime.utcnow()
    future = now + timedelta(days=days)
    
    upcoming = []
    
    # Tasks with due dates
    tasks = db.query(Task).filter(
        Task.owner_id == user.id,
        Task.due_at >= now,
        Task.due_at <= future,
        Task.status.in_(["PENDING", "IN_PROGRESS"])
    ).order_by(Task.due_at).all()
    
    for task in tasks:
        upcoming.append({
            "type": "TASK",
            "title": task.title,
            "due_at": task.due_at,
            "priority": task.priority,
            "id": task.id,
        })
    
    # Warranties expiring soon
    warranties = db.query(Warranty).filter(
        Warranty.owner_id == user.id,
        Warranty.end_date >= now,
        Warranty.end_date <= future,
        Warranty.status.in_(["ACTIVE", "NOT_STARTED"])
    ).order_by(Warranty.end_date).all()
    
    for warranty in warranties:
        upcoming.append({
            "type": "WARRANTY_EXPIRY",
            "title": f"{warranty.provider} warranty expires",
            "due_at": warranty.end_date,
            "id": warranty.id,
        })
    
    upcoming.sort(key=lambda x: x["due_at"])
    
    return {"upcoming": upcoming}


@router.get("/attention")
def get_attention(
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    now = datetime.utcnow()
    overdue = []
    
    # Overdue tasks
    tasks = db.query(Task).filter(
        Task.owner_id == user.id,
        Task.due_at < now,
        Task.status.in_(["PENDING", "IN_PROGRESS"])
    ).order_by(Task.due_at).all()
    
    for task in tasks:
        overdue.append({
            "type": "OVERDUE_TASK",
            "title": task.title,
            "due_at": task.due_at,
            "priority": task.priority,
            "id": task.id,
        })
    
    # Expired warranties
    warranties = db.query(Warranty).filter(
        Warranty.owner_id == user.id,
        Warranty.end_date < now,
        Warranty.status == "ACTIVE"
    ).order_by(Warranty.end_date).all()
    
    for warranty in warranties:
        overdue.append({
            "type": "EXPIRED_WARRANTY",
            "title": f"{warranty.provider} warranty expired",
            "expiry_date": warranty.end_date,
            "id": warranty.id,
        })
    
    return {"attention": overdue}
