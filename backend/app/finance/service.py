from datetime import datetime, timedelta
from difflib import SequenceMatcher
from typing import Optional

from sqlalchemy.orm import Session

from app.common.enums import (
    AssetCategory,
    ExpenseCategory,
    ExpenseType,
    WarrantyStatus,
)
from app.finance.receipt_processor import (
    ProductExtraction,
    ReceiptExtraction,
    calculate_confidence,
    extract_product_from_item,
    extract_receipt,
    infer_expense_category,
)
from app.models import (
    Asset,
    Bill,
    Expense,
    Relationship,
    Reminder,
    Repair,
    ReturnWindow,
    Source,
    Subscription,
    User,
    Warranty,
)


ASSET_KEYWORDS = {
    "laptop": "electronics",
    "phone": "electronics",
    "headphones": "electronics",
    "monitor": "electronics",
    "camera": "electronics",
    "tablet": "electronics",
}


def detect_duplicate_expense(
    db: Session,
    user: User,
    amount: float,
    merchant: Optional[str],
    transaction_date: Optional[datetime],
    payment_reference: Optional[str] = None,
) -> Optional[dict]:
    """
    Detect potential duplicate expenses.
    
    Returns a dict with duplicate info if found, None otherwise.
    """
    # Filter out duplicates if the field exists, otherwise get all expenses
    try:
        expenses = db.query(Expense).filter(
            Expense.owner_id == user.id,
            Expense.is_duplicate == False
        ).all()
    except AttributeError:
        # Field doesn't exist yet (not migrated)
        expenses = db.query(Expense).filter(Expense.owner_id == user.id).all()
    
    for expense in expenses:
        # Exact amount match
        if abs(expense.amount - amount) < 0.01:
            # Same merchant
            if merchant and expense.merchant and merchant.lower() == expense.merchant.lower():
                # Same date or within 3 days
                if transaction_date and expense.transaction_date:
                    date_diff = abs((transaction_date - expense.transaction_date).days)
                    if date_diff <= 3:
                        return {
                            "duplicate_id": expense.id,
                            "confidence": 0.95,
                            "reason": "Same amount, merchant, and close date",
                            "existing": {
                                "id": expense.id,
                                "amount": expense.amount,
                                "merchant": expense.merchant,
                                "date": expense.transaction_date.isoformat() if expense.transaction_date else None,
                            }
                        }
            
            # Same payment reference (strongest signal)
            if payment_reference and expense.payment_reference:
                if payment_reference.lower() == expense.payment_reference.lower():
                    return {
                        "duplicate_id": expense.id,
                        "confidence": 0.98,
                        "reason": "Same payment reference",
                        "existing": {
                            "id": expense.id,
                            "amount": expense.amount,
                            "payment_reference": expense.payment_reference,
                        }
                    }
    
    return None


