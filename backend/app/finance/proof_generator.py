import os
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Optional

from sqlalchemy.orm import Session

from app.models import Asset, Document, Expense, Repair, User, Warranty


def generate_proof_package(
    db: Session,
    user: User,
    asset_id: str,
    issue_description: str = "",
) -> str:
    """
    Generate a proof package for warranty claims.
    
    Creates a ZIP file containing:
    - Invoice
    - Warranty document
    - Serial number documentation
    - Repair history
    - Claim summary
    
    Returns the path to the generated ZIP file.
    """
    asset = db.get(Asset, asset_id)
    if asset is None or asset.owner_id != user.id:
        raise ValueError("Asset not found or access denied")
    
    # Create temporary directory
    temp_dir = Path(tempfile.mkdtemp())
    package_dir = temp_dir / f"Warranty_Claim_{asset.name.replace(' ', '_')}_{datetime.now().strftime('%Y%m%d')}"
    package_dir.mkdir(exist_ok=True)
    
    # Gather evidence
    evidence_files = []
    
    # 1. Purchase invoice/document
    if asset.document_id:
        doc = db.get(Document, asset.document_id)
        if doc and doc.original_path and Path(doc.original_path).exists():
            invoice_path = package_dir / f"Invoice_{doc.title}"
            Path(doc.original_path).copy(invoice_path)
            evidence_files.append(("Invoice", doc.title, str(invoice_path)))
    
    # 2. Warranty document
    warranties = db.query(Warranty).filter(Warranty.asset_id == asset.id).all()
    for warranty in warranties:
        if warranty.document_id:
            doc = db.get(Document, warranty.document_id)
            if doc and doc.original_path and Path(doc.original_path).exists():
                warranty_path = package_dir / f"Warranty_{warranty.provider or 'document'}"
                Path(doc.original_path).copy(warranty_path)
                evidence_files.append(("Warranty", f"{warranty.provider or 'Document'}", str(warranty_path)))
    
    # 3. Serial number documentation
    if asset.serial_number:
        serial_doc = package_dir / "Serial_Number.txt"
        serial_doc.write_text(f"Serial Number: {asset.serial_number}\nAsset: {asset.name}\nBrand: {asset.brand or 'Unknown'}\nModel: {asset.model or 'Unknown'}")
        evidence_files.append(("Serial Number", "Text documentation", str(serial_doc)))
    
    # 4. Repair history
    repairs = db.query(Repair).filter(Repair.asset_id == asset.id).all()
    if repairs:
        repair_doc = package_dir / "Repair_History.txt"
        repair_content = "Repair History\n" + "=" * 40 + "\n\n"
        for repair in repairs:
            repair_content += f"Date: {repair.date.strftime('%Y-%m-%d') if repair.date else 'Unknown'}\n"
            repair_content += f"Provider: {repair.service_provider or 'Unknown'}\n"
            repair_content += f"Type: {repair.service_type}\n"
            repair_content += f"Description: {repair.description}\n"
            repair_content += f"Cost: {repair.cost or 'Unknown'}\n"
            repair_content += f"Warranty Claim: {'Yes' if repair.warranty_claim else 'No'}\n"
            repair_content += "-" * 40 + "\n\n"
        repair_doc.write_text(repair_content)
        evidence_files.append(("Repair History", f"{len(repairs)} records", str(repair_doc)))
    
    # 5. Linked expenses
    linked_expenses = db.query(Expense).filter(Expense.linked_asset_id == asset.id).all()
    if linked_expenses:
        expense_doc = package_dir / "Related_Expenses.txt"
        expense_content = "Related Expenses\n" + "=" * 40 + "\n\n"
        for expense in linked_expenses:
            expense_content += f"Date: {expense.transaction_date.strftime('%Y-%m-%d') if expense.transaction_date else 'Unknown'}\n"
            expense_content += f"Merchant: {expense.merchant or 'Unknown'}\n"
            expense_content += f"Amount: {expense.amount} {expense.currency}\n"
            expense_content += f"Category: {expense.category or 'Unknown'}\n"
            expense_content += "-" * 40 + "\n\n"
        expense_doc.write_text(expense_content)
        evidence_files.append(("Related Expenses", f"{len(linked_expenses)} records", str(expense_doc)))
    
    # 6. Claim summary
    claim_summary = generate_claim_summary(asset, warranties, repairs, issue_description)
    summary_path = package_dir / "Claim_Summary.txt"
    summary_path.write_text(claim_summary)
    evidence_files.append(("Claim Summary", "Generated summary", str(summary_path)))
    
    # Create ZIP file
    zip_path = temp_dir / f"{package_dir.name}.zip"
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for category, description, file_path in evidence_files:
            if Path(file_path).exists():
                zipf.write(file_path, Path(file_path).name)
    
    return str(zip_path)


