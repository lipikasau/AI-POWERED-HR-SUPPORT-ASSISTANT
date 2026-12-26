from flask import g, jsonify, request
from sqlalchemy import or_
from src.database import db
from src.models.ticket import SupportTicket
from src.services.ticket_service import assign_ticket, create_ticket, update_ticket_status
from src.utils.errors import APIError
from src.utils.validators import sanitize_text


def create_support_ticket():
    data = request.get_json(silent=True) or {}
    ticket = create_ticket(g.current_user, data)
    return (
        jsonify(
            {
                "message": "HR support ticket created successfully.",
                "ticket": ticket.to_dict(include_history=True),
            }
        ),
        201,
    )


def list_tickets():
    search = sanitize_text(request.args.get("search") or "", 120)
    status = sanitize_text(request.args.get("status") or "", 30)
    category = sanitize_text(request.args.get("category") or "", 60)
    priority = sanitize_text(request.args.get("priority") or "", 20)
    page_raw = request.args.get("page")
    per_page_raw = request.args.get("per_page")

    query = SupportTicket.query
    if g.current_user.role != "admin":
        query = query.filter_by(user_id=g.current_user.id)

    if search:
        like_term = f"%{search}%"
        query = query.filter(
            or_(
                SupportTicket.ticket_number.ilike(like_term),
                SupportTicket.subject.ilike(like_term),
            )
        )

    if status and status.lower() != "all":
        low = status.lower()
        if low in {"active", "pending", "open_group"}:
            query = query.filter(SupportTicket.status.in_(["Open", "In Progress"]))
        elif low in {"completed", "resolved_group"}:
            query = query.filter(SupportTicket.status.in_(["Resolved", "Closed"]))
        else:
            query = query.filter(SupportTicket.status == status)
    if category and category.lower() != "all":
        query = query.filter(SupportTicket.category == category)
    if priority and priority.lower() != "all":
        query = query.filter(SupportTicket.priority == priority)

    ordered = query.order_by(SupportTicket.created_at.desc(), SupportTicket.id.desc())
    total = ordered.count()

    if page_raw is not None:
        try:
            page = max(1, int(page_raw))
            per_page = min(50, max(1, int(per_page_raw or 8)))
        except (ValueError, TypeError) as exc:
            raise APIError("Invalid pagination parameters.", 400) from exc
        total_pages = max(1, (total + per_page - 1) // per_page)
        page = min(page, total_pages)
        tickets = ordered.offset((page - 1) * per_page).limit(per_page).all()
        pagination = {
            "page": page,
            "per_page": per_page,
            "total": total,
            "total_pages": total_pages,
            "has_prev": page > 1,
            "has_next": page < total_pages,
        }
    else:
        tickets = ordered.all()
        pagination = None

    response = {
        "tickets": [t.to_dict(include_history=True) for t in tickets],
        "total": total,
    }
    if pagination is not None:
        response["pagination"] = pagination
    return jsonify(response), 200


def get_ticket(ticket_id: int):
    ticket = db.session.get(SupportTicket, ticket_id)
    if not ticket:
        raise APIError("Support ticket not found.", 404)
    if g.current_user.role != "admin" and ticket.user_id != g.current_user.id:
        raise APIError("You do not have permission to view this ticket.", 403)
    return jsonify({"ticket": ticket.to_dict(include_history=True)}), 200


def change_ticket_status(ticket_id: int):
    data = request.get_json(silent=True) or {}
    new_status = data.get("status", "")
    note = data.get("note", "")
    ticket = update_ticket_status(ticket_id, g.current_user, new_status, note)
    return (
        jsonify(
            {
                "message": f"Ticket status updated to {ticket.status}.",
                "ticket": ticket.to_dict(include_history=True),
            }
        ),
        200,
    )


def assign_support_ticket(ticket_id: int):
    data = request.get_json(silent=True) or {}
    raw_assignee = data.get("assigned_to_id")
    assignee_id = None
    if raw_assignee not in (None, "", "unassigned"):
        try:
            assignee_id = int(raw_assignee)
        except (ValueError, TypeError) as exc:
            raise APIError("Invalid assigned_to_id.", 400) from exc
    ticket = assign_ticket(ticket_id, g.current_user, assignee_id)
    return (
        jsonify(
            {
                "message": "Ticket assignment updated.",
                "ticket": ticket.to_dict(include_history=True),
            }
        ),
        200,
    )