def create_expense_from_receipt(
    db: Session,
    user: User,
    receipt: ReceiptExtraction,
    source: Optional[Source] = None,
    document_id: Optional[str] = None,
) -> tuple[Expense, Optional[dict]]:
    """
    Create an expense from receipt extraction with duplicate detection.
    
    Returns (expense, duplicate_info) where duplicate_info is None if no duplicate found.
    """
    # Check for duplicates
    duplicate_info = detect_duplicate_expense(
        db, user, receipt.total or 0.0, receipt.merchant, receipt.purchase_date, receipt.payment_reference
    )
    
    if duplicate_info and duplicate_info["confidence"] > 0.9:
        # Don't create expense, return duplicate info
        return None, duplicate_info
    
    # Infer category if not provided
    category = infer_expense_category(receipt, receipt.items)
    
    # Build expense with only basic fields (to work with both old and new schema)
    expense = Expense(
        owner_id=user.id,
        amount=receipt.total or 0.0,
        currency=receipt.currency,
        merchant=receipt.merchant,
        category=category,
        transaction_date=receipt.purchase_date,
        payment_method=receipt.payment_method,
        source_id=source.id if source else None,
        confidence=calculate_confidence(receipt),
    )
    
    # Try to set additional fields if they exist in the current schema
    try:
        if hasattr(expense, 'invoice_number'):
            expense.invoice_number = receipt.invoice_number
        if hasattr(expense, 'payment_reference'):
            expense.payment_reference = receipt.payment_reference
        if hasattr(expense, 'document_id'):
            expense.document_id = document_id
        if hasattr(expense, 'subtotal'):
            expense.subtotal = receipt.subtotal
        if hasattr(expense, 'tax'):
            expense.tax = receipt.tax
        if hasattr(expense, 'discount'):
            expense.discount = receipt.discount
        if hasattr(expense, 'items_json'):
            expense.items_json = receipt.items
        if hasattr(expense, 'expense_type'):
            expense.expense_type = ExpenseType.ONE_TIME.value
        if hasattr(expense, 'processing_method'):
            expense.processing_method = receipt.method
        if hasattr(expense, 'processing_version'):
            expense.processing_version = "v1.4"
    except AttributeError:
        pass  # Field doesn't exist, skip it
    
    db.add(expense)
    db.flush()
    
    # Create evidence graph relationships
    if source:
        db.add(
            Relationship(
                owner_id=user.id,
                from_type="Source",
                from_id=source.id,
                to_type="Expense",
                to_id=expense.id,
                relationship_type="CREATED_EXPENSE",
                confidence=expense.confidence,
                source_id=source.id,
            )
        )
    
    if document_id:
        db.add(
            Relationship(
                owner_id=user.id,
                from_type="Document",
                from_id=document_id,
                to_type="Expense",
                to_id=expense.id,
                relationship_type="DOCUMENT_FOR_EXPENSE",
                confidence=expense.confidence,
                source_id=source.id if source else None,
            )
        )
    
    db.commit()
    db.refresh(expense)
    
    return expense, None


def create_asset_from_receipt(
    db: Session,
    user: User,
    receipt: ReceiptExtraction,
    product: ProductExtraction,
    source: Optional[Source] = None,
    document_id: Optional[str] = None,
) -> Asset:
    """
    Create an asset from receipt/product extraction.
    """
    # Determine asset category
    category = product.category or infer_asset_category(receipt)
    
    # Build asset with only basic fields (to work with both old and new schema)
    asset = Asset(
        owner_id=user.id,
        name=product.product_name or receipt.merchant or "Unknown Asset",
        brand=product.brand,
        model=product.model,
        serial_number=product.serial_number,
        purchase_date=receipt.purchase_date,
        purchase_price=receipt.total,
        seller=receipt.merchant,
    )
    
    # Try to set additional fields if they exist in the current schema
    try:
        if hasattr(asset, 'source_id'):
            asset.source_id = source.id if source else None
        if hasattr(asset, 'category'):
            asset.category = category
        if hasattr(asset, 'product_name'):
            asset.product_name = product.product_name
        if hasattr(asset, 'document_id'):
            asset.document_id = document_id
        if hasattr(asset, 'confidence'):
            asset.confidence = product.confidence
        if hasattr(asset, 'processing_method'):
            asset.processing_method = "receipt-extraction-v1.4"
        if hasattr(asset, 'processing_version'):
            asset.processing_version = "v1.4"
    except AttributeError:
        pass  # Field doesn't exist, skip it
    
    db.add(asset)
    db.flush()
    
    # Create evidence graph relationships
    if source:
        db.add(
            Relationship(
                owner_id=user.id,
                from_type="Source",
                from_id=source.id,
                to_type="Asset",
                to_id=asset.id,
                relationship_type="CREATED_FROM",
                confidence=product.confidence,
                source_id=source.id,
            )
        )
    
    if document_id:
        db.add(
            Relationship(
                owner_id=user.id,
                from_type="Document",
                from_id=document_id,
                to_type="Asset",
                to_id=asset.id,
                relationship_type="DOCUMENT_FOR_ASSET",
                confidence=product.confidence,
                source_id=source.id if source else None,
            )
        )
    
    db.commit()
    db.refresh(asset)
    return asset