def generate_claim_summary(
    asset: Asset,
    warranties: list[Warranty],
    repairs: list[Repair],
    issue_description: str = "",
) -> str:
    """
    Generate a claim summary document.
    """
    summary = "WARRANTY CLAIM SUMMARY\n"
    summary += "=" * 50 + "\n\n"
    
    # Product Information
    summary += "PRODUCT INFORMATION\n"
    summary += "-" * 30 + "\n"
    summary += f"Name: {asset.name}\n"
    summary += f"Brand: {asset.brand or 'Unknown'}\n"
    summary += f"Model: {asset.model or 'Unknown'}\n"
    summary += f"Serial Number: {asset.serial_number or 'Unknown'}\n"
    
    # Add category if it exists
    try:
        summary += f"Category: {asset.category or 'Unknown'}\n\n"
    except AttributeError:
        summary += "\n"
    
    # Purchase Information
    summary += "PURCHASE INFORMATION\n"
    summary += "-" * 30 + "\n"
    summary += f"Purchase Date: {asset.purchase_date.strftime('%Y-%m-%d') if asset.purchase_date else 'Unknown'}\n"
    summary += f"Purchase Price: {asset.purchase_price or 'Unknown'}\n"
    summary += f"Seller: {asset.seller or 'Unknown'}\n\n"
    
    # Warranty Information
    if warranties:
        active_warranty = max(warranties, key=lambda w: w.end_date or datetime.min)
        summary += "WARRANTY INFORMATION\n"
        summary += "-" * 30 + "\n"
        summary += f"Provider: {active_warranty.provider or 'Unknown'}\n"
        summary += f"Status: {active_warranty.status}\n"
        summary += f"Start Date: {active_warranty.start_date.strftime('%Y-%m-%d') if active_warranty.start_date else 'Unknown'}\n"
        summary += f"End Date: {active_warranty.end_date.strftime('%Y-%m-%d') if active_warranty.end_date else 'Unknown'}\n"
        summary += f"Duration: {active_warranty.duration or 'Unknown'}\n"
        summary += f"Type: {active_warranty.warranty_type or 'Unknown'}\n\n"
    
    # Issue Description
    if issue_description:
        summary += "ISSUE DESCRIPTION\n"
        summary += "-" * 30 + "\n"
        summary += f"{issue_description}\n\n"
    
    # Service History
    if repairs:
        summary += "SERVICE HISTORY\n"
        summary += "-" * 30 + "\n"
        for repair in repairs:
            summary += f"- {repair.date.strftime('%Y-%m-%d') if repair.date else 'Unknown'}: {repair.description or 'No description'} (${repair.cost or 0})\n"
        summary += "\n"
    
    # Ownership Cost
    summary += "OWNERSHIP COST\n"
    summary += "-" * 30 + "\n"
    summary += f"Purchase Price: {asset.purchase_price or 0}\n"
    summary += f"Repairs/Services: ${sum(r.cost or 0 for r in repairs)}\n"
    summary += f"Total: {(asset.purchase_price or 0) + sum(r.cost or 0 for r in repairs)}\n\n"
    
    # Disclaimer
    summary += "DISCLAIMER\n"
    summary += "-" * 30 + "\n"
    summary += "This claim package is generated based on available records.\n"
    summary += "Approval of warranty claims is at the discretion of the warranty provider.\n"
    summary += "Please verify all information before submission.\n"
    summary += f"\nGenerated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}\n"
    summary += "Generated by LIFEflow AI v1.4\n"
    
    return summary


