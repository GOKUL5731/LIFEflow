import re
from dataclasses import dataclass, field
from datetime import datetime

from app.temporal.service import extract_due_at


@dataclass
class ExtractionResult:
    intent: str
    title: str
    due_at: datetime | None = None
    confidence: float = 0.0
    fields: dict = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    method: str = "deterministic-rules"


def classify_document_text(text: str, filename: str = "") -> dict:
    lowered = f"{filename} {text}".lower()
    candidates = [
        ("Certificate", 0.9, ["certificate", "certifies", "completion", "awarded", "credential"]),
        ("Invoice", 0.82, ["invoice", "tax invoice", "bill of sale"]),
        ("Receipt", 0.78, ["receipt", "paid", "subtotal", "total", "transaction"]),
        ("Bill", 0.76, ["bill", "due date", "amount due", "statement"]),
        ("Warranty", 0.8, ["warranty", "serial number", "guarantee", "protection plan"]),
        ("Insurance", 0.75, ["insurance", "policy", "coverage"]),
        ("Education", 0.66, ["college", "university", "course", "degree", "transcript"]),
        ("Identity", 0.7, ["identity", "passport", "aadhaar", "license", "id card"]),
        ("Employment", 0.7, ["employment", "internship", "offer letter", "contract"]),
        ("Travel", 0.68, ["ticket", "boarding", "itinerary", "visa", "reservation"]),
        ("Notice", 0.65, ["notice", "announcement", "circular", "notification"]),
        ("Task", 0.6, ["todo", "task", "reminder", "deadline"]),
    ]
    for label, confidence, keywords in candidates:
        if any(keyword in lowered for keyword in keywords):
            return {"document_type": label, "confidence": confidence}
    return {"document_type": "Other", "confidence": 0.42}


def extract_document_fields(text: str, document_type: str) -> dict:
    fields: dict = {}
    if not text:
        return fields
    if document_type == "Certificate":
        certificate_id = re.search(r"(?:certificate\s*(?:id|no|number)[:\s#-]*)([A-Z0-9-]+)", text, flags=re.I)
        issuer = re.search(r"(?:issued by|issuer[:\s]+)([A-Za-z0-9 .&-]{2,80})", text, flags=re.I)
        recipient = re.search(r"(?:awarded to|presented to|certifies that)\s+([A-Za-z .]{2,80})", text, flags=re.I)
        date = re.search(r"(?:date|awarded|completed)[:\s]+([0-9]{1,2}[/-][0-9]{1,2}[/-][0-9]{2,4})", text, flags=re.I)
        if certificate_id:
            fields["certificate_id"] = certificate_id.group(1).strip()
        if issuer:
            fields["issuer"] = issuer.group(1).strip(" .")
        if recipient:
            fields["recipient"] = recipient.group(1).strip(" .")
        if date:
            fields["date"] = date.group(1).strip()
    if document_type in {"Receipt", "Invoice", "Bill"}:
        amount = re.search(r"(?:total|amount due|amount|inr|rs\.?|₹)[:\s₹]*([0-9]+(?:\.[0-9]{1,2})?)", text, flags=re.I)
        merchant = re.search(r"(?:merchant|seller|provider|from|store)[:\s]+([A-Za-z0-9 .&-]{2,80})", text, flags=re.I)
        date = re.search(r"(?:date|dated)[:\s]+([0-9]{1,2}[/-][0-9]{1,2}[/-][0-9]{2,4})", text, flags=re.I)
        invoice_number = re.search(r"(?:invoice|bill|receipt)\s*(?:no|number|#)[:\s]*([A-Z0-9-]+)", text, flags=re.I)
        if amount:
            fields["amount"] = float(amount.group(1))
            fields["currency"] = "INR"
        if merchant:
            fields["merchant"] = merchant.group(1).strip(" .")
        if date:
            fields["date"] = date.group(1).strip()
        if invoice_number:
            fields["invoice_number"] = invoice_number.group(1).strip()
    if document_type == "Warranty":
        serial = re.search(r"(?:serial\s*(?:number|no)[:\s#-]*)([A-Z0-9-]+)", text, flags=re.I)
        duration = re.search(r"(\d{1,2})\s*(year|years|month|months)\s*warranty", text, flags=re.I)
        provider = re.search(r"(?:provider|manufacturer|brand)[:\s]+([A-Za-z0-9 .&-]{2,80})", text, flags=re.I)
        start_date = re.search(r"(?:start|valid from|purchased)[:\s]+([0-9]{1,2}[/-][0-9]{1,2}[/-][0-9]{2,4})", text, flags=re.I)
        if serial:
            fields["serial_number"] = serial.group(1).strip()
        if duration:
            fields["duration"] = f"{duration.group(1)} {duration.group(2)}"
        if provider:
            fields["provider"] = provider.group(1).strip(" .")
        if start_date:
            fields["start_date"] = start_date.group(1).strip()
    if document_type == "Education":
        institution = re.search(r"(?:university|college|institute|school)[:\s]+([A-Za-z .&-]{2,80})", text, flags=re.I)
        degree = re.search(r"(?:degree|course|program)[:\s]+([A-Za-z .&-]{2,80})", text, flags=re.I)
        if institution:
            fields["institution"] = institution.group(1).strip(" .")
        if degree:
            fields["degree"] = degree.group(1).strip(" .")
    if document_type == "Identity":
        id_number = re.search(r"(?:id|number|no)[:\s#]*([A-Z0-9-]+)", text, flags=re.I)
        name = re.search(r"(?:name|holder)[:\s]+([A-Za-z .]{2,80})", text, flags=re.I)
        if id_number:
            fields["id_number"] = id_number.group(1).strip()
        if name:
            fields["name"] = name.group(1).strip(" .")
    return fields