def infer_asset_category(receipt: ReceiptExtraction) -> str:
    """
    Infer asset category from receipt content.
    """
    merchant = (receipt.merchant or "").lower()
    items_text = " ".join([item.get("name", "") for item in receipt.items]).lower()
    combined = f"{merchant} {items_text}"
    
    category_keywords = {
        AssetCategory.LAPTOP: ["laptop", "notebook", "vivobook", "thinkpad", "macbook"],
        AssetCategory.PHONE: ["phone", "smartphone", "iphone", "galaxy", "oneplus"],
        AssetCategory.TABLET: ["tablet", "ipad", "tab"],
        AssetCategory.HEADPHONES: ["headphone", "earphone", "earbud", "speaker"],
        AssetCategory.CAMERA: ["camera", "dslr", "lens"],
        AssetCategory.MONITOR: ["monitor", "display"],
        AssetCategory.TV: ["tv", "television"],
        AssetCategory.APPLIANCE: ["refrigerator", "washing machine", "ac", "air conditioner"],
        AssetCategory.VEHICLE: ["car", "bike", "scooter", "vehicle"],
        AssetCategory.FURNITURE: ["sofa", "table", "chair", "bed", "furniture"],
    }
    
    for category, keywords in category_keywords.items():
        if any(keyword in combined for keyword in keywords):
            return category.value
    
    return AssetCategory.OTHER.value


def create_warranty_from_receipt(
    db: Session,
    asset: Asset,
    duration_months: int,
    provider: Optional[str] = None,
    source: Optional[Source] = None,
    document_id: Optional[str] = None,
    derived_from: Optional[str] = None,
) -> Warranty:
    """
    Create a warranty from receipt with duration.
    """
    start_date = asset.purchase_date or datetime.utcnow()
    end_date = start_date + timedelta(days=30 * duration_months)
    
    warranty = Warranty(
        asset_id=asset.id,
        provider=provider,
        start_date=start_date,
        end_date=end_date,
        duration=f"{duration_months} months",
        warranty_type="standard",
        source_id=source.id if source else None,
        document_id=document_id,
        derived_from=derived_from,
        status=WarrantyStatus.ACTIVE.value,
        confidence=0.7,
        processing_method="receipt-extraction-v1.4",
        processing_version="v1.4",
    )
    
    db.add(warranty)
    db.flush()
    
    # Create evidence graph relationships
    if source:
        db.add(
            Relationship(
                owner_id=asset.owner_id,
                from_type="Source",
                from_id=source.id,
                to_type="Warranty",
                to_id=warranty.id,
                relationship_type="CREATED_WARRANTY",
                confidence=warranty.confidence,
                source_id=source.id,
            )
        )
    
    if document_id:
        db.add(
            Relationship(
                owner_id=asset.owner_id,
                from_type="Document",
                from_id=document_id,
                to_type="Warranty",
                to_id=warranty.id,
                relationship_type="DOCUMENT_FOR_WARRANTY",
                confidence=warranty.confidence,
                source_id=source.id if source else None,
            )
        )
    
    # Link warranty to asset
    db.add(
        Relationship(
            owner_id=asset.owner_id,
            from_type="Asset",
            from_id=asset.id,
            to_type="Warranty",
            to_id=warranty.id,
            relationship_type="HAS_WARRANTY",
            confidence=warranty.confidence,
            source_id=source.id if source else None,
        )
    )
    
    db.commit()
    db.refresh(warranty)
    
    return warranty