def generate_expense_proof(
    db: Session,
    user: User,
    expense_id: str,
) -> str:
    """
    Generate a proof package for an expense (receipt, payment evidence, etc.).
    """
    expense = db.get(Expense, expense_id)
    if expense is None or expense.owner_id != user.id:
        raise ValueError("Expense not found or access denied")
    
    # Create temporary directory
    temp_dir = Path(tempfile.mkdtemp())
    package_dir = temp_dir / f"Expense_Proof_{expense.id[:8]}_{datetime.now().strftime('%Y%m%d')}"
    package_dir.mkdir(exist_ok=True)
    
    evidence_files = []
    
    # Expense document
    if expense.document_id:
        doc = db.get(Document, expense.document_id)
        if doc and doc.original_path and Path(doc.original_path).exists():
            doc_path = package_dir / f"Document_{doc.title}"
            Path(doc.original_path).copy(doc_path)
            evidence_files.append(("Document", doc.title, str(doc_path)))
    
    # Expense summary
    summary = f"EXPENSE PROOF\n{'=' * 40}\n\n"
    summary += f"Amount: {expense.amount} {expense.currency}\n"
    summary += f"Merchant: {expense.merchant or 'Unknown'}\n"
    summary += f"Date: {expense.transaction_date.strftime('%Y-%m-%d') if expense.transaction_date else 'Unknown'}\n"
    summary += f"Category: {expense.category or 'Unknown'}\n"
    summary += f"Payment Method: {expense.payment_method or 'Unknown'}\n"
    summary += f"Invoice Number: {expense.invoice_number or 'Unknown'}\n"
    summary += f"Payment Reference: {expense.payment_reference or 'Unknown'}\n"
    summary += f"\nGenerated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}\n"
    
    summary_path = package_dir / "Expense_Summary.txt"
    summary_path.write_text(summary)
    evidence_files.append(("Summary", "Expense details", str(summary_path)))
    
    # Create ZIP file
    zip_path = temp_dir / f"{package_dir.name}.zip"
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for category, description, file_path in evidence_files:
            if Path(file_path).exists():
                zipf.write(file_path, Path(file_path).name)
    
    return str(zip_path)


def get_warranty_claim_assistance(
    db: Session,
    user: User,
    asset_id: str,
    issue_description: str = "",
) -> dict:
    """
    Provide warranty claim assistance for an asset.
    
    Returns information about warranty status, available evidence, and recommendations.
    """
    asset = db.get(Asset, asset_id)
    if asset is None or asset.owner_id != user.id:
        raise ValueError("Asset not found or access denied")
    
    # Get warranty information
    warranties = db.query(Warranty).filter(Warranty.asset_id == asset.id).all()
    active_warranties = [w for w in warranties if w.status == "ACTIVE"]
    
    # Get repair history
    repairs = db.query(Repair).filter(Repair.asset_id == asset.id).all()
    
    # Get linked documents
    documents = []
    try:
        if hasattr(asset, 'document_id') and asset.document_id:
            doc = db.get(Document, asset.document_id)
            if doc:
                documents.append({"type": "Purchase Invoice", "title": doc.title, "id": doc.id})
    except AttributeError:
        pass  # Field doesn't exist in current schema
    
    for warranty in warranties:
        if warranty.document_id:
            doc = db.get(Document, warranty.document_id)
            if doc:
                documents.append({"type": "Warranty Document", "title": doc.title, "id": doc.id})
    
    # Determine warranty status
    warranty_status = "NO_WARRANTY"
    warranty_info = None
    
    if active_warranties:
        latest_warranty = max(active_warranties, key=lambda w: w.end_date or datetime.min)
        warranty_status = "ACTIVE"
        warranty_info = {
            "provider": latest_warranty.provider,
            "end_date": latest_warranty.end_date.isoformat() if latest_warranty.end_date else None,
            "days_remaining": (latest_warranty.end_date - datetime.utcnow()).days if latest_warranty.end_date else None,
            "terms": latest_warranty.terms,
        }
    elif warranties:
        warranty_status = "EXPIRED"
    
    # Check evidence completeness
    available_evidence = {
        "purchase_invoice": bool(hasattr(asset, 'document_id') and asset.document_id) if hasattr(asset, 'document_id') else False,
        "warranty_document": any(hasattr(w, 'document_id') and w.document_id for w in warranties),
        "serial_number": bool(asset.serial_number),
        "repair_history": len(repairs) > 0,
    }
    
    evidence_complete = all(available_evidence.values())
    
    # Generate recommendations
    recommendations = []
    if not available_evidence["purchase_invoice"]:
        recommendations.append("Upload purchase invoice for better claim support")
    if not available_evidence["warranty_document"] and warranties:
        recommendations.append("Upload warranty card or document")
    if not available_evidence["serial_number"]:
        recommendations.append("Add serial number to asset record")
    if warranty_status == "ACTIVE":
        recommendations.append("Warranty is active - you can proceed with claim")
    elif warranty_status == "EXPIRED":
        recommendations.append("Warranty has expired - claim may not be accepted")
    else:
        recommendations.append("No active warranty found - check if you have warranty documents")
    
    return {
        "asset": {
            "id": asset.id,
            "name": asset.name,
            "brand": asset.brand,
            "model": asset.model,
            "serial_number": asset.serial_number,
        },
        "warranty_status": warranty_status,
        "warranty_info": warranty_info,
        "available_evidence": available_evidence,
        "evidence_complete": evidence_complete,
        "documents": documents,
        "repair_count": len(repairs),
        "recommendations": recommendations,
        "can_generate_claim_package": evidence_complete and warranty_status == "ACTIVE",
    }