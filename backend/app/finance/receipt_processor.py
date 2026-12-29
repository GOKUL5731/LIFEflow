import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional

from app.common.enums import AssetCategory, ExpenseCategory
from app.extraction.service import classify_document_text, extract_document_fields


@dataclass
class ReceiptExtraction:
    """Structured extraction from receipt/invoice text."""
    merchant: Optional[str] = None
    purchase_date: Optional[datetime] = None
    invoice_number: Optional[str] = None
    items: list[dict] = field(default_factory=list)
    subtotal: Optional[float] = None
    tax: Optional[float] = None
    discount: Optional[float] = None
    total: Optional[float] = None
    currency: str = "INR"
    payment_method: Optional[str] = None
    payment_reference: Optional[str] = None
    confidence: float = 0.0
    warnings: list[str] = field(default_factory=list)
    method: str = "deterministic-rules"


@dataclass
class ProductExtraction:
    """Product extraction from receipt items."""
    brand: Optional[str] = None
    product_name: Optional[str] = None
    model: Optional[str] = None
    serial_number: Optional[str] = None
    category: Optional[str] = None
    quantity: int = 1
    unit_price: Optional[float] = None
    confidence: float = 0.0


def extract_receipt(text: str, filename: str = "") -> ReceiptExtraction:
    """
    Extract structured information from receipt/invoice text.
    
    This function implements deterministic extraction rules for common receipt patterns.
    It does not fabricate missing values and assigns confidence scores based on pattern matches.
    """
    result = ReceiptExtraction()
    
    if not text:
        result.warnings.append("Empty text provided")
        return result
    
    # Classify document type first
    doc_classification = classify_document_text(text, filename)
    if doc_classification["document_type"] not in {"Receipt", "Invoice", "Bill"}:
        result.warnings.append(f"Document classified as {doc_classification['document_type']}, not a receipt")
        result.confidence = doc_classification["confidence"] * 0.5
    else:
        result.confidence = doc_classification["confidence"]
    
    # Extract using existing field extraction
    fields = extract_document_fields(text, doc_classification["document_type"])
    
    # Merchant extraction
    if "merchant" in fields:
        result.merchant = fields["merchant"]
        result.confidence = min(result.confidence + 0.15, 0.95)
    else:
        # Try additional merchant patterns
        merchant_patterns = [
            r"(?:sold by|from|store|shop)[:\s]+([A-Za-z0-9 .&-]{2,50})",
            r"^([A-Za-z0-9 .&-]{5,50})$",
        ]
        for pattern in merchant_patterns:
            match = re.search(pattern, text, re.MULTILINE | re.IGNORECASE)
            if match:
                result.merchant = match.group(1).strip()
                result.confidence = min(result.confidence + 0.1, 0.9)
                break
    
    # Date extraction
    date_patterns = [
        r"(?:date|dated|dt)[:\s]+(\d{1,2}[-/]\d{1,2}[-/]\d{2,4})",
        r"(\d{1,2}[-/]\d{1,2}[-/]\d{2,4})",
    ]
    for pattern in date_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            try:
                date_str = match.group(1)
                # Try different date formats
                for fmt in ["%d-%m-%Y", "%d/%m/%Y", "%m-%d-%Y", "%m/%d/%Y", "%Y-%m-%d"]:
                    try:
                        result.purchase_date = datetime.strptime(date_str, fmt)
                        result.confidence = min(result.confidence + 0.1, 0.9)
                        break
                    except ValueError:
                        continue
                if result.purchase_date:
                    break
            except (ValueError, IndexError):
                continue
    
    # Invoice number
    invoice_patterns = [
        r"(?:invoice\s*(?:no|number|#)[:\s#-]*)([A-Z0-9-]+)",
        r"(?:bill\s*(?:no|number|#)[:\s#-]*)([A-Z0-9-]+)",
        r"(?:receipt\s*(?:no|number|#)[:\s#-]*)([A-Z0-9-]+)",
    ]
    for pattern in invoice_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            result.invoice_number = match.group(1).strip()
            result.confidence = min(result.confidence + 0.05, 0.85)
            break
    
    # Amount extraction
    if "amount" in fields:
        result.total = fields["amount"]
        result.currency = fields.get("currency", "INR")
        result.confidence = min(result.confidence + 0.2, 0.95)
    else:
        # Try to extract total amount
        total_patterns = [
            r"(?:total|grand total|amount due|amount)[:\s₹]*([0-9,]+(?:\.[0-9]{1,2})?)",
            r"(?:total)[:\s]*([0-9,]+(?:\.[0-9]{1,2})?)",
        ]
        for pattern in total_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                try:
                    amount_str = match.group(1).replace(",", "").replace("₹", "").strip()
                    # Remove any non-numeric characters except decimal point
                    amount_str = ''.join(c for c in amount_str if c.isdigit() or c == '.')
                    result.total = float(amount_str) if amount_str else None
                    result.confidence = min(result.confidence + 0.15, 0.9)
                    break
                except (ValueError, AttributeError):
                    continue
    
    # Subtotal extraction
    subtotal_match = re.search(r"(?:subtotal|sub total)[:\s₹]*([0-9,]+(?:\.[0-9]{1,2})?)", text, re.IGNORECASE)
    if subtotal_match:
        try:
            amount_str = subtotal_match.group(1).replace(",", "").replace("₹", "").strip()
            result.subtotal = float(amount_str)
            result.confidence = min(result.confidence + 0.05, 0.85)
        except (ValueError, AttributeError):
            pass
    
    # Tax extraction
    tax_patterns = [
        r"(?:tax|gst|vat|cgst|sgst)[:\s₹]*([0-9,]+(?:\.[0-9]{1,2})?)",
        r"(?:tax)[:\s]*([0-9,]+(?:\.[0-9]{1,2})?)",
    ]
    for pattern in tax_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            try:
                amount_str = match.group(1).replace(",", "").replace("₹", "").strip()
                result.tax = float(amount_str)
                result.confidence = min(result.confidence + 0.05, 0.85)
                break
            except (ValueError, AttributeError):
                continue
    
    # Discount extraction
    discount_match = re.search(r"(?:discount|off)[:\s₹]*([0-9,]+(?:\.[0-9]{1,2})?)", text, re.IGNORECASE)
    if discount_match:
        try:
            amount_str = discount_match.group(1).replace(",", "").replace("₹", "").strip()
            result.discount = float(amount_str)
            result.confidence = min(result.confidence + 0.05, 0.85)
        except (ValueError, AttributeError):
            pass
    
    # Payment method
    payment_patterns = [
        r"(?:paid by|payment|payment method|mode)[:\s]+(cash|card|upi|net banking|cheque)",
    ]
    for pattern in payment_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            result.payment_method = match.group(1).strip().upper()
            result.confidence = min(result.confidence + 0.05, 0.8)
            break
    
    # Fallback payment detection (no capture group needed)
    payment_keywords = ["upi", "cash", "card", "net banking", "cheque"]
    for keyword in payment_keywords:
        if keyword in text.lower():
            result.payment_method = keyword.upper()
            result.confidence = min(result.confidence + 0.03, 0.75)
            break
    
    # Payment reference (UPI transaction ID, etc.)
    ref_patterns = [
        r"(?:upi|transaction)\s*(?:id|ref|reference)[:\s#-]*([A-Z0-9-]{8,})",
        r"(?:ref|reference)[:\s#-]*([A-Z0-9-]{8,})",
    ]
    for pattern in ref_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            result.payment_reference = match.group(1).strip()
            result.confidence = min(result.confidence + 0.05, 0.8)
            break
    
    # Item extraction
    result.items = extract_items(text)
    if result.items:
        result.confidence = min(result.confidence + 0.1, 0.95)
    
    result.method = "deterministic-rules-v1.4"
    return result