def transition_warranty(
    db: Session,
    warranty: Warranty,
    new_status: WarrantyStatus,
    reason: str = "",
) -> Warranty:
    """
    Transition warranty status with valid state checking.
    """
    valid_transitions = {
        WarrantyStatus.NOT_STARTED: {
            WarrantyStatus.ACTIVE, WarrantyStatus.CANCELLED
        },
        WarrantyStatus.ACTIVE: {
            WarrantyStatus.EXPIRING_SOON, WarrantyStatus.EXPIRED,
            WarrantyStatus.CLAIM_IN_PROGRESS, WarrantyStatus.CANCELLED
        },
        WarrantyStatus.EXPIRING_SOON: {
            WarrantyStatus.EXPIRED, WarrantyStatus.CLAIM_IN_PROGRESS
        },
        WarrantyStatus.CLAIM_IN_PROGRESS: {
            WarrantyStatus.REPAIRED, WarrantyStatus.REPLACED, WarrantyStatus.EXPIRED
        },
        WarrantyStatus.REPAIRED: {WarrantyStatus.ACTIVE},  # Can resume if new warranty
        WarrantyStatus.REPLACED: {WarrantyStatus.ACTIVE},
        WarrantyStatus.EXPIRED: set(),
        WarrantyStatus.CANCELLED: set(),
    }
    
    current_status = WarrantyStatus(warranty.status)
    if new_status not in valid_transitions.get(current_status, set()):
        raise ValueError(f"Invalid warranty transition from {current_status} to {new_status}")
    
    warranty.status = new_status.value
    
    # Record in claim history if it's a claim-related transition
    if new_status in {WarrantyStatus.CLAIM_IN_PROGRESS, WarrantyStatus.REPAIRED, WarrantyStatus.REPLACED}:
        claim_history = warranty.claim_history_json or []
        claim_history.append({
            "status": new_status.value,
            "timestamp": datetime.utcnow().isoformat(),
            "reason": reason,
        })
        warranty.claim_history_json = claim_history
    
    # Cancel existing reminders if warranty is no longer active
    if new_status in {WarrantyStatus.EXPIRED, WarrantyStatus.CANCELLED, WarrantyStatus.REPLACED}:
        from app.models import Reminder
        reminders = db.query(Reminder).filter(
            Reminder.dependency_type == "WARRANTY_EXPIRY",
            Reminder.dependency_id == warranty.id,
            Reminder.status == "SCHEDULED"
        ).all()
        for reminder in reminders:
            reminder.status = "CANCELLED"
    
    db.commit()
    db.refresh(warranty)
    return warranty


def calculate_ownership_cost(db: Session, user: User, asset: Asset) -> dict:
    """
    Calculate total ownership cost for an asset.
    
    Includes purchase price, accessories, repairs, services, and linked expenses.
    Avoids double-counting by checking expense links.
    """
    costs = {
        "purchase_price": asset.purchase_price or 0.0,
        "accessories": 0.0,
        "repairs": 0.0,
        "services": 0.0,
        "other_expenses": 0.0,
        "refunds": 0.0,
        "total": 0.0,
        "breakdown": []
    }
    
    # Add purchase price
    if asset.purchase_price:
        costs["breakdown"].append({
            "type": "purchase",
            "description": f"Purchase of {asset.name}",
            "amount": asset.purchase_price,
            "date": asset.purchase_date.isoformat() if asset.purchase_date else None,
        })
    
    # Get linked repairs
    repairs = db.query(Repair).filter(Repair.asset_id == asset.id).all()
    processed_expense_ids = set()
    
    for repair in repairs:
        if repair.cost:
            if repair.service_type == "REPAIR":
                costs["repairs"] += repair.cost
                costs["breakdown"].append({
                    "type": "repair",
                    "description": repair.description or f"Repair by {repair.service_provider}",
                    "amount": repair.cost,
                    "date": repair.date.isoformat() if repair.date else None,
                })
            elif repair.service_type == "MAINTENANCE":
                costs["services"] += repair.cost
                costs["breakdown"].append({
                    "type": "maintenance",
                    "description": repair.description or f"Maintenance by {repair.service_provider}",
                    "amount": repair.cost,
                    "date": repair.date.isoformat() if repair.date else None,
                })
            
            # Track linked expense to avoid double counting
            if repair.linked_expense_id:
                processed_expense_ids.add(repair.linked_expense_id)
    
    # Get linked expenses that aren't already counted
    linked_expenses = db.query(Expense).filter(
        Expense.linked_asset_id == asset.id,
        Expense.id.notin_(processed_expense_ids)
    ).all()
    
    for expense in linked_expenses:
        # Categorize based on merchant/amount patterns
        if expense.category == ExpenseCategory.ELECTRONICS.value:
            costs["accessories"] += expense.amount
            costs["breakdown"].append({
                "type": "accessory",
                "description": f"Accessory from {expense.merchant or 'Unknown'}",
                "amount": expense.amount,
                "date": expense.transaction_date.isoformat() if expense.transaction_date else None,
            })
        else:
            costs["other_expenses"] += expense.amount
            costs["breakdown"].append({
                "type": "other",
                "description": f"{expense.category or 'Other'} from {expense.merchant or 'Unknown'}",
                "amount": expense.amount,
                "date": expense.transaction_date.isoformat() if expense.transaction_date else None,
            })
    
    # Calculate total
    costs["total"] = (
        costs["purchase_price"] +
        costs["accessories"] +
        costs["repairs"] +
        costs["services"] +
        costs["other_expenses"] -
        costs["refunds"]
    )
    
    return costs


