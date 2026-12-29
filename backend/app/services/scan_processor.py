from datetime import datetime
from sqlalchemy.orm import Session
from app.models import User, Document, Source, Asset, Expense, Warranty, Bill, Task
from app.common.enums import SourceType, LifecycleStatus
from app.extraction.service import classify_document_text, extract_document_fields
from app.finance.service import (
    create_asset_from_receipt,
    create_expense_from_receipt,
    create_warranty_from_receipt,
    create_bill_from_extraction,
)
from app.tasks.service import create_task
from app.temporal.service import understand_time
from app.storage.filesystem import sha256_bytes


class ScanProcessor:
    """Process scanned documents and take appropriate actions based on classification."""
    
    @staticmethod
    async def process_scan_result(
        db: Session,
        user: User,
        text: str,
        filename: str,
        document: Document,
        source: Source
    ) -> dict:
        """
        Process a scanned document and take appropriate actions.
        
        Returns a dictionary with actions taken and recommendations.
        """
        classification = classify_document_text(text, filename)
        fields = extract_document_fields(text, classification["document_type"])
        
        result = {
            "document_type": classification["document_type"],
            "confidence": classification["confidence"],
            "extracted_fields": fields,
            "actions_taken": [],
            "recommendations": [],
            "created_objects": {}
        }
        
        # Process based on document type
        if classification["document_type"] == "Certificate":
            result["actions_taken"].append("Certificate indexed and stored")
            result["recommendations"].append("Consider adding to certificate vault")
            
        elif classification["document_type"] == "Receipt":
            # Try to create expense and asset
            try:
                from app.finance.receipt_processor import ReceiptExtraction, extract_receipt
                receipt_data = extract_receipt(text, filename)
                
                # Create expense
                expense, duplicate_info = create_expense_from_receipt(
                    db, user, receipt_data, source, document.id
                )
                if expense:
                    result["actions_taken"].append("Expense created from receipt")
                    result["created_objects"]["expense_id"] = expense.id
                elif duplicate_info:
                    result["recommendations"].append(f"Possible duplicate expense detected: {duplicate_info}")
                
                # Suggest asset creation for durable goods
                if receipt_data.total > 1000:  # Threshold for asset consideration
                    result["recommendations"].append("Consider creating asset for this purchase")
                    result["recommendations"].append("Check if warranty information is available")
                    
            except Exception as e:
                result["recommendations"].append(f"Could not auto-create expense: {str(e)}")
                
        elif classification["document_type"] == "Bill":
            # Create bill and expense
            try:
                if "amount" in fields and "merchant" in fields:
                    bill = create_bill_from_extraction(
                        db, user,
                        provider=fields["merchant"],
                        amount=fields["amount"],
                        bill_number=fields.get("invoice_number"),
                        due_date=None,  # Would need date parsing
                        category="utilities"
                    )
                    result["actions_taken"].append("Bill created from document")
                    result["created_objects"]["bill_id"] = bill.id
                    
                    # Also create expense
                    expense = create_expense(
                        db, user,
                        amount=fields["amount"],
                        merchant=fields["merchant"],
                        category="utilities"
                    )
                    result["actions_taken"].append("Expense created from bill")
                    result["created_objects"]["expense_id"] = expense.id
                    
                    result["recommendations"].append("Set up payment reminder if due date is available")
                    
            except Exception as e:
                result["recommendations"].append(f"Could not auto-create bill: {str(e)}")
                
        elif classification["document_type"] == "Warranty":
            # Try to link to existing asset or create warranty
            result["recommendations"].append("Warranty detected - link to asset for tracking")
            result["recommendations"].append("Set up warranty expiry reminder")
            
            if "serial_number" in fields:
                result["recommendations"].append(f"Serial number found: {fields['serial_number']}")
                
        elif classification["document_type"] == "Education":
            result["actions_taken"].append("Education document indexed")
            result["recommendations"].append("Add to education records")
            
        elif classification["document_type"] == "Identity":
            result["actions_taken"].append("Identity document indexed")
            result["recommendations"].append("Store securely in identity vault")
            
        elif classification["document_type"] == "Notice":
            # Check for deadlines or action items
            temporal_result = understand_time(text)
            if temporal_result.due_at:
                task = create_task(
                    db, user,
                    f"Notice: {filename}",
                    text,
                    temporal_result.due_at,
                    source,
                    confidence=classification["confidence"]
                )
                result["actions_taken"].append("Task created from notice deadline")
                result["created_objects"]["task_id"] = task.id
            else:
                result["recommendations"].append("Review notice for required actions")
                
        elif classification["document_type"] == "Task":
            # This is likely a to-do list or task document
            lines = text.split('\n')
            tasks_created = 0
            for line in lines:
                line = line.strip()
                if len(line) > 3 and not line.startswith('#'):  # Skip comments and very short lines
                    try:
                        temporal_result = understand_time(line)
                        task = create_task(
                            db, user,
                            line[:100],  # Truncate long titles
                            f"From scanned document: {filename}",
                            temporal_result.due_at,
                            source,
                            confidence=0.6
                        )
                        tasks_created += 1
                        result["created_objects"]["task_ids"] = result["created_objects"].get("task_ids", [])
                        result["created_objects"]["task_ids"].append(task.id)
                    except:
                        pass  # Skip lines that can't be parsed as tasks
            
            if tasks_created > 0:
                result["actions_taken"].append(f"Created {tasks_created} tasks from document")
            else:
                result["recommendations"].append("Review document content for action items")
                
        else:
            result["recommendations"].append("Document type unclear - review manually")
            
        return result


class DocumentQualityChecker:
    """Check document quality for OCR and processing."""
    
    @staticmethod
    def check_quality(text: str, filename: str) -> dict:
        """
        Check the quality of extracted text.
        
        Returns quality assessment with recommendations.
        """
        quality_result = {
            "status": "unknown",
            "confidence": 0.0,
            "issues": [],
            "recommendations": []
        }
        
        if not text or len(text.strip()) < 10:
            quality_result["status"] = "poor"
            quality_result["confidence"] = 0.1
            quality_result["issues"].append("Very little or no text extracted")
            quality_result["recommendations"].append("Document may be image-heavy or poor quality")
            quality_result["recommendations"].append("Try rescanning with higher resolution")
            return quality_result
        
        # Check for common OCR issues
        word_count = len(text.split())
        if word_count < 5:
            quality_result["status"] = "poor"
            quality_result["confidence"] = 0.3
            quality_result["issues"].append("Very few words detected")
            quality_result["recommendations"].append("Document may be partially processed")
        elif word_count < 20:
            quality_result["status"] = "fair"
            quality_result["confidence"] = 0.5
            quality_result["issues"].append("Limited text content")
            quality_result["recommendations"].append("Document may be a form or receipt")
        else:
            quality_result["status"] = "good"
            quality_result["confidence"] = 0.8
            
        # Check for common OCR artifacts
        ocr_artifacts = ['|', '[', ']', '{', '}', '~', '^', '\\']
        artifact_count = sum(text.count(char) for char in ocr_artifacts)
        if artifact_count > word_count * 0.1:  # More than 10% artifacts
            quality_result["confidence"] -= 0.2
            quality_result["issues"].append("Possible OCR artifacts detected")
            quality_result["recommendations"].append("Some characters may be misinterpreted")
            
        # Check for gibberish (high ratio of special characters)
        special_chars = sum(1 for c in text if not c.isalnum() and not c.isspace())
        if special_chars > len(text) * 0.3:
            quality_result["confidence"] -= 0.1
            quality_result["issues"].append("High ratio of special characters")
            
        return quality_result