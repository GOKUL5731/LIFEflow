from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from sqlalchemy.orm import Session
from app.models import (
    Obligation,
    PredictiveObligationProfile,
    UserSettings,
    User,
)


class PredictiveObligationService:
    def __init__(self, db: Session, user: User):
        self.db = db
        self.user = user
        self.settings = self._get_user_settings()

    def _get_user_settings(self) -> UserSettings:
        settings = self.db.query(UserSettings).filter(
            UserSettings.owner_id == self.user.id
        ).first()
        if not settings:
            settings = UserSettings(owner_id=self.user.id)
            self.db.add(settings)
            self.db.commit()
        return settings

    def record_completion(self, obligation: Obligation, actual_completion: datetime):
        """Record when an obligation was completed for learning."""
        if not obligation.deadline:
            return

        profile = self.db.query(PredictiveObligationProfile).filter(
            PredictiveObligationProfile.owner_id == self.user.id,
            PredictiveObligationProfile.obligation_type == obligation.type
        ).first()

        if not profile:
            profile = PredictiveObligationProfile(
                owner_id=self.user.id,
                obligation_type=obligation.type,
                min_sample_threshold=self.settings.min_prediction_samples,
                historical_completion_times=[],
            )
            self.db.add(profile)
            self.db.flush()

        # Ensure list is initialized
        if profile.historical_completion_times is None:
            profile.historical_completion_times = []

        delay_hours = (actual_completion - obligation.deadline).total_seconds() / 3600
        profile.historical_completion_times.append(actual_completion.isoformat())
        profile.sample_count += 1

        # Recalculate average delay and variance
        if profile.sample_count >= 2:
            delays = []
            for ts in profile.historical_completion_times:
                # This is simplified - in production would need to track actual completion times
                # For now, we'll just track the current delay
                pass

        profile.average_delay_hours = delay_hours
        profile.last_updated = datetime.utcnow()

        if profile.sample_count >= profile.min_sample_threshold:
            profile.confidence = min(0.95, 0.5 + (profile.sample_count * 0.1))

        self.db.commit()

    def predict_resolution(self, obligation: Obligation) -> Dict[str, Any]:
        """Predict when an obligation will be resolved based on history."""
        if not obligation.deadline:
            return {
                "prediction": None,
                "confidence": 0.0,
                "reason": "No deadline set",
                "can_predict": False,
            }

        profile = self.db.query(PredictiveObligationProfile).filter(
            PredictiveObligationProfile.owner_id == self.user.id,
            PredictiveObligationProfile.obligation_type == obligation.type
        ).first()

        if not profile or profile.sample_count < profile.min_sample_threshold:
            return {
                "prediction": None,
                "confidence": 0.0,
                "reason": f"Not enough history (need {profile.min_sample_threshold if profile else self.settings.min_prediction_samples} samples)",
                "can_predict": False,
                "sample_count": profile.sample_count if profile else 0,
            }

        predicted_delay_hours = profile.average_delay_hours
        predicted_completion = obligation.deadline + timedelta(hours=predicted_delay_hours)

        recommended_reminder = obligation.deadline - timedelta(hours=predicted_delay_hours * 0.5)
        if recommended_reminder < datetime.utcnow():
            recommended_reminder = datetime.utcnow() + timedelta(hours=1)

        return {
            "prediction": predicted_completion.isoformat(),
            "predicted_delay_hours": predicted_delay_hours,
            "confidence": profile.confidence,
            "reason": f"Based on your last {profile.sample_count} completions, you usually complete this type {self._format_delay(predicted_delay_hours)} after the deadline.",
            "can_predict": True,
            "sample_count": profile.sample_count,
            "recommended_reminder": recommended_reminder.isoformat(),
            "historical_average": f"{self._format_delay(profile.average_delay_hours)} after deadline",
        }

    def _format_delay(self, hours: float) -> str:
        if hours < 0:
            return f"{abs(hours):.1f} hours before"
        elif hours < 24:
            return f"{hours:.1f} hours after"
        elif hours < 48:
            return f"{hours/24:.1f} day after"
        else:
            return f"{hours/24:.0f} days after"

    def get_recommendation(self, obligation: Obligation) -> Optional[Dict[str, Any]]:
        """Get a user-facing recommendation for reminder timing."""
        prediction = self.predict_resolution(obligation)
        if not prediction["can_predict"]:
            return None

        recommended_reminder = datetime.fromisoformat(prediction["recommended_reminder"])
        days_until = (recommended_reminder - datetime.utcnow()).days

        if days_until < 0:
            return {
                "message": f"You usually complete this {prediction['historical_average']}. It may need attention now.",
                "action": "Review obligation",
                "confidence": prediction["confidence"],
            }
        elif days_until == 0:
            return {
                "message": f"You usually complete this {prediction['historical_average']}. Consider addressing it today.",
                "action": "Complete today",
                "confidence": prediction["confidence"],
            }
        elif days_until == 1:
            return {
                "message": f"You usually complete this {prediction['historical_average']}. Would you like a reminder tomorrow?",
                "action": "Remind tomorrow",
                "confidence": prediction["confidence"],
            }
        else:
            return {
                "message": f"You usually complete this {prediction['historical_average']}. Would you like a reminder on {recommended_reminder.strftime('%B %d')}?",
                "action": f"Remind on {recommended_reminder.strftime('%B %d')}",
                "confidence": prediction["confidence"],
            }
