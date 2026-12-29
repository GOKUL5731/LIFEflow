from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy.orm import Session

from app.common.enums import WarrantyStatus
from app.models import Reminder, User, Warranty


def create_warranty_reminder(
    db: Session,
    user: User,
    warranty: Warranty,
    days_before: int = 30,
) -> Optional[Reminder]:
    """
    Create a reminder for warranty expiry.
    
    If a reminder already exists for this warranty with similar timing,
    returns the existing reminder instead of creating a duplicate.
    """
    if not warranty.end_date:
        return None
    
    # Calculate reminder date
    remind_at = warranty.end_date - timedelta(days=days_before)
    
    # Check if similar reminder already exists
    existing = db.query(Reminder).filter(
        Reminder.owner_id == user.id,
        Reminder.dependency_type == "WARRANTY_EXPIRY",
        Reminder.dependency_id == warranty.id,
        Reminder.remind_at == remind_at
    ).first()
    
    if existing:
        return existing
    
    # Create new reminder
    reminder = Reminder(
        owner_id=user.id,
        remind_at=remind_at,
        dependency_type="WARRANTY_EXPIRY",
        dependency_id=warranty.id,
        offset_days=-days_before,
        status="SCHEDULED",
    )
    
    db.add(reminder)
    db.commit()
    db.refresh(reminder)
    
    return reminder


def update_warranty_reminders(db: Session, warranty: Warranty, new_end_date: datetime) -> None:
    """
    Update all reminders for a warranty when the end date changes.
    """
    # Get existing reminders
    reminders = db.query(Reminder).filter(
        Reminder.dependency_type == "WARRANTY_EXPIRY",
        Reminder.dependency_id == warranty.id,
        Reminder.status == "SCHEDULED"
    ).all()
    
    for reminder in reminders:
        # Calculate new reminder time based on offset
        if reminder.offset_days:
            reminder.remind_at = new_end_date + timedelta(days=reminder.offset_days)
        else:
            # Default to 30 days before
            reminder.remind_at = new_end_date - timedelta(days=30)
    
    db.commit()


def update_warranty_status_based_on_date(db: Session) -> None:
    """
    Update warranty statuses based on current date.
    
    This should be called periodically (e.g., daily).
    """
    from app.models import Asset
    
    now = datetime.utcnow()
    
    # Get all active warranties with their assets
    warranties = db.query(Warranty).join(Asset).filter(
        Warranty.status.in_([WarrantyStatus.ACTIVE.value, WarrantyStatus.NOT_STARTED.value])
    ).all()
    
    for warranty in warranties:
        if not warranty.end_date:
            continue
        
        # Calculate days until expiry
        days_until_expiry = (warranty.end_date - now).days
        
        if days_until_expiry <= 0:
            # Expired
            warranty.status = WarrantyStatus.EXPIRED.value
        elif days_until_expiry <= 30:
            # Expiring soon
            warranty.status = WarrantyStatus.EXPIRING_SOON.value
            
            # Ensure reminder exists
            if warranty.asset_id:
                from app.models import Asset
                asset = db.get(Asset, warranty.asset_id)
                if asset:
                    user = db.get(User, asset.owner_id)
                    if user:
                        create_warranty_reminder(db, user, warranty, days_before=30)
        elif warranty.status == WarrantyStatus.NOT_STARTED.value:
            # Should be active now
            warranty.status = WarrantyStatus.ACTIVE.value
    
    db.commit()


def create_bill_reminder(
    db: Session,
    user: User,
    bill_id: str,
    due_date: datetime,
    days_before: int = 3,
) -> Reminder:
    """
    Create a reminder for bill due date.
    """
    remind_at = due_date - timedelta(days=days_before)
    
    reminder = Reminder(
        owner_id=user.id,
        remind_at=remind_at,
        dependency_type="BILL_DUE",
        dependency_id=bill_id,
        offset_days=-days_before,
        status="SCHEDULED",
    )
    
    db.add(reminder)
    db.commit()
    db.refresh(reminder)
    
    return reminder


def create_return_window_reminder(
    db: Session,
    user: User,
    return_window_id: str,
    return_end: datetime,
    days_before: int = 1,
) -> Reminder:
    """
    Create a reminder for return window closing.
    """
    remind_at = return_end - timedelta(days=days_before)
    
    reminder = Reminder(
        owner_id=user.id,
        remind_at=remind_at,
        dependency_type="RETURN_WINDOW",
        dependency_id=return_window_id,
        offset_days=-days_before,
        status="SCHEDULED",
    )
    
    db.add(reminder)
    db.commit()
    db.refresh(reminder)
    
    return reminder