def detect_subscription(
    db: Session,
    user: User,
    expense: Expense,
) -> Optional[Subscription]:
    """
    Detect if an expense might be part of a subscription.
    
    Looks for similar expenses with same merchant and amount in the past.
    """
    if not expense.merchant or not expense.amount:
        return None
    
    # Look for similar expenses
    similar_expenses = db.query(Expense).filter(
        Expense.owner_id == user.id,
        Expense.merchant == expense.merchant,
        Expense.amount == expense.amount,
        Expense.id != expense.id
    ).all()
    
    if len(similar_expenses) >= 2:  # Found at least 2 similar past expenses
        # Analyze frequency
        dates = sorted([e.transaction_date for e in similar_expenses if e.transaction_date])
        if len(dates) >= 2:
            # Calculate average interval
            intervals = []
            for i in range(1, len(dates)):
                interval = (dates[i] - dates[i-1]).days
                intervals.append(interval)
            
            if intervals:
                avg_interval = sum(intervals) / len(intervals)
                
                # Determine frequency
                if 25 <= avg_interval <= 35:
                    frequency = "MONTHLY"
                elif 85 <= avg_interval <= 95:
                    frequency = "QUARTERLY"
                elif 350 <= avg_interval <= 380:
                    frequency = "YEARLY"
                elif 6 <= avg_interval <= 8:
                    frequency = "WEEKLY"
                else:
                    frequency = "PERIODIC"
                
                # Check if subscription already exists
                existing = db.query(Subscription).filter(
                    Subscription.owner_id == user.id,
                    Subscription.provider == expense.merchant,
                    Subscription.amount == expense.amount
                ).first()
                
                if existing:
                    # Update existing subscription
                    existing.linked_expense_ids = existing.linked_expense_ids or []
                    if expense.id not in existing.linked_expense_ids:
                        existing.linked_expense_ids.append(expense.id)
                    db.commit()
                    return existing
                else:
                    # Create new subscription
                    subscription = Subscription(
                        owner_id=user.id,
                        provider=expense.merchant,
                        amount=expense.amount,
                        currency=expense.currency,
                        frequency=frequency,
                        service_name=expense.merchant,
                        category=expense.category,
                        status="ACTIVE",
                        source_id=expense.source_id,
                        linked_expense_ids=[expense.id],
                        confidence=0.8,
                        processing_method="expense-pattern-detection-v1.4",
                        processing_version="v1.4",
                    )
                    
                    # Calculate annualized cost
                    annual_multipliers = {
                        "MONTHLY": 12,
                        "YEARLY": 1,
                        "QUARTERLY": 4,
                        "WEEKLY": 52,
                    }
                    subscription.annualized_cost = expense.amount * annual_multipliers.get(frequency, 1)
                    
                    db.add(subscription)
                    db.commit()
                    db.refresh(subscription)
                    return subscription
    
    return None


def create_expense(
    db: Session,
    user: User,
    amount: float,
    merchant: str | None = None,
    category: str | None = None,
    source: Source | None = None,
    confidence: float = 1.0,
) -> Expense:
    expense = Expense(
        owner_id=user.id,
        amount=amount,
        merchant=merchant,
        category=category,
        source_id=source.id if source else None,
        confidence=confidence,
    )
    db.add(expense)
    db.commit()
    db.refresh(expense)
    return expense


