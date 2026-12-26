import json
from datetime import datetime, timezone
from src.database import db


def utcnow():
    return datetime.now(timezone.utc)


class AgentAssistLog(db.Model):
    __tablename__ = "agent_assist_logs"

    id = db.Column(db.Integer, primary_key=True)
    agent_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    conversation_id = db.Column(db.Integer, db.ForeignKey("conversations.id"), nullable=True)
    ticket_id = db.Column(db.Integer, db.ForeignKey("tickets.id"), nullable=True)
    employee_query = db.Column(db.Text, nullable=False)
    detected_intent = db.Column(db.String(80), nullable=False, default="general_hr_query")
    confidence = db.Column(db.Float, nullable=False, default=0.0)
    suggested_response = db.Column(db.Text, nullable=False)
    final_response = db.Column(db.Text, nullable=True)
    action_taken = db.Column(db.String(20), nullable=False, default="pending")  # pending | accepted | edited | rejected
    summary = db.Column(db.Text, nullable=True)
    next_best_actions_json = db.Column(db.Text, nullable=True)
    sources_json = db.Column(db.Text, nullable=True)
    provider_name = db.Column(db.String(60), nullable=False, default="mock")
    is_mock = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    reviewed_at = db.Column(db.DateTime(timezone=True), nullable=True)

    agent = db.relationship("User", foreign_keys=[agent_id])

    def _parse_json(self, raw: str | None) -> list:
        if not raw:
            return []
        try:
            return json.loads(raw)
        except (ValueError, TypeError):
            return []

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "agent_id": self.agent_id,
            "agent_name": self.agent.name if self.agent else "HR Agent",
            "conversation_id": self.conversation_id,
            "ticket_id": self.ticket_id,
            "employee_query": self.employee_query,
            "detected_intent": self.detected_intent,
            "confidence": round(float(self.confidence or 0.0), 3),
            "suggested_response": self.suggested_response,
            "final_response": self.final_response or "",
            "action_taken": self.action_taken,
            "summary": self.summary or "",
            "next_best_actions": self._parse_json(self.next_best_actions_json),
            "sources": self._parse_json(self.sources_json),
            "provider_name": self.provider_name,
            "is_mock": bool(self.is_mock),
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "reviewed_at": self.reviewed_at.isoformat() if self.reviewed_at else None,
        }


class WorkflowExecution(db.Model):
    __tablename__ = "workflow_executions"

    id = db.Column(db.Integer, primary_key=True)
    run_id = db.Column(db.String(64), unique=True, nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    workflow_type = db.Column(db.String(60), nullable=False, default="hr_support_automation")
    adapter_name = db.Column(db.String(60), nullable=False, default="mock_orchestrate")
    is_mock = db.Column(db.Boolean, default=True, nullable=False)
    input_query = db.Column(db.Text, nullable=False)
    outcome = db.Column(db.String(40), nullable=False, default="answered")  # answered | escalation_offered | ticket_created | failed
    ticket_id = db.Column(db.Integer, db.ForeignKey("tickets.id"), nullable=True)
    steps_json = db.Column(db.Text, nullable=False, default="[]")
    status = db.Column(db.String(30), nullable=False, default="completed")
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    user = db.relationship("User", foreign_keys=[user_id])
    ticket = db.relationship("SupportTicket", foreign_keys=[ticket_id])

    def to_dict(self) -> dict:
        try:
            steps = json.loads(self.steps_json) if self.steps_json else []
        except (ValueError, TypeError):
            steps = []
        return {
            "id": self.id,
            "run_id": self.run_id,
            "user_id": self.user_id,
            "user_name": self.user.name if self.user else "Employee",
            "workflow_type": self.workflow_type,
            "adapter_name": self.adapter_name,
            "is_mock": bool(self.is_mock),
            "input_query": self.input_query,
            "outcome": self.outcome,
            "ticket_id": self.ticket_id,
            "ticket_number": self.ticket.ticket_number if self.ticket else None,
            "steps": steps,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Notification(db.Model):
    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)
    recipient_role = db.Column(db.String(30), nullable=False, default="admin")
    channel = db.Column(db.String(30), nullable=False, default="database")  # database | webhook
    delivery_status = db.Column(db.String(30), nullable=False, default="delivered")
    title = db.Column(db.String(160), nullable=False)
    message = db.Column(db.Text, nullable=False)
    related_ticket_id = db.Column(db.Integer, db.ForeignKey("tickets.id"), nullable=True)
    is_read = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "recipient_role": self.recipient_role,
            "channel": self.channel,
            "delivery_status": self.delivery_status,
            "title": self.title,
            "message": self.message,
            "related_ticket_id": self.related_ticket_id,
            "is_read": bool(self.is_read),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
