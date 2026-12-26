from datetime import datetime, timezone
from src.database import db


def utcnow():
    return datetime.now(timezone.utc)


VALID_TICKET_CATEGORIES = [
    "Leave",
    "Payroll",
    "Attendance",
    "Benefits",
    "Technical Support",
    "Other",
]

VALID_TICKET_PRIORITIES = ["Low", "Medium", "High", "Urgent"]

VALID_TICKET_STATUSES = ["Open", "In Progress", "Resolved", "Closed"]


class SupportTicket(db.Model):
    __tablename__ = "tickets"

    id = db.Column(db.Integer, primary_key=True)
    ticket_number = db.Column(db.String(40), unique=True, nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    category = db.Column(db.String(60), nullable=False, default="Other")
    subject = db.Column(db.String(160), nullable=True)
    description = db.Column(db.Text, nullable=False)
    priority = db.Column(db.String(20), nullable=False, default="Medium")
    status = db.Column(db.String(30), nullable=False, default="Open", index=True)
    admin_notes = db.Column(db.Text, nullable=True)
    assigned_to_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, index=True)
    resolved_at = db.Column(db.DateTime(timezone=True), nullable=True)
    workflow_run_id = db.Column(db.String(64), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(
        db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    user = db.relationship("User", foreign_keys=[user_id], back_populates="tickets")
    assignee = db.relationship("User", foreign_keys=[assigned_to_id])
    history = db.relationship(
        "TicketStatusHistory",
        back_populates="ticket",
        cascade="all, delete-orphan",
        order_by="TicketStatusHistory.created_at.desc(), TicketStatusHistory.id.desc()",
    )

    def to_dict(self, include_history: bool = False) -> dict:
        resolution_hours = None
        if self.resolved_at and self.created_at:
            start = self.created_at if self.created_at.tzinfo else self.created_at.replace(tzinfo=timezone.utc)
            end = self.resolved_at if self.resolved_at.tzinfo else self.resolved_at.replace(tzinfo=timezone.utc)
            diff = (end - start).total_seconds() / 3600.0
            resolution_hours = round(max(0.0, diff), 2)

        data = {
            "id": self.id,
            "ticket_number": self.ticket_number,
            "user_id": self.user_id,
            "user_name": self.user.name if self.user else "Unknown",
            "user_email": self.user.email if self.user else "",
            "assigned_to_id": self.assigned_to_id,
            "assigned_to_name": self.assignee.name if self.assignee else None,
            "category": self.category,
            "subject": self.subject or f"{self.category} Inquiry",
            "description": self.description,
            "priority": self.priority,
            "status": self.status,
            "admin_notes": self.admin_notes or "",
            "workflow_run_id": self.workflow_run_id,
            "resolved_at": self.resolved_at.isoformat() if self.resolved_at else None,
            "resolution_hours": resolution_hours,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_history:
            data["history"] = [h.to_dict() for h in self.history]
        return data


class TicketStatusHistory(db.Model):
    __tablename__ = "ticket_history"

    id = db.Column(db.Integer, primary_key=True)
    ticket_id = db.Column(
        db.Integer, db.ForeignKey("tickets.id"), nullable=False, index=True
    )
    old_status = db.Column(db.String(30), nullable=True)
    new_status = db.Column(db.String(30), nullable=False)
    note = db.Column(db.Text, nullable=True)
    changed_by = db.Column(db.String(120), nullable=False, default="System")
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    ticket = db.relationship("SupportTicket", back_populates="history")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "old_status": self.old_status,
            "new_status": self.new_status,
            "note": self.note or "",
            "changed_by": self.changed_by,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
