from datetime import datetime
from sqlalchemy.orm import Session
from typing import List, Dict, Any, Optional

from app.common.enums import TaskStatus
from app.models import Evidence, Relationship, Task, User, Obligation, Asset, Document, Bill, Expense
from app.tasks.service import transition_task


def add_evidence(db: Session, user: User, evidence_type: str, source_object: str, confidence: float = 0.0) -> Evidence:
    evidence = Evidence(owner_id=user.id, evidence_type=evidence_type, source_object=source_object, confidence=confidence)
    db.add(evidence)
    db.flush()
    pending_tasks = db.query(Task).filter(Task.owner_id == user.id, Task.status.in_([TaskStatus.PENDING, TaskStatus.IN_PROGRESS, TaskStatus.PARTIAL])).all()
    best: tuple[Task, float] | None = None
    text = source_object.lower()
    for task in pending_tasks:
        overlap = set(task.title.lower().split()) & set(text.split())
        score = min(0.99, confidence + (len(overlap) * 0.12))
        if overlap and (best is None or score > best[1]):
            best = (task, score)
    if best:
        task, score = best
        evidence.matched_object = task.id
        evidence.confidence = score
        db.add(Relationship(owner_id=user.id, from_type="Evidence", from_id=evidence.id, to_type="Task", to_id=task.id, relationship_type="SUPPORTS_COMPLETION", confidence=score))
        if score >= 0.85:
            transition_task(db, user, task, TaskStatus.COMPLETED, "Evidence matched above completion threshold.")
        else:
            transition_task(db, user, task, TaskStatus.IN_PROGRESS, "Evidence may relate to this task but requires confirmation.")
    db.commit()
    db.refresh(evidence)
    return evidence