def create_asset(
    db: Session,
    user: User,
    name: str,
    purchase_price: float | None = None,
    seller: str | None = None,
    source: Source | None = None,
) -> Asset:
    asset = Asset(owner_id=user.id, name=name, purchase_price=purchase_price, seller=seller)
    db.add(asset)
    db.flush()
    if source:
        db.add(
            Relationship(
                owner_id=user.id,
                from_type="Source",
                from_id=source.id,
                to_type="Asset",
                to_id=asset.id,
                relationship_type="CREATED_FROM",
                confidence=0.7,
                source_id=source.id,
            )
        )
    db.commit()
    db.refresh(asset)
    return asset


def create_warranty(
    db: Session,
    asset: Asset,
    duration_months: int,
    provider: str | None = None,
    source: Source | None = None,
    confidence: float = 0.65,
) -> Warranty:
    start = asset.purchase_date or datetime.utcnow()
    end = start + timedelta(days=30 * duration_months)
    warranty = Warranty(
        asset_id=asset.id,
        provider=provider,
        start_date=start,
        end_date=end,
        duration=f"{duration_months} months",
        warranty_type="standard",
        source_id=source.id if source else None,
        confidence=confidence,
    )
    db.add(warranty)
    db.flush()
    
    # Create evidence graph relationships
    if source:
        db.add(
            Relationship(
                owner_id=asset.owner_id,
                from_type="Source",
                from_id=source.id,
                to_type="Warranty",
                to_id=warranty.id,
                relationship_type="CREATED_WARRANTY",
                confidence=confidence,
                source_id=source.id,
            )
        )
    
    # Link warranty to asset
    db.add(
        Relationship(
            owner_id=asset.owner_id,
            from_type="Asset",
            from_id=asset.id,
            to_type="Warranty",
            to_id=warranty.id,
            relationship_type="HAS_WARRANTY",
            confidence=confidence,
            source_id=source.id if source else None,
        )
    )
    
    db.commit()
    db.refresh(warranty)
    return warranty


def expense_summary(db: Session, user: User) -> dict:
    expenses = db.query(Expense).filter(Expense.owner_id == user.id).all()
    by_category: dict[str, float] = {}
    by_merchant: dict[str, float] = {}
    total = 0.0
    for expense in expenses:
        total += expense.amount
        by_category[expense.category or "uncategorized"] = by_category.get(expense.category or "uncategorized", 0.0) + expense.amount
        by_merchant[expense.merchant or "unknown"] = by_merchant.get(expense.merchant or "unknown", 0.0) + expense.amount
    return {"total": total, "count": len(expenses), "by_category": by_category, "by_merchant": by_merchant}


def infer_asset_name(text: str) -> tuple[str | None, str | None]:
    lowered = text.lower()
    for keyword, category in ASSET_KEYWORDS.items():
        if keyword in lowered:
            return keyword.title(), category
    return None, None


def create_bill_from_extraction(
    db: Session,
    user: User,
    provider: str,
    amount: float,
    bill_number: Optional[str] = None,
    due_date: Optional[datetime] = None,
    billing_period_start: Optional[datetime] = None,
    billing_period_end: Optional[datetime] = None,
    source: Optional[Source] = None,
    document_id: Optional[str] = None,
    category: Optional[str] = None,
) -> Bill:
    """
    Create a bill from extracted information.
    """
    bill = Bill(
        owner_id=user.id,
        provider=provider,
        bill_number=bill_number,
        amount=amount,
        due_date=due_date,
        billing_period_start=billing_period_start,
        billing_period_end=billing_period_end,
        source_id=source.id if source else None,
        document_id=document_id,
        category=category,
        confidence=0.8,
        processing_method="extraction-v1.4",
        processing_version="v1.4",
    )
    
    db.add(bill)
    db.commit()
    db.refresh(bill)
    return bill