def extract_items(text: str) -> list[dict]:
    """
    Extract line items from receipt text.
    
    This looks for patterns like:
    - Item name    Price
    - Qty Item    Price
    - Item    Qty    Price
    """
    items = []
    
    # Split text into lines and look for item patterns
    lines = text.split('\n')
    item_pattern = re.compile(r'^([A-Za-z0-9 .&-]{3,50})\s*(\d{1,3})?\s*([₹]?\s*[0-9,]+(?:\.[0-9]{1,2})?)')
    
    for line in lines:
        line = line.strip()
        if not line or len(line) < 5:
            continue
        
        match = item_pattern.match(line)
        if match:
            name = match.group(1).strip()
            qty = int(match.group(2)) if match.group(2) else 1
            price_str = match.group(3).replace('₹', '').replace(',', '').strip()
            
            try:
                price = float(price_str)
                items.append({
                    "name": name,
                    "quantity": qty,
                    "unit_price": price / qty if qty > 0 else price,
                    "total_price": price
                })
            except (ValueError, AttributeError):
                continue
    
    return items


def extract_product_from_item(item: dict, text: str) -> ProductExtraction:
    """
    Extract product details from a receipt item.
    
    This attempts to identify brand, model, and category from product names.
    """
    result = ProductExtraction()
    name = item.get("name", "")
    
    if not name:
        return result
    
    # Known brand patterns
    brands = [
        "ASUS", "DELL", "HP", "Lenovo", "Apple", "Samsung", "Sony", "LG",
        "Microsoft", "Google", "OnePlus", "Xiaomi", "Realme", "Oppo", "Vivo",
        "Canon", "Nikon", "Logitech", "JBL", "Boat", "Philips", "Panasonic"
    ]
    
    for brand in brands:
        if brand.lower() in name.lower():
            result.brand = brand
            result.confidence += 0.3
            break
    
    # Extract model (numbers/letters after brand)
    if result.brand:
        model_pattern = re.compile(rf"{result.brand}\s*([A-Za-z0-9-]+)", re.IGNORECASE)
        match = model_pattern.search(name)
        if match:
            result.model = match.group(1).strip()
            result.confidence += 0.2
    
    # Product name (everything after brand)
    if result.brand:
        result.product_name = name.replace(result.brand, "").strip()
    else:
        result.product_name = name
    
    # Category inference
    category_keywords = {
        AssetCategory.LAPTOP: ["laptop", "notebook", "vivobook", "thinkpad", "macbook"],
        AssetCategory.PHONE: ["phone", "smartphone", "iphone", "galaxy", "oneplus"],
        AssetCategory.TABLET: ["tablet", "ipad", "tab"],
        AssetCategory.HEADPHONES: ["headphone", "earphone", "earbud", "speaker"],
        AssetCategory.CAMERA: ["camera", "dslr", "lens"],
        AssetCategory.MONITOR: ["monitor", "display"],
        AssetCategory.TV: ["tv", "television"],
        AssetCategory.APPLIANCE: ["refrigerator", "washing machine", "ac", "air conditioner"],
    }
    
    lowered_name = name.lower()
    for category, keywords in category_keywords.items():
        if any(keyword in lowered_name for keyword in keywords):
            result.category = category.value
            result.confidence += 0.2
            break
    
    result.quantity = item.get("quantity", 1)
    result.unit_price = item.get("unit_price")
    
    return result