class EvidenceGraph:
    """Build and query the personal life graph for evidence relationships."""
    
    @staticmethod
    def build_graph(db: Session, user: User) -> Dict[str, Any]:
        """
        Build a comprehensive evidence graph for the user.
        
        Returns a structured graph showing relationships between documents, tasks, assets, bills, etc.
        """
        graph = {
            "nodes": [],
            "edges": [],
            "components": {}
        }
        
        # Get all user's key objects
        documents = db.query(Document).filter(Document.owner_id == user.id, Document.lifecycle_status == "ACTIVE").all()
        tasks = db.query(Task).filter(Task.owner_id == user.id).all()
        assets = db.query(Asset).filter(Asset.owner_id == user.id).all()
        bills = db.query(Bill).filter(Bill.owner_id == user.id).all()
        expenses = db.query(Expense).filter(Expense.owner_id == user.id).all()
        obligations = db.query(Obligation).filter(Obligation.owner_id == user.id).all()
        
        # Add nodes
        for doc in documents:
            graph["nodes"].append({
                "id": doc.id,
                "type": "Document",
                "label": doc.title,
                "subtype": doc.type,
                "created_at": doc.created_at.isoformat()
            })
            
        for task in tasks:
            graph["nodes"].append({
                "id": task.id,
                "type": "Task",
                "label": task.title,
                "status": task.status,
                "due_at": task.due_at.isoformat() if task.due_at else None
            })
            
        for asset in assets:
            graph["nodes"].append({
                "id": asset.id,
                "type": "Asset",
                "label": asset.name,
                "category": asset.category,
                "purchase_price": asset.purchase_price
            })
            
        for bill in bills:
            graph["nodes"].append({
                "id": bill.id,
                "type": "Bill",
                "label": f"{bill.provider} - ${bill.amount}",
                "status": bill.status,
                "due_date": bill.due_date.isoformat() if bill.due_date else None
            })
            
        for expense in expenses:
            graph["nodes"].append({
                "id": expense.id,
                "type": "Expense",
                "label": f"{expense.merchant} - ${expense.amount}",
                "category": expense.category,
                "date": expense.transaction_date.isoformat() if expense.transaction_date else None
            })
            
        for obligation in obligations:
            graph["nodes"].append({
                "id": obligation.id,
                "type": "Obligation",
                "label": obligation.title,
                "status": obligation.status,
                "deadline": obligation.deadline.isoformat() if obligation.deadline else None
            })
        
        # Add relationships from database
        relationships = db.query(Relationship).filter(Relationship.owner_id == user.id).all()
        for rel in relationships:
            graph["edges"].append({
                "from": rel.from_id,
                "to": rel.to_id,
                "type": rel.relationship_type,
                "confidence": rel.confidence
            })
        
        # Build inferred relationships
        # Task -> Obligation
        for task in tasks:
            if task.obligation_id:
                graph["edges"].append({
                    "from": task.id,
                    "to": task.obligation_id,
                    "type": "FULFILLS",
                    "confidence": 1.0
                })
        
        # Expense -> Bill (if linked)
        for expense in expenses:
            if expense.linked_bill_id:
                graph["edges"].append({
                    "from": expense.id,
                    "to": expense.linked_bill_id,
                    "type": "PAYS",
                    "confidence": 1.0
                })
        
        # Bill -> Expense (if linked)
        for bill in bills:
            if bill.linked_expense_id:
                graph["edges"].append({
                    "from": bill.linked_expense_id,
                    "to": bill.id,
                    "type": "PAYS",
                    "confidence": 1.0
                })
        
        # Document -> Source relationships
        for doc in documents:
            if doc.source_id:
                graph["edges"].append({
                    "from": doc.source_id,
                    "to": doc.id,
                    "type": "GENERATED",
                    "confidence": 1.0
                })
        
        # Asset groupings
        asset_components = {}
        for asset in assets:
            asset_components[asset.id] = {
                "asset": asset.id,
                "documents": [],
                "expenses": [],
                "warranties": []
            }
        
        # Link documents to assets (via metadata or classification)
        for doc in documents:
            if doc.type in ["Receipt", "Invoice", "Warranty"]:
                # Try to find related asset by amount or merchant
                for asset in assets:
                    if abs(asset.purchase_price - doc.metadata_json.get("extracted_fields", {}).get("amount", 0)) < 1.0:
                        asset_components[asset.id]["documents"].append(doc.id)
                        graph["edges"].append({
                            "from": doc.id,
                            "to": asset.id,
                            "type": "DOCUMENTS",
                            "confidence": 0.7
                        })
        
        graph["components"]["assets"] = asset_components
        
        return graph
    
    @staticmethod
    def get_related_objects(db: Session, user: User, object_id: str, object_type: str) -> Dict[str, Any]:
        """
        Get all objects related to a given object in the evidence graph.
        
        Returns related objects organized by relationship type.
        """
        related = {
            "direct": [],
            "indirect": [],
            "paths": []
        }
        
        # Get direct relationships
        direct_rels = db.query(Relationship).filter(
            Relationship.owner_id == user.id,
            (Relationship.from_id == object_id) | (Relationship.to_id == object_id)
        ).all()
        
        for rel in direct_rels:
            other_id = rel.to_id if rel.from_id == object_id else rel.from_id
            related["direct"].append({
                "id": other_id,
                "relationship": rel.relationship_type,
                "confidence": rel.confidence
            })
        
        # Get the related objects' details
        for item in related["direct"]:
            if item["id"].startswith(("doc", "8")):  # Document IDs
                obj = db.get(Document, item["id"])
                if obj:
                    item["details"] = {"title": obj.title, "type": obj.type}
            elif item["id"].startswith(("task", "9")):  # Task IDs
                obj = db.get(Task, item["id"])
                if obj:
                    item["details"] = {"title": obj.title, "status": obj.status}
        
        return related