def match_payment_to_bill(
    db: Session,
    user: User,
    expense: Expense,
) -> Optional[Bill]:
    """
    Match an expense (payment) to a pending bill.
    
    Uses amount, merchant/provider, date proximity, and payment reference.
    """
    pending_bills = db.query(Bill).filter(
        Bill.owner_id == user.id,
        Bill.status == "PENDING"
    ).all()
    
    for bill in pending_bills:
        # Exact amount match
        if abs(bill.amount - expense.amount) < 0.01:
            # Provider/merchant match
            if bill.provider.lower() == (expense.merchant or "").lower():
                # Date proximity (payment within 7 days of due date)
                if bill.due_date and expense.transaction_date:
                    days_diff = abs((bill.due_date - expense.transaction_date).days)
                    if days_diff <= 7:
                        # High confidence match
                        bill.linked_expense_id = expense.id
                        bill.payment_match_confidence = 0.95
                        bill.status = "PAID"
                        expense.linked_bill_id = bill.id
                        db.commit()
                        return bill
                else:
                    # No date info, but amount and provider match
                    bill.linked_expense_id = expense.id
                    bill.payment_match_confidence = 0.85
                    bill.status = "PAID"
                    expense.linked_bill_id = bill.id
                    db.commit()
                    return bill
            
            # Payment reference match
            if bill.bill_number and expense.payment_reference:
                if bill.bill_number.lower() == expense.payment_reference.lower():
                    bill.linked_expense_id = expense.id
                    bill.payment_match_confidence = 0.98
                    bill.status = "PAID"
                    expense.linked_bill_id = bill.id
                    db.commit()
                    return bill
    
    return None


def create_repair(
    db: Session,
    user: User,
    asset: Asset,
    service_provider: Optional[str],
    description: str,
    cost: Optional[float],
    service_type: str = "REPAIR",
    date: Optional[datetime] = None,
    source: Optional[Source] = None,
    document_id: Optional[str] = None,
) -> Repair:
    """
    Create a repair/service record for an asset.
    """
    repair = Repair(
        owner_id=user.id,
        asset_id=asset.id,
        service_provider=service_provider,
        description=description,
        cost=cost,
        service_type=service_type,
        date=date or datetime.utcnow(),
        source_id=source.id if source else None,
        document_id=document_id,
        confidence=0.8,
        processing_method="manual-v1.4",
        processing_version="v1.4",
    )
    
    db.add(repair)
    db.flush()
    
    # Create evidence graph relationships
    if source:
        db.add(
            Relationship(
                owner_id=user.id,
                from_type="Source",
                from_id=source.id,
                to_type="Repair",
                to_id=repair.id,
                relationship_type="CREATED_REPAIR",
                confidence=repair.confidence,
                source_id=source.id,
            )
        )
    
    if document_id:
        db.add(
            Relationship(
                owner_id=user.id,
                from_type="Document",
                from_id=document_id,
                to_type="Repair",
                to_id=repair.id,
                relationship_type="DOCUMENT_FOR_REPAIR",
                confidence=repair.confidence,
                source_id=source.id if source else None,
            )
        )
    
    # Link repair to asset
    db.add(
        Relationship(
            owner_id=user.id,
            from_type="Asset",
            from_id=asset.id,
            to_type="Repair",
            to_id=repair.id,
            relationship_type="HAS_REPAIR",
            confidence=repair.confidence,
            source_id=source.id if source else None,
        )
    )
    
    db.commit()
    db.refresh(repair)
    return repair


def create_return_window(
    db: Session,
    user: User,
    asset: Asset,
    return_start: datetime,
    return_end: datetime,
    policy_reference: Optional[str] = None,
    source: Optional[Source] = None,
    document_id: Optional[str] = None,
    expense_id: Optional[str] = None,
) -> ReturnWindow:
    """
    Create a return window for an asset/expense.
    """
    return_window = ReturnWindow(
        owner_id=user.id,
        asset_id=asset.id,
        return_start=return_start,
        return_end=return_end,
        policy_reference=policy_reference,
        source_id=source.id if source else None,
        document_id=document_id,
        expense_id=expense_id,
        confidence=0.8,
        processing_method="extraction-v1.4",
        processing_version="v1.4",
    )
    
    db.add(return_window)
    db.flush()
    
    # Create evidence graph relationships
    if source:
        db.add(
            Relationship(
                owner_id=user.id,
                from_type="Source",
                from_id=source.id,
                to_type="ReturnWindow",
                to_id=return_window.id,
                relationship_type="CREATED_RETURN_WINDOW",
                confidence=return_window.confidence,
                source_id=source.id,
            )
        )
    
    if document_id:
        db.add(
            Relationship(
                owner_id=user.id,
                from_type="Document",
                from_id=document_id,
                to_type="ReturnWindow",
                to_id=return_window.id,
                relationship_type="DOCUMENT_FOR_RETURN_WINDOW",
                confidence=return_window.confidence,
                source_id=source.id if source else None,
            )
        )
    
    # Link return window to asset
    db.add(
        Relationship(
            owner_id=user.id,
            from_type="Asset",
            from_id=asset.id,
            to_type="ReturnWindow",
            to_id=return_window.id,
            relationship_type="HAS_RETURN_WINDOW",
            confidence=return_window.confidence,
            source_id=source.id if source else None,
        )
    )
    
    if expense_id:
        db.add(
            Relationship(
                owner_id=user.id,
                from_type="Expense",
                from_id=expense_id,
                to_type="ReturnWindow",
                to_id=return_window.id,
                relationship_type="HAS_RETURN_WINDOW",
                confidence=return_window.confidence,
                source_id=source.id if source else None,
            )
        )
    
    db.commit()
    db.refresh(return_window)
    return return_window


