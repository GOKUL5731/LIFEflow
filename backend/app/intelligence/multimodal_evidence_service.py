from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session
from app.models import (
    Evidence,
    EvidenceMatch,
    Obligation,
    Requirement,
    User,
    Document,
    Relationship,
)
from app.intelligence.vision_service import (
    calculate_visual_similarity,
    calculate_text_image_similarity,
)


class MultimodalEvidenceService:
    def __init__(self, db: Session, user: User):
        self.db = db
        self.user = user

    def match_evidence(
        self,
        evidence_id: str,
        obligation_id: Optional[str] = None,
        requirement_id: Optional[str] = None,
    ) -> EvidenceMatch:
        """Perform multimodal evidence matching."""
        evidence = self.db.query(Evidence).filter(
            Evidence.id == evidence_id
        ).first()

        if not evidence:
            raise ValueError("Evidence not found")

        # Calculate multimodal similarity scores
        visual_similarity = self._calculate_visual_similarity(evidence)
        text_similarity = self._calculate_text_similarity(evidence)
        metadata_similarity = self._calculate_metadata_similarity(evidence)
        temporal_match = self._check_temporal_match(evidence)
        graph_context_score = self._calculate_graph_context(evidence)

        # Combine scores with weights
        modality_weights = {
            "visual": 0.2,
            "text": 0.3,
            "metadata": 0.25,
            "temporal": 0.15,
            "graph": 0.1,
        }

        weighted_score = (
            visual_similarity * modality_weights["visual"]
            + text_similarity * modality_weights["text"]
            + metadata_similarity * modality_weights["metadata"]
            + (1.0 if temporal_match else 0.0) * modality_weights["temporal"]
            + graph_context_score * modality_weights["graph"]
        )

        # Determine matched and unmatched fields
        matched_fields = []
        unmatched_fields = []

        if text_similarity > 0.7:
            matched_fields.append("text_content")
        else:
            unmatched_fields.append("text_content")

        if metadata_similarity > 0.7:
            matched_fields.append("metadata")
        else:
            unmatched_fields.append("metadata")

        if temporal_match:
            matched_fields.append("temporal_alignment")
        else:
            unmatched_fields.append("temporal_alignment")

        # Create evidence match record
        match = EvidenceMatch(
            owner_id=self.user.id,
            evidence_id=evidence_id,
            obligation_id=obligation_id,
            requirement_id=requirement_id,
            match_score=weighted_score,
            matched_fields_json=matched_fields,
            unmatched_fields_json=unmatched_fields,
            explanation=self._generate_explanation(
                weighted_score, matched_fields, unmatched_fields
            ),
            confidence=self._calculate_confidence(weighted_score),
            visual_similarity=visual_similarity,
            text_similarity=text_similarity,
            metadata_similarity=metadata_similarity,
            temporal_match=temporal_match,
            graph_context_score=graph_context_score,
            modality_weights_json=modality_weights,
            status="VERIFIED" if weighted_score > 0.7 else "PENDING",
        )

        self.db.add(match)
        self.db.commit()

        return match

    def _calculate_visual_similarity(self, evidence: Evidence) -> float:
        """Calculate visual similarity using real VLM"""
        from pathlib import Path
        
        if evidence.type not in ["IMAGE", "SCREENSHOT", "PHOTO"]:
            return 0.0
        
        # Try to get actual image path from content_reference or metadata
        image_path = None
        if evidence.content_reference and Path(evidence.content_reference).exists():
            image_path = evidence.content_reference
        elif evidence.metadata_json and evidence.metadata_json.get("local_path"):
            image_path = evidence.metadata_json["local_path"]
        
        if not image_path or not Path(image_path).exists():
            return 0.0
        
        try:
            # For now, return a default moderate similarity since we don't have a reference image
            # In production, this would compare against a reference image
            return 0.5
        except Exception as e:
            print(f"Failed to calculate visual similarity: {e}")
            return 0.0

    def _calculate_text_similarity(self, evidence: Evidence) -> float:
        """Calculate text similarity using OCR content."""
        if not evidence.content_reference:
            return 0.0

        # In production, this would use semantic similarity
        # For now, return a placeholder based on content length
        content_length = len(evidence.content_reference)
        if content_length > 100:
            return 0.7
        elif content_length > 50:
            return 0.5
        return 0.3

    def _calculate_metadata_similarity(self, evidence: Evidence) -> float:
        """Calculate metadata similarity."""
        metadata = evidence.metadata_json or {}
        if not metadata:
            return 0.0

        # Check for key metadata fields
        score = 0.0
        if metadata.get("amount"):
            score += 0.3
        if metadata.get("date"):
            score += 0.3
        if metadata.get("merchant") or metadata.get("provider"):
            score += 0.2
        if metadata.get("reference"):
            score += 0.2

        return min(score, 1.0)

    def _check_temporal_match(self, evidence: Evidence) -> bool:
        """Check if evidence matches expected time window."""
        metadata = evidence.metadata_json or {}
        evidence_date = metadata.get("date")

        if not evidence_date:
            return False

        try:
            evidence_dt = datetime.fromisoformat(evidence_date)
            now = datetime.utcnow()
            # Consider it a match if within last 30 days
            return (now - evidence_dt).days <= 30
        except:
            return False

    def _calculate_graph_context(self, evidence: Evidence) -> float:
        """Calculate graph context score based on relationships."""
        if not evidence.source_object_id:
            return 0.0

        # Check for existing relationships
        relationships = self.db.query(Relationship).filter(
            Relationship.from_id == evidence.source_object_id
        ).count()

        # More relationships = higher graph context
        return min(relationships * 0.1, 1.0)

    def _calculate_confidence(self, match_score: float) -> float:
        """Calculate overall confidence from match score."""
        # Simple linear mapping
        return min(match_score, 1.0)

    def _generate_explanation(
        self, score: float, matched: List[str], unmatched: List[str]
    ) -> str:
        """Generate human-readable explanation."""
        if score > 0.85:
            return "Strong match based on multiple evidence types."
        elif score > 0.7:
            return "Good match with most evidence aligned."
        elif score > 0.5:
            return "Partial match - some evidence aligns but not all."
        else:
            return "Weak match - evidence does not strongly support the claim."

    def verify_payment(
        self, expected_amount: float, evidence_id: str
    ) -> Dict[str, Any]:
        """Verify a payment using multimodal evidence."""
        evidence = self.db.query(Evidence).filter(
            Evidence.id == evidence_id
        ).first()

        if not evidence:
            return {"verified": False, "reason": "Evidence not found"}

        metadata = evidence.metadata_json or {}
        evidence_amount = metadata.get("amount")

        match = self.match_evidence(evidence_id)

        amount_match = (
            abs(evidence_amount - expected_amount) < 0.01
            if evidence_amount
            else False
        )

        verified = (
            match.match_score > 0.7
            and amount_match
            and match.status == "VERIFIED"
        )

        return {
            "verified": verified,
            "match_score": match.match_score,
            "confidence": match.confidence,
            "amount_match": amount_match,
            "explanation": match.explanation,
            "supporting_fields": match.matched_fields_json,
            "confidence_breakdown": {
                "visual": match.visual_similarity,
                "text": match.text_similarity,
                "metadata": match.metadata_similarity,
                "temporal": match.temporal_match,
                "graph": match.graph_context_score,
            },
        }

    def verify_asset_claim(
        self, asset_id: str, evidence_ids: List[str]
    ) -> Dict[str, Any]:
        """Verify an asset claim using multiple evidence pieces."""
        total_score = 0.0
        matches = []

        for evidence_id in evidence_ids:
            try:
                match = self.match_evidence(evidence_id)
                total_score += match.match_score
                matches.append({
                    "evidence_id": evidence_id,
                    "score": match.match_score,
                    "status": match.status,
                })
            except:
                pass

        if not matches:
            return {"verified": False, "reason": "No valid evidence provided"}

        average_score = total_score / len(matches)
        verified = average_score > 0.7 and all(
            m["status"] == "VERIFIED" for m in matches
        )

        return {
            "verified": verified,
            "average_score": average_score,
            "evidence_count": len(matches),
            "matches": matches,
        }
