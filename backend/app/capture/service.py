import re

from sqlalchemy.orm import Session

from app.extraction.service import classify_text
from app.finance.service import create_asset, create_expense, create_warranty, infer_asset_name
from app.models import Relationship, Source, User


def process_shared_text(db: Session, user: User, source: Source, text: str) -> dict:
    result = classify_text(text)
    response = {
        "source_id": source.id,
        "intent": result.intent,
        "warnings": result.warnings,
        "confidence": result.confidence,
        "created": [],
    }
    if result.intent != "PURCHASE":
        return response

    amount = result.fields.get("amount")
    if amount is None:
        response["warnings"].append("Purchase-like text was detected, but no reliable amount was extracted.")
        return response

    merchant = extract_merchant(text)
    asset_name, category = infer_asset_name(text)
    expense = create_expense(db, user, amount, merchant=merchant, category=category, source=source, confidence=result.confidence)
    response["expense_id"] = expense.id
    response["created"].append("expense")

    if asset_name:
        asset = create_asset(db, user, asset_name, purchase_price=amount, seller=merchant, source=source)
        expense.linked_asset_id = asset.id
        db.add(
            Relationship(
                owner_id=user.id,
                from_type="Expense",
                from_id=expense.id,
                to_type="Asset",
                to_id=asset.id,
                relationship_type="PURCHASED_ASSET",
                confidence=0.72,
                source_id=source.id,
            )
        )
        response["asset_id"] = asset.id
        response["created"].append("asset")
        warranty_months = extract_warranty_months(text)
        if warranty_months:
            warranty = create_warranty(db, asset, warranty_months, provider=merchant, source=source)
            response["warranty_id"] = warranty.id
            response["created"].append("warranty")
        db.commit()

    return response


def extract_merchant(text: str) -> str | None:
    match = re.search(r"\b(?:from|seller|merchant)\s+([A-Za-z0-9 .&-]{2,40})", text, flags=re.I)
    if not match:
        return None
    return match.group(1).strip(" .")


def extract_warranty_months(text: str) -> int | None:
    match = re.search(r"\b(\d{1,2})\s*(year|years|month|months)\s+warranty\b", text, flags=re.I)
    if not match:
        return None
    value = int(match.group(1))
    unit = match.group(2).lower()
    return value * 12 if unit.startswith("year") else value