def infer_expense_category(receipt: ReceiptExtraction, items: list[dict]) -> Optional[str]:
    """
    Infer expense category from receipt content.
    """
    merchant = (receipt.merchant or "").lower()
    item_names = " ".join([item.get("name", "") for item in items]).lower()
    combined = f"{merchant} {item_names}"
    
    category_keywords = {
        ExpenseCategory.FOOD: ["restaurant", "cafe", "food", "pizza", "burger", "swiggy", "zomato"],
        ExpenseCategory.TRAVEL: ["travel", "flight", "train", "hotel", "booking", "uber", "ola"],
        ExpenseCategory.ELECTRONICS: ["laptop", "phone", "tablet", "electronics", "gadget"],
        ExpenseCategory.SHOPPING: ["amazon", "flipkart", "shopping", "store", "mall"],
        ExpenseCategory.EDUCATION: ["course", "education", "book", "stationery"],
        ExpenseCategory.HEALTH: ["medical", "pharmacy", "hospital", "medicine"],
        ExpenseCategory.ENTERTAINMENT: ["movie", "netflix", "spotify", "entertainment"],
        ExpenseCategory.SUBSCRIPTIONS: ["subscription", "renewal"],
        ExpenseCategory.BILLS: ["electricity", "water", "internet", "mobile bill"],
        ExpenseCategory.TRANSPORT: ["fuel", "petrol", "diesel", "transport"],
    }
    
    for category, keywords in category_keywords.items():
        if any(keyword in combined for keyword in keywords):
            return category.value
    
    return ExpenseCategory.OTHER.value


def calculate_confidence(receipt: ReceiptExtraction) -> float:
    """
    Calculate overall confidence based on field completeness.
    """
    score = 0.0
    max_score = 7.0  # Total number of important fields
    
    if receipt.merchant:
        score += 1.0
    if receipt.purchase_date:
        score += 1.0
    if receipt.total:
        score += 1.5
    if receipt.invoice_number:
        score += 0.5
    if receipt.items:
        score += 1.0
    if receipt.payment_method:
        score += 0.5
    if receipt.payment_reference:
        score += 0.5
    
    return min(score / max_score, 1.0)