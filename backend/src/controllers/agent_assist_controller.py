from flask import g, jsonify, request
from src.models.automation import AgentAssistLog
from src.models.conversation import Conversation
from src.services.agent_assist_service import (
    analyze_for_agent,
    build_conversation_summary,
    record_agent_decision,
)
from src.utils.errors import APIError
from src.database import db


def analyze_query():
    data = request.get_json(silent=True) or {}
    query = data.get("query", "")
    conv_id = data.get("conversation_id")
    ticket_id = data.get("ticket_id")
    if conv_id is not None:
        conv_id = int(conv_id)
    if ticket_id is not None:
        ticket_id = int(ticket_id)

    result = analyze_for_agent(g.current_user, query, conv_id, ticket_id)
    return jsonify(result), 200


def submit_suggestion_decision(log_id: int):
    data = request.get_json(silent=True) or {}
    action = data.get("action", "")
    final_response = data.get("final_response", "")
    log = record_agent_decision(log_id, g.current_user, action, final_response)
    return (
        jsonify(
            {
                "message": f"Suggestion marked as {log.action_taken}.",
                "suggestion": log.to_dict(),
            }
        ),
        200,
    )


def list_agent_assist_logs():
    logs = (
        AgentAssistLog.query.order_by(AgentAssistLog.created_at.desc(), AgentAssistLog.id.desc())
        .limit(40)
        .all()
    )
    stats = {
        "total": AgentAssistLog.query.count(),
        "accepted": AgentAssistLog.query.filter_by(action_taken="accepted").count(),
        "edited": AgentAssistLog.query.filter_by(action_taken="edited").count(),
        "rejected": AgentAssistLog.query.filter_by(action_taken="rejected").count(),
        "pending": AgentAssistLog.query.filter_by(action_taken="pending").count(),
    }
    return jsonify({"logs": [l.to_dict() for l in logs], "stats": stats}), 200


def summarize_for_agent(conversation_id: int):
    conv = db.session.get(Conversation, conversation_id)
    if not conv:
        raise APIError("Conversation not found.", 404)
    summary = build_conversation_summary([m.to_dict() for m in conv.messages])
    return jsonify({"conversation_id": conv.id, "title": conv.title, "summary": summary}), 200
