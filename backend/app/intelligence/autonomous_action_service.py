from datetime import datetime
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session
from app.models import (
    ActionPermission,
    AuditLog,
    User,
    Task,
    Reminder,
    Document,
)


class ActionType:
    ORGANIZE_DOCUMENTS = "organize_documents"
    CREATE_REMINDER = "create_reminder"
    GENERATE_PDF = "generate_pdf"
    DRAFT_MESSAGE = "draft_message"
    SEND_MESSAGE = "send_message"
    SHARE_DOCUMENT = "share_document"
    SUBMIT_FORM = "submit_form"
    PAYMENT = "payment"


class RiskLevel:
    SAFE = "SAFE"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class PermissionRequirement:
    SAFE_AUTOMATION = "SAFE_AUTOMATION"
    CONFIRM_BEFORE_EXECUTION = "CONFIRM_BEFORE_EXECUTION"
    NEVER_AUTOMATE = "NEVER_AUTOMATE"


class AutonomousActionService:
    def __init__(self, db: Session, user: User):
        self.db = db
        self.user = user
        self.permissions = self._get_permissions()

    def _get_permissions(self) -> ActionPermission:
        permissions = self.db.query(ActionPermission).filter(
            ActionPermission.owner_id == self.user.id
        ).first()
        if not permissions:
            permissions = ActionPermission(owner_id=self.user.id)
            self.db.add(permissions)
            self.db.commit()
        return permissions

    def _get_risk_level(self, action_type: str) -> str:
        """Classify action risk level."""
        safe_actions = [
            ActionType.ORGANIZE_DOCUMENTS,
            ActionType.CREATE_REMINDER,
            ActionType.GENERATE_PDF,
            ActionType.DRAFT_MESSAGE,
        ]
        medium_actions = [
            ActionType.SEND_MESSAGE,
            ActionType.SHARE_DOCUMENT,
        ]
        high_actions = [
            ActionType.SUBMIT_FORM,
        ]
        critical_actions = [
            ActionType.PAYMENT,
        ]

        if action_type in safe_actions:
            return RiskLevel.SAFE
        elif action_type in medium_actions:
            return RiskLevel.MEDIUM
        elif action_type in high_actions:
            return RiskLevel.HIGH
        elif action_type in critical_actions:
            return RiskLevel.CRITICAL
        return RiskLevel.MEDIUM

    def _get_required_permission(self, action_type: str) -> str:
        """Get the permission requirement for an action type."""
        permission_map = {
            ActionType.ORGANIZE_DOCUMENTS: self.permissions.document_organization,
            ActionType.CREATE_REMINDER: self.permissions.reminder_creation,
            ActionType.GENERATE_PDF: self.permissions.pdf_generation,
            ActionType.DRAFT_MESSAGE: self.permissions.draft_messages,
            ActionType.SEND_MESSAGE: self.permissions.send_messages,
            ActionType.SHARE_DOCUMENT: self.permissions.share_documents,
            ActionType.SUBMIT_FORM: self.permissions.submit_forms,
            ActionType.PAYMENT: self.permissions.payments,
        }
        return permission_map.get(action_type, PermissionRequirement.CONFIRM_BEFORE_EXECUTION)

    def can_execute(self, action_type: str) -> Dict[str, Any]:
        """Check if an action can be executed based on permissions."""
        risk_level = self._get_risk_level(action_type)
        required_permission = self._get_required_permission(action_type)

        if required_permission == PermissionRequirement.NEVER_AUTOMATE:
            return {
                "can_execute": False,
                "requires_confirmation": False,
                "reason": "This action is never allowed to run automatically.",
                "risk_level": risk_level,
            }

        if required_permission == PermissionRequirement.CONFIRM_BEFORE_EXECUTION:
            return {
                "can_execute": False,
                "requires_confirmation": True,
                "reason": "This action requires user confirmation before execution.",
                "risk_level": risk_level,
            }

        if required_permission == PermissionRequirement.SAFE_AUTOMATION:
            return {
                "can_execute": True,
                "requires_confirmation": False,
                "reason": "This action is permitted to run automatically.",
                "risk_level": risk_level,
            }

        return {
            "can_execute": False,
            "requires_confirmation": True,
            "reason": "Unknown permission requirement.",
            "risk_level": risk_level,
        }

    def execute_action(
        self,
        action_type: str,
        parameters: Dict[str, Any],
        confirmed: bool = False,
    ) -> Dict[str, Any]:
        """Execute an action with permission checking."""
        check = self.can_execute(action_type)

        if not check["can_execute"]:
            if check["requires_confirmation"] and not confirmed:
                return {
                    "success": False,
                    "requires_confirmation": True,
                    "reason": check["reason"],
                    "risk_level": check["risk_level"],
                }
            if not check["requires_confirmation"] and not confirmed:
                return {
                    "success": False,
                    "reason": check["reason"],
                    "risk_level": check["risk_level"],
                }

        # Execute the action
        result = self._perform_action(action_type, parameters)

        # Log the action
        self._log_action(action_type, parameters, result)

        return {
            "success": result.get("success", True),
            "result": result,
            "risk_level": check["risk_level"],
            "confirmed": confirmed,
        }

    def _perform_action(self, action_type: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Actually perform the action (stub implementations)."""
        if action_type == ActionType.CREATE_REMINDER:
            return self._create_reminder(parameters)
        elif action_type == ActionType.ORGANIZE_DOCUMENTS:
            return self._organize_documents(parameters)
        elif action_type == ActionType.GENERATE_PDF:
            return self._generate_pdf(parameters)
        elif action_type == ActionType.DRAFT_MESSAGE:
            return self._draft_message(parameters)
        else:
            return {
                "success": False,
                "reason": f"Action type {action_type} not implemented yet.",
            }

    def _create_reminder(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Create a reminder automatically."""
        task_id = parameters.get("task_id")
        remind_at = parameters.get("remind_at")
        message = parameters.get("message", "Reminder")

        if not task_id or not remind_at:
            return {"success": False, "reason": "Missing required parameters"}

        reminder = Reminder(
            owner_id=self.user.id,
            task_id=task_id,
            remind_at=remind_at,
            status="SCHEDULED",
        )
        self.db.add(reminder)
        self.db.commit()

        return {"success": True, "reminder_id": reminder.id}

    def _organize_documents(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Organize documents automatically."""
        # This would implement document organization logic
        return {"success": True, "organized_count": 0}

    def _generate_pdf(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Generate a PDF automatically."""
        # This would implement PDF generation
        return {"success": True, "pdf_path": None}

    def _draft_message(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Draft a message automatically."""
        content = parameters.get("content", "")
        return {"success": True, "draft": content}

    def _log_action(
        self, action_type: str, parameters: Dict[str, Any], result: Dict[str, Any]
    ):
        """Log autonomous actions for audit trail."""
        log = AuditLog(
            owner_id=self.user.id,
            action=f"AUTONOMOUS_{action_type.upper()}",
            object_type="Action",
            old_value_json={},
            new_value_json={
                "action_type": action_type,
                "parameters": parameters,
                "result": result,
                "timestamp": datetime.utcnow().isoformat(),
            },
        )
        self.db.add(log)
        self.db.commit()

    def update_permission(
        self, action_field: str, permission_level: str
    ) -> bool:
        """Update a permission setting."""
        if not hasattr(self.permissions, action_field):
            return False

        valid_levels = [
            PermissionRequirement.SAFE_AUTOMATION,
            PermissionRequirement.CONFIRM_BEFORE_EXECUTION,
            PermissionRequirement.NEVER_AUTOMATE,
        ]

        if permission_level not in valid_levels:
            return False

        setattr(self.permissions, action_field, permission_level)
        self.db.commit()
        return True

    def get_all_permissions(self) -> Dict[str, str]:
        """Get all current permission settings."""
        return {
            "document_organization": self.permissions.document_organization,
            "reminder_creation": self.permissions.reminder_creation,
            "pdf_generation": self.permissions.pdf_generation,
            "draft_messages": self.permissions.draft_messages,
            "send_messages": self.permissions.send_messages,
            "share_documents": self.permissions.share_documents,
            "submit_forms": self.permissions.submit_forms,
            "payments": self.permissions.payments,
        }
