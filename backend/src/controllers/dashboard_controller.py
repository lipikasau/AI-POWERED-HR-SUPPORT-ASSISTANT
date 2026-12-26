from flask import g, jsonify
from sqlalchemy import func
from src.ai.provider_factory import get_ai_provider
from src.database import db
from src.models.conversation import Conversation, Message
from src.models.document import Document
from src.models.ticket import SupportTicket, TicketStatusHistory
from src.models.user import User


def get_dashboard_stats():
    user = g.current_user
    _, provider_status = get_ai_provider()

    # Employee-scoped stats
    user_conversations = (
        Conversation.query.filter_by(user_id=user.id)
        .order_by(Conversation.updated_at.desc())
        .limit(5)
        .all()
    )
    total_user_queries = (
        db.session.query(func.count(Message.id))
        .join(Conversation)
        .filter(Conversation.user_id == user.id, Message.sender == "user")
        .scalar()
        or 0
    )
    user_open_tickets = SupportTicket.query.filter(
        SupportTicket.user_id == user.id,
        SupportTicket.status.in_(["Open", "In Progress"]),
    ).count()
    user_resolved_tickets = SupportTicket.query.filter(
        SupportTicket.user_id == user.id,
        SupportTicket.status.in_(["Resolved", "Closed"]),
    ).count()
    total_documents = Document.query.count()

    # Real recent HR ticket status updates scoped to the current user
    recent_history_rows = (
        TicketStatusHistory.query.join(SupportTicket)
        .filter(SupportTicket.user_id == user.id)
        .order_by(TicketStatusHistory.created_at.desc(), TicketStatusHistory.id.desc())
        .limit(5)
        .all()
    )
    recent_ticket_activity = [
        {
            "id": entry.id,
            "ticket_id": entry.ticket_id,
            "ticket_number": entry.ticket.ticket_number,
            "subject": entry.ticket.subject or f"{entry.ticket.category} Inquiry",
            "category": entry.ticket.category,
            "old_status": entry.old_status,
            "new_status": entry.new_status,
            "note": entry.note or "",
            "changed_by": entry.changed_by,
            "timestamp": entry.created_at.isoformat() if entry.created_at else None,
        }
        for entry in recent_history_rows
    ]

    response = {
        "user_stats": {
            "total_queries": total_user_queries,
            "total_conversations": Conversation.query.filter_by(user_id=user.id).count(),
            "open_tickets": user_open_tickets,
            "resolved_tickets": user_resolved_tickets,
            "knowledge_base_docs": total_documents,
        },
        "recent_conversations": [
            c.to_dict(include_messages=False) for c in user_conversations
        ],
        "recent_ticket_activity": recent_ticket_activity,
        "ai_provider": provider_status,
    }

    if user.role == "admin":
        total_employees = User.query.count()
        total_conversations = Conversation.query.count()
        total_tickets = SupportTicket.query.count()
        pending_tickets = SupportTicket.query.filter(
            SupportTicket.status.in_(["Open", "In Progress"])
        ).count()
        resolved_tickets = SupportTicket.query.filter(
            SupportTicket.status.in_(["Resolved", "Closed"])
        ).count()
        total_queries_all = (
            db.session.query(func.count(Message.id))
            .filter(Message.sender == "user")
            .scalar()
            or 0
        )

        # Category breakdown for charts
        category_rows = (
            db.session.query(SupportTicket.category, func.count(SupportTicket.id))
            .group_by(SupportTicket.category)
            .all()
        )
        tickets_by_category = [
            {"category": cat, "count": count} for cat, count in category_rows
        ]

        status_rows = (
            db.session.query(SupportTicket.status, func.count(SupportTicket.id))
            .group_by(SupportTicket.status)
            .all()
        )
        tickets_by_status = [
            {"status": st, "count": count} for st, count in status_rows
        ]

        doc_cat_rows = (
            db.session.query(Document.category, func.count(Document.id))
            .group_by(Document.category)
            .all()
        )
        docs_by_category = [
            {"category": cat, "count": count} for cat, count in doc_cat_rows
        ]

        recent_tickets = (
            SupportTicket.query.order_by(SupportTicket.created_at.desc()).limit(6).all()
        )
        recent_docs = (
            Document.query.order_by(Document.upload_date.desc()).limit(5).all()
        )
        recent_activity = []
        for t in recent_tickets:
            recent_activity.append(
                {
                    "type": "ticket",
                    "title": f"Ticket {t.ticket_number} ({t.status})",
                    "subtitle": f"{t.category} • {t.user.name if t.user else 'Employee'}",
                    "timestamp": t.updated_at.isoformat() if t.updated_at else None,
                }
            )
        for d in recent_docs:
            recent_activity.append(
                {
                    "type": "document",
                    "title": f"Document: {d.filename}",
                    "subtitle": f"Category: {d.category}",
                    "timestamp": d.upload_date.isoformat() if d.upload_date else None,
                }
            )
        recent_activity.sort(key=lambda x: x.get("timestamp") or "", reverse=True)

        response["admin_stats"] = {
            "total_employees": total_employees,
            "total_conversations": total_conversations,
            "total_queries": total_queries_all,
            "total_documents": total_documents,
            "total_tickets": total_tickets,
            "pending_tickets": pending_tickets,
            "resolved_tickets": resolved_tickets,
            "tickets_by_category": tickets_by_category,
            "tickets_by_status": tickets_by_status,
            "docs_by_category": docs_by_category,
            "recent_activity": recent_activity[:8],
        }

    return jsonify(response), 200