class EvidenceVerifier:
    """Verify completion of obligations using evidence matching."""
    
    @staticmethod
    def verify_obligation_completion(db: Session, user: User, obligation_id: str) -> Dict[str, Any]:
        """
        Verify if an obligation is complete based on available evidence.
        
        Returns verification result with confidence and supporting evidence.
        """
        obligation = db.get(Obligation, obligation_id)
        if not obligation or obligation.owner_id != user.id:
            return {"error": "Obligation not found"}
        
        result = {
            "obligation_id": obligation_id,
            "status": obligation.status,
            "completion_confidence": obligation.completion_confidence,
            "evidence_found": [],
            "missing_evidence": [],
            "verification_result": "UNKNOWN"
        }
        
        # Get related evidence
        evidence = db.query(Evidence).filter(
            Evidence.owner_id == user.id,
            Evidence.matched_object == obligation_id
        ).all()
        
        for ev in evidence:
            result["evidence_found"].append({
                "id": ev.id,
                "type": ev.evidence_type,
                "confidence": ev.confidence,
                "content": ev.source_object[:100]  # Truncated content
            })
        
        # Check required evidence
        if obligation.required_evidence_json:
            for required_type in obligation.required_evidence_json:
                found = any(ev.evidence_type == required_type for ev in evidence)
                if not found:
                    result["missing_evidence"].append(required_type)
        
        # Calculate overall completion confidence
        if result["evidence_found"]:
            avg_confidence = sum(ev["confidence"] for ev in result["evidence_found"]) / len(result["evidence_found"])
            result["completion_confidence"] = max(result["completion_confidence"], avg_confidence)
        
        # Determine verification result
        if result["completion_confidence"] >= 0.9:
            result["verification_result"] = "COMPLETE"
        elif result["completion_confidence"] >= 0.7:
            result["verification_result"] = "LIKELY_COMPLETE"
        elif result["completion_confidence"] >= 0.4:
            result["verification_result"] = "PARTIAL"
        else:
            result["verification_result"] = "INSUFFICIENT_EVIDENCE"
        
        return result
    
    @staticmethod
    def verify_payment_completion(db: Session, user: User, bill_id: str) -> Dict[str, Any]:
        """
        Verify if a bill has been paid by matching with expenses.
        
        Returns payment verification result.
        """
        bill = db.get(Bill, bill_id)
        if not bill or bill.owner_id != user.id:
            return {"error": "Bill not found"}
        
        result = {
            "bill_id": bill_id,
            "provider": bill.provider,
            "amount": bill.amount,
            "due_date": bill.due_date.isoformat() if bill.due_date else None,
            "current_status": bill.status,
            "payment_verified": False,
            "matching_expenses": [],
            "confidence": 0.0
        }
        
        # If already marked as paid with linked expense
        if bill.status == "PAID" and bill.linked_expense_id:
            expense = db.get(Expense, bill.linked_expense_id)
            if expense:
                result["payment_verified"] = True
                result["confidence"] = bill.payment_match_confidence or 1.0
                result["matching_expenses"].append({
                    "id": expense.id,
                    "amount": expense.amount,
                    "date": expense.transaction_date.isoformat() if expense.transaction_date else None,
                    "merchant": expense.merchant
                })
                return result
        
        # Search for potential matching expenses
        expenses = db.query(Expense).filter(
            Expense.owner_id == user.id,
            Expense.linked_bill_id.is_(None)
        ).all()
        
        for expense in expenses:
            # Match by amount (with some tolerance)
            if abs(expense.amount - bill.amount) < 0.01:  # Exact match
                match_confidence = 0.95
            elif abs(expense.amount - bill.amount) < 1.0:  # Close match
                match_confidence = 0.7
            else:
                match_confidence = 0.0
            
            # Match by merchant/provider
            if expense.merchant and bill.provider and expense.merchant.lower() in bill.provider.lower():
                match_confidence += 0.15
            
            # Match by date proximity
            if expense.transaction_date and bill.due_date:
                days_diff = abs((expense.transaction_date - bill.due_date).days)
                if days_diff <= 7:
                    match_confidence += 0.1
                elif days_diff <= 30:
                    match_confidence += 0.05
            
            if match_confidence >= 0.7:
                result["matching_expenses"].append({
                    "id": expense.id,
                    "amount": expense.amount,
                    "date": expense.transaction_date.isoformat() if expense.transaction_date else None,
                    "merchant": expense.merchant,
                    "match_confidence": min(match_confidence, 1.0)
                })
        
        if result["matching_expenses"]:
            best_match = max(result["matching_expenses"], key=lambda x: x["match_confidence"])
            result["confidence"] = best_match["match_confidence"]
            result["payment_verified"] = result["confidence"] >= 0.85
        
        return result
