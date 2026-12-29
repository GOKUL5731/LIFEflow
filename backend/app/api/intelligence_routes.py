from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from datetime import datetime

from app.dependencies import current_user
from app.models import User
from app.database.session import get_db
from app.intelligence.predictive_service import PredictiveObligationService
from app.intelligence.shared_obligation_service import SharedObligationService
from app.intelligence.autonomous_action_service import (
    AutonomousActionService,
    ActionType,
    PermissionRequirement,
)
from app.intelligence.template_service import TemplateService
from app.intelligence.multimodal_evidence_service import MultimodalEvidenceService

router = APIRouter()


# Predictive Obligation Routes
class PredictionRequest(BaseModel):
    obligation_id: str


@router.post("/intelligence/predict/{obligation_id}")
def get_prediction(
    obligation_id: str,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    from app.models import Obligation

    obligation = db.query(Obligation).filter(
        Obligation.id == obligation_id,
        Obligation.owner_id == user.id,
    ).first()

    if not obligation:
        return {"error": "Obligation not found"}

    service = PredictiveObligationService(db, user)
    prediction = service.predict_resolution(obligation)
    recommendation = service.get_recommendation(obligation)

    return {
        "prediction": prediction,
        "recommendation": recommendation,
    }


@router.post("/intelligence/record-completion/{obligation_id}")
def record_completion(
    obligation_id: str,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    from app.models import Obligation

    obligation = db.query(Obligation).filter(
        Obligation.id == obligation_id,
        Obligation.owner_id == user.id,
    ).first()

    if not obligation:
        return {"error": "Obligation not found"}

    service = PredictiveObligationService(db, user)
    service.record_completion(obligation, datetime.utcnow())

    return {"success": True}


# Shared Obligation Routes
class CreateSharedObligationRequest(BaseModel):
    title: str
    description: Optional[str] = None
    amount: Optional[float] = None
    currency: str = "INR"
    deadline: Optional[datetime] = None
    participants: List[Dict[str, Any]]


@router.post("/intelligence/shared-obligations")
def create_shared_obligation(
    request: CreateSharedObligationRequest,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    service = SharedObligationService(db, user)
    shared_ob = service.create_shared_obligation(
        title=request.title,
        description=request.description,
        amount=request.amount,
        currency=request.currency,
        deadline=request.deadline,
        participants=request.participants,
    )
    return {"success": True, "share_code": shared_ob.share_code, "id": shared_ob.id}


@router.get("/intelligence/shared-obligations/{share_code}")
def get_shared_obligation(
    share_code: str,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    service = SharedObligationService(db, user)
    result = service.get_shared_obligation(share_code)
    return result


@router.get("/intelligence/my-shared-obligations")
def get_my_shared_obligations(
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    service = SharedObligationService(db, user)
    results = service.get_user_shared_obligations()
    return {"obligations": results}


@router.post("/intelligence/shared-obligations/{share_code}/join")
def join_shared_obligation(
    share_code: str,
    contribution: Optional[float] = None,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    service = SharedObligationService(db, user)
    result = service.join_shared_obligation(share_code, user.id, contribution)
    if result:
        return {"success": True, "id": result.id}
    return {"success": False, "error": "Failed to join"}


# Autonomous Action Routes
class ActionRequest(BaseModel):
    action_type: str
    parameters: Dict[str, Any]
    confirmed: bool = False


@router.get("/intelligence/check-permission/{action_type}")
def check_permission(
    action_type: str,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    service = AutonomousActionService(db, user)
    return service.can_execute(action_type)


@router.post("/intelligence/execute-action")
def execute_action(
    request: ActionRequest,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    service = AutonomousActionService(db, user)
    result = service.execute_action(
        request.action_type,
        request.parameters,
        request.confirmed,
    )
    return result


@router.get("/intelligence/permissions")
def get_permissions(
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    service = AutonomousActionService(db, user)
    return service.get_all_permissions()


@router.put("/intelligence/permissions/{action_field}")
def update_permission(
    action_field: str,
    permission_level: str,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    service = AutonomousActionService(db, user)
    success = service.update_permission(action_field, permission_level)
    return {"success": success}


# Template Routes
class CreateTemplateRequest(BaseModel):
    name: str
    description: Optional[str] = None
    category: str = "CUSTOM"
    steps: List[Dict[str, Any]]
    requirements: List[Dict[str, Any]]
    evidence_rules: List[Dict[str, Any]]
    reminder_rules: List[Dict[str, Any]]
    is_public: bool = False


@router.post("/intelligence/templates")
def create_template(
    request: CreateTemplateRequest,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    service = TemplateService(db, user)
    template = service.create_template(
        name=request.name,
        description=request.description,
        category=request.category,
        steps=request.steps,
        requirements=request.requirements,
        evidence_rules=request.evidence_rules,
        reminder_rules=request.reminder_rules,
        is_public=request.is_public,
    )
    return {"success": True, "id": template.id}


@router.get("/intelligence/templates")
def list_templates(
    include_public: bool = True,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    service = TemplateService(db, user)
    return {"templates": service.list_templates(include_public)}


@router.get("/intelligence/templates/{template_id}")
def get_template(
    template_id: str,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    service = TemplateService(db, user)
    return service.get_template(template_id)


@router.post("/intelligence/templates/{template_id}/apply")
def apply_template(
    template_id: str,
    obligation_title: str,
    deadline: datetime,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    service = TemplateService(db, user)
    obligation = service.apply_template(template_id, obligation_title, deadline)
    return {"success": True, "obligation_id": obligation.id}


@router.delete("/intelligence/templates/{template_id}")
def delete_template(
    template_id: str,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    service = TemplateService(db, user)
    success = service.delete_template(template_id)
    return {"success": success}


# Multimodal Evidence Routes
class EvidenceMatchRequest(BaseModel):
    evidence_id: str
    obligation_id: Optional[str] = None
    requirement_id: Optional[str] = None


@router.post("/intelligence/evidence/match")
def match_evidence(
    request: EvidenceMatchRequest,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    service = MultimodalEvidenceService(db, user)
    match = service.match_evidence(
        request.evidence_id,
        request.obligation_id,
        request.requirement_id,
    )
    return {
        "match_id": match.id,
        "match_score": match.match_score,
        "confidence": match.confidence,
        "explanation": match.explanation,
        "matched_fields": match.matched_fields_json,
        "unmatched_fields": match.unmatched_fields_json,
        "breakdown": {
            "visual": match.visual_similarity,
            "text": match.text_similarity,
            "metadata": match.metadata_similarity,
            "temporal": match.temporal_match,
            "graph": match.graph_context_score,
        },
    }


@router.post("/intelligence/evidence/verify-payment")
def verify_payment(
    expected_amount: float,
    evidence_id: str,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    service = MultimodalEvidenceService(db, user)
    return service.verify_payment(expected_amount, evidence_id)


@router.post("/intelligence/evidence/verify-asset")
def verify_asset_claim(
    asset_id: str,
    evidence_ids: List[str],
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    service = MultimodalEvidenceService(db, user)
    return service.verify_asset_claim(asset_id, evidence_ids)


# Confidence Explanation Route
@router.get("/intelligence/confidence/{object_type}/{object_id}")
def get_confidence_explanation(
    object_type: str,
    object_id: str,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    if object_type == "evidence_match":
        from app.models import EvidenceMatch

        match = db.query(EvidenceMatch).filter(
            EvidenceMatch.id == object_id,
            EvidenceMatch.owner_id == user.id,
        ).first()

        if not match:
            return {"error": "Match not found"}

        return {
            "confidence": match.confidence,
            "confidence_percent": f"{match.confidence * 100:.0f}%",
            "breakdown": {
                "visual_similarity": match.visual_similarity,
                "text_similarity": match.text_similarity,
                "metadata_similarity": match.metadata_similarity,
                "temporal_match": match.temporal_match,
                "graph_context": match.graph_context_score,
            },
            "matched_fields": match.matched_fields_json,
            "unmatched_fields": match.unmatched_fields_json,
            "explanation": match.explanation,
            "modality_weights": match.modality_weights_json,
        }

    return {"error": "Object type not supported"}


# User Settings Route
@router.get("/intelligence/settings")
def get_settings(
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    from app.models import UserSettings

    settings = db.query(UserSettings).filter(
        UserSettings.owner_id == user.id
    ).first()

    if not settings:
        settings = UserSettings(owner_id=user.id)
        db.add(settings)
        db.commit()

    return {
        "privacy_mode": settings.privacy_mode,
        "ambient_voice_enabled": settings.ambient_voice_enabled,
        "ambient_voice_auto_save": settings.ambient_voice_auto_save,
        "min_prediction_samples": settings.min_prediction_samples,
        "confidence_threshold_high": settings.confidence_threshold_high,
        "confidence_threshold_medium": settings.confidence_threshold_medium,
    }


@router.put("/intelligence/settings")
def update_settings(
    privacy_mode: Optional[str] = None,
    ambient_voice_enabled: Optional[bool] = None,
    ambient_voice_auto_save: Optional[bool] = None,
    min_prediction_samples: Optional[int] = None,
    confidence_threshold_high: Optional[float] = None,
    confidence_threshold_medium: Optional[float] = None,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    from app.models import UserSettings

    settings = db.query(UserSettings).filter(
        UserSettings.owner_id == user.id
    ).first()

    if not settings:
        settings = UserSettings(owner_id=user.id)
        db.add(settings)

    if privacy_mode is not None:
        settings.privacy_mode = privacy_mode
    if ambient_voice_enabled is not None:
        settings.ambient_voice_enabled = ambient_voice_enabled
    if ambient_voice_auto_save is not None:
        settings.ambient_voice_auto_save = ambient_voice_auto_save
    if min_prediction_samples is not None:
        settings.min_prediction_samples = min_prediction_samples
    if confidence_threshold_high is not None:
        settings.confidence_threshold_high = confidence_threshold_high
    if confidence_threshold_medium is not None:
        settings.confidence_threshold_medium = confidence_threshold_medium

    db.commit()

    return {"success": True}