def update_return_window_status(db: Session) -> None:
    """
    Update return window statuses based on current date.
    
    This should be called periodically (e.g., daily).
    """
    from datetime import datetime
    
    now = datetime.utcnow()
    
    # Get all active return windows
    return_windows = db.query(ReturnWindow).filter(
        ReturnWindow.status.in_(["RETURN_AVAILABLE", "RETURN_EXPIRING"])
    ).all()
    
    for rw in return_windows:
        if rw.return_end and now > rw.return_end:
            rw.status = "RETURN_EXPIRED"
        elif rw.return_end and (rw.return_end - now).days <= 3:
            rw.status = "RETURN_EXPIRING"
    
    db.commit()


def get_asset_protection_status(db: Session, asset: Asset) -> dict:
    """
    Get comprehensive protection status for an asset.
    """
    status = {
        "warranty": None,
        "return_window": None,
        "insurance": None,  # Not implemented yet
        "documents": [],
        "recent_repairs": [],
        "overall_status": "UNKNOWN",
    }
    
    # Warranty status
    warranties = db.query(Warranty).filter(Warranty.asset_id == asset.id).all()
    active_warranties = [w for w in warranties if w.status == WarrantyStatus.ACTIVE.value]
    
    if active_warranties:
        latest_warranty = max(active_warranties, key=lambda w: w.end_date or datetime.min)
        status["warranty"] = {
            "status": latest_warranty.status,
            "provider": latest_warranty.provider,
            "end_date": latest_warranty.end_date.isoformat() if latest_warranty.end_date else None,
            "days_remaining": (latest_warranty.end_date - datetime.utcnow()).days if latest_warranty.end_date else None,
        }
    
    # Return window status
    return_windows = db.query(ReturnWindow).filter(
        ReturnWindow.asset_id == asset.id,
        ReturnWindow.status.in_(["RETURN_AVAILABLE", "RETURN_EXPIRING"])
    ).first()
    
    if return_windows:
        status["return_window"] = {
            "status": return_windows.status,
            "end_date": return_windows.return_end.isoformat() if return_windows.return_end else None,
            "days_remaining": (return_windows.return_end - datetime.utcnow()).days if return_windows.return_end else None,
        }
    
    # Recent repairs
    recent_repairs = db.query(Repair).filter(
        Repair.asset_id == asset.id,
        Repair.status == "COMPLETED"
    ).order_by(Repair.date.desc()).limit(3).all()
    
    status["recent_repairs"] = [
        {
            "date": r.date.isoformat() if r.date else None,
            "description": r.description,
            "cost": r.cost,
        }
        for r in recent_repairs
    ]
    
    # Overall status determination
    if status["warranty"] and status["warranty"]["status"] == "ACTIVE":
        status["overall_status"] = "PROTECTED"
    elif status["return_window"] and status["return_window"]["status"] == "RETURN_AVAILABLE":
        status["overall_status"] = "RETURNABLE"
    else:
        status["overall_status"] = "NO_PROTECTION"
    
    return status

