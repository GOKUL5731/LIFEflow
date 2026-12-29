from datetime import datetime
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from app.models import (
    SharedObligation,
    SharedObligationParticipant,
    User,
    Obligation,
    Evidence,
)
import secrets


class SharedObligationService:
    def __init__(self, db: Session, user: User):
        self.db = db
        self.user = user

    def create_shared_obligation(
        self,
        title: str,
        description: Optional[str],
        amount: Optional[float],
        currency: str,
        deadline: Optional[datetime],
        participants: List[Dict[str, Any]],
    ) -> SharedObligation:
        """Create a new shared obligation."""
        share_code = secrets.token_urlsafe(8)

        shared_ob = SharedObligation(
            owner_id=self.user.id,
            title=title,
            description=description,
            amount=amount,
            currency=currency,
            deadline=deadline,
            share_code=share_code,
        )
        self.db.add(shared_ob)
        self.db.flush()

        # Add owner as a participant
        owner_participant = SharedObligationParticipant(
            obligation_id=shared_ob.id,
            user_reference=self.user.id,
            role="OWNER",
            contribution=0.0,
            status="ACCEPTED",
            permissions_json={
                "view_title": True,
                "view_amount": True,
                "view_deadline": True,
                "view_contributions": True,
                "edit": True,
                "invite": True,
            },
        )
        self.db.add(owner_participant)

        # Add other participants
        for p in participants:
            participant = SharedObligationParticipant(
                obligation_id=shared_ob.id,
                user_reference=p.get("user_reference"),
                role=p.get("role", "PARTICIPANT"),
                contribution=p.get("contribution", 0.0),
                status="PENDING",
                permissions_json={
                    "view_title": True,
                    "view_amount": True,
                    "view_deadline": True,
                    "view_contributions": True,
                    "edit": False,
                    "invite": False,
                },
            )
            self.db.add(participant)

        self.db.commit()
        return shared_ob

    def get_shared_obligation(
        self, share_code: str, user_reference: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        """Get a shared obligation with privacy-scoped data."""
        shared_ob = self.db.query(SharedObligation).filter(
            SharedObligation.share_code == share_code
        ).first()

        if not shared_ob:
            return None

        # Check if user is a participant
        participant = self.db.query(SharedObligationParticipant).filter(
            SharedObligationParticipant.obligation_id == shared_ob.id,
            SharedObligationParticipant.user_reference == (user_reference or self.user.id),
        ).first()

        if not participant:
            return None

        # Return only permitted fields
        permissions = participant.permissions_json

        result = {
            "id": shared_ob.id,
            "title": shared_ob.title if permissions.get("view_title") else "Shared Obligation",
            "description": shared_ob.description if permissions.get("view_title") else None,
            "deadline": shared_ob.deadline.isoformat() if shared_ob.deadline and permissions.get("view_deadline") else None,
            "status": shared_ob.status,
            "share_code": shared_ob.share_code,
        }

        if permissions.get("view_amount"):
            result["amount"] = shared_ob.amount
            result["currency"] = shared_ob.currency

        if permissions.get("view_contributions"):
            participants = self.db.query(SharedObligationParticipant).filter(
                SharedObligationParticipant.obligation_id == shared_ob.id
            ).all()
            result["participants"] = [
                {
                    "role": p.role,
                    "contribution": p.contribution if permissions.get("view_amount") else None,
                    "status": p.status,
                }
                for p in participants
            ]

        # Get shared evidence
        evidence = self.db.query(Evidence).filter(
            Evidence.source_object_id == shared_ob.id,
            Evidence.source_object_type == "SharedObligation",
        ).all()

        result["evidence_count"] = len(evidence)

        return result

    def join_shared_obligation(
        self, share_code: str, user_reference: str, contribution: Optional[float] = None
    ) -> Optional[SharedObligation]:
        """Join an existing shared obligation."""
        shared_ob = self.db.query(SharedObligation).filter(
            SharedObligation.share_code == share_code
        ).first()

        if not shared_ob:
            return None

        # Check if already a participant
        existing = self.db.query(SharedObligationParticipant).filter(
            SharedObligationParticipant.obligation_id == shared_ob.id,
            SharedObligationParticipant.user_reference == user_reference,
        ).first()

        if existing:
            return shared_ob

        participant = SharedObligationParticipant(
            obligation_id=shared_ob.id,
            user_reference=user_reference,
            role="PARTICIPANT",
            contribution=contribution,
            status="PENDING",
            permissions_json={
                "view_title": True,
                "view_amount": True,
                "view_deadline": True,
                "view_contributions": True,
                "edit": False,
                "invite": False,
            },
        )
        self.db.add(participant)
        self.db.commit()

        return shared_ob

    def update_participant_status(
        self, obligation_id: str, user_reference: str, status: str
    ) -> bool:
        """Update a participant's status."""
        participant = self.db.query(SharedObligationParticipant).filter(
            SharedObligationParticipant.obligation_id == obligation_id,
            SharedObligationParticipant.user_reference == user_reference,
        ).first()

        if not participant:
            return False

        participant.status = status
        self.db.commit()
        return True

    def add_evidence_to_shared(
        self, obligation_id: str, evidence_id: str
    ) -> bool:
        """Link evidence to a shared obligation."""
        evidence = self.db.query(Evidence).filter(Evidence.id == evidence_id).first()
        if not evidence:
            return False

        evidence.source_object_id = obligation_id
        evidence.source_object_type = "SharedObligation"
        self.db.commit()
        return True

    def get_user_shared_obligations(self) -> List[Dict[str, Any]]:
        """Get all shared obligations for the current user."""
        participants = self.db.query(SharedObligationParticipant).filter(
            SharedObligationParticipant.user_reference == self.user.id
        ).all()

        results = []
        for p in participants:
            shared_ob = self.db.query(SharedObligation).filter(
                SharedObligation.id == p.obligation_id
            ).first()
            if shared_ob:
                result = self.get_shared_obligation(shared_ob.share_code, self.user.id)
                if result:
                    results.append(result)

        return results
