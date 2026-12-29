from datetime import datetime
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from app.models import (
    ObligationTemplate,
    TemplateStep,
    TemplateRequirement,
    TemplateEvidenceRule,
    TemplateReminderRule,
    Obligation,
    Task,
    Requirement,
    User,
)


class TemplateService:
    def __init__(self, db: Session, user: User):
        self.db = db
        self.user = user

    def create_template(
        self,
        name: str,
        description: Optional[str],
        category: str,
        steps: List[Dict[str, Any]],
        requirements: List[Dict[str, Any]],
        evidence_rules: List[Dict[str, Any]],
        reminder_rules: List[Dict[str, Any]],
        is_public: bool = False,
    ) -> ObligationTemplate:
        """Create a new obligation template."""
        template = ObligationTemplate(
            owner_id=self.user.id,
            name=name,
            description=description,
            category=category,
            is_public=is_public,
        )
        self.db.add(template)
        self.db.flush()

        for step_data in steps:
            step = TemplateStep(
                template_id=template.id,
                step_number=step_data.get("step_number", 0),
                title=step_data.get("title"),
                description=step_data.get("description"),
                estimated_duration_hours=step_data.get("estimated_duration_hours"),
            )
            self.db.add(step)

        for req_data in requirements:
            req = TemplateRequirement(
                template_id=template.id,
                title=req_data.get("title"),
                required=req_data.get("required", True),
                weight=req_data.get("weight", 1.0),
            )
            self.db.add(req)

        for rule_data in evidence_rules:
            rule = TemplateEvidenceRule(
                template_id=template.id,
                evidence_type=rule_data.get("evidence_type"),
                required=rule_data.get("required", True),
            )
            self.db.add(rule)

        for rule_data in reminder_rules:
            rule = TemplateReminderRule(
                template_id=template.id,
                days_before_deadline=rule_data.get("days_before_deadline", 7),
                message_template=rule_data.get("message_template", "Reminder: {title} due in {days} days"),
            )
            self.db.add(rule)

        self.db.commit()
        return template

    def get_template(self, template_id: str) -> Optional[Dict[str, Any]]:
        """Get a template with all its components."""
        template = self.db.query(ObligationTemplate).filter(
            ObligationTemplate.id == template_id
        ).first()

        if not template:
            return None

        # Check permission
        if template.owner_id != self.user.id and not template.is_public:
            return None

        steps = self.db.query(TemplateStep).filter(
            TemplateStep.template_id == template_id
        ).order_by(TemplateStep.step_number).all()

        requirements = self.db.query(TemplateRequirement).filter(
            TemplateRequirement.template_id == template_id
        ).all()

        evidence_rules = self.db.query(TemplateEvidenceRule).filter(
            TemplateEvidenceRule.template_id == template_id
        ).all()

        reminder_rules = self.db.query(TemplateReminderRule).filter(
            TemplateReminderRule.template_id == template_id
        ).all()

        return {
            "id": template.id,
            "name": template.name,
            "description": template.description,
            "category": template.category,
            "is_public": template.is_public,
            "usage_count": template.usage_count,
            "steps": [
                {
                    "step_number": s.step_number,
                    "title": s.title,
                    "description": s.description,
                    "estimated_duration_hours": s.estimated_duration_hours,
                }
                for s in steps
            ],
            "requirements": [
                {
                    "title": r.title,
                    "required": r.required,
                    "weight": r.weight,
                }
                for r in requirements
            ],
            "evidence_rules": [
                {
                    "evidence_type": e.evidence_type,
                    "required": e.required,
                }
                for e in evidence_rules
            ],
            "reminder_rules": [
                {
                    "days_before_deadline": r.days_before_deadline,
                    "message_template": r.message_template,
                }
                for r in reminder_rules
            ],
        }

    def list_templates(self, include_public: bool = True) -> List[Dict[str, Any]]:
        """List available templates."""
        query = self.db.query(ObligationTemplate).filter(
            (ObligationTemplate.owner_id == self.user.id) | (
                ObligationTemplate.is_public == True if include_public else False
            )
        )

        templates = []
        for t in query.all():
            templates.append({
                "id": t.id,
                "name": t.name,
                "description": t.description,
                "category": t.category,
                "is_public": t.is_public,
                "usage_count": t.usage_count,
            })

        return templates

    def apply_template(
        self, template_id: str, obligation_title: str, deadline: datetime
    ) -> Obligation:
        """Apply a template to create an obligation with tasks and requirements."""
        template = self.db.query(ObligationTemplate).filter(
            ObligationTemplate.id == template_id
        ).first()

        if not template:
            raise ValueError("Template not found")

        # Create obligation
        obligation = Obligation(
            owner_id=self.user.id,
            title=obligation_title,
            description=template.description,
            type=template.category,
            deadline=deadline,
            status="PENDING",
        )
        self.db.add(obligation)
        self.db.flush()

        # Create tasks from steps
        steps = self.db.query(TemplateStep).filter(
            TemplateStep.template_id == template_id
        ).order_by(TemplateStep.step_number).all()

        for step in steps:
            task = Task(
                owner_id=self.user.id,
                title=step.title,
                description=step.description or "",
                obligation_id=obligation.id,
                status="PENDING",
            )
            self.db.add(task)

        # Create requirements
        requirements = self.db.query(TemplateRequirement).filter(
            TemplateRequirement.template_id == template_id
        ).all()

        for req in requirements:
            requirement = Requirement(
                owner_id=self.user.id,
                title=req.title,
                text=req.title,
                required=req.required,
                weight=req.weight,
                obligation_id=obligation.id,
                status="PENDING",
            )
            self.db.add(requirement)

        # Increment usage count
        template.usage_count += 1

        self.db.commit()
        return obligation

    def delete_template(self, template_id: str) -> bool:
        """Delete a template (only if owned by user)."""
        template = self.db.query(ObligationTemplate).filter(
            ObligationTemplate.id == template_id,
            ObligationTemplate.owner_id == self.user.id,
        ).first()

        if not template:
            return False

        # Delete related records
        self.db.query(TemplateStep).filter(
            TemplateStep.template_id == template_id
        ).delete()
        self.db.query(TemplateRequirement).filter(
            TemplateRequirement.template_id == template_id
        ).delete()
        self.db.query(TemplateEvidenceRule).filter(
            TemplateEvidenceRule.template_id == template_id
        ).delete()
        self.db.query(TemplateReminderRule).filter(
            TemplateReminderRule.template_id == template_id
        ).delete()

        self.db.delete(template)
        self.db.commit()
        return True
