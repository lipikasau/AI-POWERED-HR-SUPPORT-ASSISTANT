import random
import string
from datetime import datetime, timezone
from src.database import db
from src.models.ticket import (
    SupportTicket,
    TicketStatusHistory,
    VALID_TICKET_CATEGORIES,
    VALID_TICKET_PRIORITIES,
    VALID_TICKET_STATUSES,
)
from src.models.user import User
from src.utils.errors import APIError
from src.utils.validators import sanitize_text


def generate_ticket_number() -> str:
    date_part = datetime.now(timezone.utc).strftime("%Y%m%d")
    for _ in range(10):
        suffix = "".join(random.choices(string.ascii_uppercase + string.digits, k=5))
        candidate = f"HR-{date_part}-{suffix}"
        if not SupportTicket.query.filter_by(ticket_number=candidate).first():
            return candidate
    raise APIError("Could not generate a unique ticket ID. Please retry.", 500)


def create_ticket(user, payload: dict) -> SupportTicket:
    category = sanitize_text(payload.get("category") or "Other", 60)
    priority = sanitize_text(payload.get("priority") or "Medium", 20)
    subject = sanitize_text(payload.get("subject") or "", 160)
    description = sanitize_text(payload.get("description") or "", 3000)

    if category not in VALID_TICKET_CATEGORIES:
        raise APIError(
            f"Invalid category. Must be one of: {', '.join(VALID_TICKET_CATEGORIES)}.",
            400,
        )
    if priority not in VALID_TICKET_PRIORITIES:
        raise APIError(
            f"Invalid priority. Must be one of: {', '.join(VALID_TICKET_PRIORITIES)}.",
            400,
        )
    if len(description) < 10:
        raise APIError("Please provide a description of at least 10 characters.", 400)

    ticket = SupportTicket(
        ticket_number=generate_ticket_number(),
        user_id=user.id,
        category=category,
        subject=subject or f"{category} Support Request",
        description=description,
        priority=priority,
        status="Open",
    )
    db.session.add(ticket)
    db.session.flush()

    history_entry = TicketStatusHistory(
        ticket_id=ticket.id,
        old_status=None,
        new_status="Open",
        note="Ticket created by employee.",
        changed_by=user.name,
    )
    db.session.add(history_entry)
    db.session.commit()
    return ticket


def update_ticket_status(ticket_id: int, actor, new_status: str, note: str = "") -> SupportTicket:
    ticket = db.session.get(SupportTicket, ticket_id)
    if not ticket:
        raise APIError("Support ticket not found.", 404)

    status_clean = sanitize_text(new_status, 30)
    if status_clean not in VALID_TICKET_STATUSES:
        raise APIError(
            f"Invalid status. Must be one of: {', '.join(VALID_TICKET_STATUSES)}.",
            400,
        )

    old_status = ticket.status
    ticket.status = status_clean
    cleaned_note = sanitize_text(note, 1000)
    if cleaned_note:
        ticket.admin_notes = cleaned_note
    now = datetime.now(timezone.utc)
    if status_clean in {"Resolved", "Closed"} and ticket.resolved_at is None:
        ticket.resolved_at = now
    elif status_clean in {"Open", "In Progress"}:
        ticket.resolved_at = None
    ticket.updated_at = now

    history = TicketStatusHistory(
        ticket_id=ticket.id,
        old_status=old_status,
        new_status=status_clean,
        note=cleaned_note or f"Status updated from {old_status} to {status_clean}.",
        changed_by=actor.name,
    )
    db.session.add(history)
    db.session.commit()
    return ticket


def assign_ticket(ticket_id: int, actor, assignee_id: int | None) -> SupportTicket:
    ticket = db.session.get(SupportTicket, ticket_id)
    if not ticket:
        raise APIError("Support ticket not found.", 404)

    if assignee_id is None:
        ticket.assigned_to_id = None
        note = "Ticket unassigned."
    else:
        assignee = db.session.get(User, assignee_id)
        if not assignee or assignee.role != "admin":
            raise APIError("Tickets can only be assigned to an HR admin/agent user.", 400)
        ticket.assigned_to_id = assignee.id
        note = f"Ticket assigned to {assignee.name}."

    ticket.updated_at = datetime.now(timezone.utc)
    db.session.add(
        TicketStatusHistory(
            ticket_id=ticket.id,
            old_status=ticket.status,
            new_status=ticket.status,
            note=note,
            changed_by=actor.name,
        )
    )
    db.session.commit()
    return ticket