def analyze_share_text(text: str, now: datetime | None = None) -> dict:
    result = classify_text(text, now)
    actions: list[str] = []
    lowered = text.lower()
    if "submit" in lowered:
        actions.append("Complete submission")
    if "print" in lowered or "printed" in lowered:
        actions.append("Print required copy")
    if "presentation" in lowered:
        actions.append("Prepare presentation")
    if "bring" in lowered:
        actions.append("Bring required items")
    if not actions and result.intent == "TASK":
        actions.append(result.title)
    return {
        "intent": result.intent,
        "title": result.title,
        "deadline": result.due_at,
        "actions": actions,
        "confidence": result.confidence,
        "warnings": result.warnings,
        "method": result.method,
    }


def classify_text(text: str, now: datetime | None = None) -> ExtractionResult:
    lowered = text.lower().strip()
    due_at, warnings = extract_due_at(text, now)
    has_action = any(word in lowered for word in ["remind", "submit", "pay", "bring", "upload", "renew"])
    has_bill = "bill" in lowered or "due" in lowered and bool(re.search(r"\d", lowered))
    has_receipt = any(word in lowered for word in ["receipt", "paid", "invoice", "purchase"])

    if has_action or due_at:
        title = re.sub(r"\b(remind me to|remind me|please|before|by)\b", "", text, flags=re.I).strip(" .")
        return ExtractionResult("TASK", title=title or text, due_at=due_at, confidence=0.72, warnings=warnings)
    if has_bill:
        return ExtractionResult("BILL", title=text[:120], confidence=0.55, warnings=warnings)
    if has_receipt:
        amount_match = re.search(r"(?:rs\.?|inr|₹)?\s*(\d+(?:\.\d{1,2})?)", lowered)
        fields = {"amount": float(amount_match.group(1))} if amount_match else {}
        return ExtractionResult("PURCHASE", title=text[:120], confidence=0.5, fields=fields, warnings=warnings)
    return ExtractionResult("MEMORY", title=text[:120] or "Untitled memory", confidence=0.35, warnings=warnings)
