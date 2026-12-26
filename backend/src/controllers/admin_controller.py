from collections import defaultdict
from datetime import datetime, timedelta, timezone
from flask import g, jsonify, request
from sqlalchemy import func
from src.database import db
from src.models.automation import AgentAssistLog, WorkflowExecution
from src.models.conversation import Conversation, Message
from src.models.document import Document
from src.models.ticket import SupportTicket
from src.models.user import User
from src.services.embedding_service import embedding_service
from src.services.orchestrate_service import get_orchestrate_adapter
from src.utils.errors import APIError


def list_employees():
    users = User.query.order_by(User.created_at.desc(), User.id.asc()).all()
    rows = []
    for u in users:
        ticket_count = SupportTicket.query.filter_by(user_id=u.id).count()
        conv_count = Conversation.query.filter_by(user_id=u.id).count()
        query_count = (
            db.session.query(func.count(Message.id))
            .join(Conversation)
            .filter(Conversation.user_id == u.id, Message.sender == "user")
            .scalar()
            or 0
        )
        data = u.to_dict()
        data.update(
            {
                "ticket_count": ticket_count,
                "conversation_count": conv_count,
                "query_count": query_count,
            }
        )
        rows.append(data)
    return jsonify({"employees": rows, "total": len(rows)}), 200


def update_employee_role(user_id: int):
    target = db.session.get(User, user_id)
    if not target:
        raise APIError("User not found.", 404)
    data = request.get_json(silent=True) or {}
    new_role = (data.get("role") or "").strip().lower()
    if new_role not in {"employee", "admin"}:
        raise APIError("Role must be 'employee' or 'admin'.", 400)
    if target.id == g.current_user.id and new_role != "admin":
        raise APIError("You cannot remove your own admin privileges.", 400)

    target.role = new_role
    db.session.commit()
    return jsonify({"message": f"Updated {target.name}'s role to {new_role}.", "employee": target.to_dict()}), 200


def list_all_conversations():
    conversations = (
        Conversation.query.order_by(Conversation.updated_at.desc(), Conversation.id.desc())
        .limit(60)
        .all()
    )
    items = []
    for c in conversations:
        data = c.to_dict(include_messages=False)
        data["user_name"] = c.user.name if c.user else "Unknown"
        data["user_email"] = c.user.email if c.user else ""
        data["has_escalation"] = any(m.needs_escalation for m in c.messages)
        items.append(data)
    return jsonify({"conversations": items, "total": len(items)}), 200


def get_conversation_for_admin(conversation_id: int):
    conv = db.session.get(Conversation, conversation_id)
    if not conv:
        raise APIError("Conversation not found.", 404)
    data = conv.to_dict(include_messages=True)
    data["user_name"] = conv.user.name if conv.user else "Unknown"
    data["user_email"] = conv.user.email if conv.user else ""
    return jsonify({"conversation": data}), 200


def _ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def get_real_analytics():
    """Return real analytics derived exclusively from SQLite records (no hardcoded chart arrays)."""
    now = datetime.now(timezone.utc)

    # 1. Daily HR Queries (last 14 days)
    start_day = (now - timedelta(days=13)).date()
    daily_buckets = {(start_day + timedelta(days=i)).isoformat(): 0 for i in range(14)}
    user_messages = Message.query.filter_by(sender="user").all()
    for msg in user_messages:
        ts = _ensure_utc(msg.created_at)
        if ts:
            day_key = ts.date().isoformat()
            if day_key in daily_buckets:
                daily_buckets[day_key] += 1
    daily_queries = [
        {"date": day[5:], "full_date": day, "queries": count}
        for day, count in sorted(daily_buckets.items())
    ]

    # 2. Monthly Chatbot Usage (last 6 months)
    month_keys = []
    year, month = now.year, now.month
    for _ in range(6):
        month_keys.append(f"{year:04d}-{month:02d}")
        month -= 1
        if month == 0:
            month = 12
            year -= 1
    month_keys.reverse()
    monthly_queries = {k: 0 for k in month_keys}
    monthly_convs = {k: 0 for k in month_keys}

    for msg in user_messages:
        ts = _ensure_utc(msg.created_at)
        if ts:
            mk = ts.strftime("%Y-%m")
            if mk in monthly_queries:
                monthly_queries[mk] += 1

    for conv in Conversation.query.all():
        ts = _ensure_utc(conv.created_at)
        if ts:
            mk = ts.strftime("%Y-%m")
            if mk in monthly_convs:
                monthly_convs[mk] += 1

    monthly_usage = [
        {
            "month": datetime.strptime(mk, "%Y-%m").strftime("%b %Y"),
            "queries": monthly_queries[mk],
            "conversations": monthly_convs[mk],
        }
        for mk in month_keys
    ]

    # 3. Ticket Categories & Open vs Resolved
    all_tickets = SupportTicket.query.all()
    cat_counts = defaultdict(int)
    open_count = 0
    resolved_count = 0
    resolution_hours_list = []

    for t in all_tickets:
        cat_counts[t.category] += 1
        if t.status in {"Open", "In Progress"}:
            open_count += 1
        else:
            resolved_count += 1
            if t.resolved_at and t.created_at:
                start = _ensure_utc(t.created_at)
                end = _ensure_utc(t.resolved_at)
                if end >= start:
                    resolution_hours_list.append((end - start).total_seconds() / 3600.0)

    ticket_categories = [
        {"category": cat, "count": count} for cat, count in sorted(cat_counts.items())
    ]
    open_vs_resolved = [
        {"name": "Open / In Progress", "value": open_count},
        {"name": "Resolved / Closed", "value": resolved_count},
    ]
    avg_resolution_hours = (
        round(sum(resolution_hours_list) / len(resolution_hours_list), 2)
        if resolution_hours_list
        else None
    )

    # 4. Chatbot Feedback Stats
    helpful_count = Message.query.filter_by(sender="assistant", feedback="helpful").count()
    not_helpful_count = Message.query.filter_by(sender="assistant", feedback="not_helpful").count()

    # 5. Agent Assist & Workflow Stats
    agent_assist_stats = {
        "total": AgentAssistLog.query.count(),
        "accepted": AgentAssistLog.query.filter_by(action_taken="accepted").count(),
        "edited": AgentAssistLog.query.filter_by(action_taken="edited").count(),
        "rejected": AgentAssistLog.query.filter_by(action_taken="rejected").count(),
        "pending": AgentAssistLog.query.filter_by(action_taken="pending").count(),
    }
    workflow_count = WorkflowExecution.query.count()
    _, orchestrate_status = get_orchestrate_adapter()

    return (
        jsonify(
            {
                "daily_queries": daily_queries,
                "monthly_usage": monthly_usage,
                "ticket_categories": ticket_categories,
                "open_vs_resolved": open_vs_resolved,
                "avg_resolution_hours": avg_resolution_hours,
                "resolved_sample_size": len(resolution_hours_list),
                "feedback_stats": {
                    "helpful": helpful_count,
                    "not_helpful": not_helpful_count,
                },
                "agent_assist_stats": agent_assist_stats,
                "total_workflows": workflow_count,
                "total_documents": Document.query.count(),
                "total_employees": User.query.count(),
                "embedding_status": embedding_service.get_status(),
                "orchestrate_status": orchestrate_status,
            }
        ),
        200,
    )
