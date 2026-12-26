from flask import g, jsonify, request
from src.ai.provider_factory import get_ai_provider
from src.database import db
from src.models.conversation import Conversation, Message
from src.services.agent_assist_service import build_conversation_summary
from src.services.chat_service import (
    clear_user_history,
    process_chat_message,
    regenerate_assistant_message,
)
from src.utils.errors import APIError
from src.utils.validators import sanitize_text


def send_message():
    data = request.get_json(silent=True) or {}
    message = data.get("message", "")
    conversation_id = data.get("conversation_id")

    if conversation_id is not None:
        try:
            conversation_id = int(conversation_id)
        except (ValueError, TypeError) as exc:
            raise APIError("Invalid conversation_id.", 400) from exc

    result = process_chat_message(g.current_user, message, conversation_id)
    return jsonify(result), 200


def get_history():
    conversations = (
        Conversation.query.filter_by(user_id=g.current_user.id)
        .order_by(Conversation.updated_at.desc(), Conversation.id.desc())
        .all()
    )
    _, provider_status = get_ai_provider()
    return (
        jsonify(
            {
                "conversations": [c.to_dict(include_messages=True) for c in conversations],
                "provider_status": provider_status,
            }
        ),
        200,
    )


def get_conversation(conversation_id: int):
    conversation = Conversation.query.filter_by(
        id=conversation_id, user_id=g.current_user.id
    ).first()
    if not conversation:
        raise APIError("Conversation not found.", 404)
    return jsonify({"conversation": conversation.to_dict(include_messages=True)}), 200


def delete_history():
    conv_id = request.args.get("conversation_id")
    parsed_id = None
    if conv_id is not None:
        try:
            parsed_id = int(conv_id)
        except (ValueError, TypeError) as exc:
            raise APIError("Invalid conversation_id parameter.", 400) from exc

    deleted_count = clear_user_history(g.current_user, parsed_id)
    return (
        jsonify(
            {
                "message": "Conversation history cleared.",
                "deleted_conversations": deleted_count,
            }
        ),
        200,
    )


def delete_conversation(conversation_id: int):
    deleted_count = clear_user_history(g.current_user, conversation_id)
    return (
        jsonify(
            {
                "message": "Conversation deleted.",
                "deleted_conversations": deleted_count,
            }
        ),
        200,
    )


def submit_message_feedback(message_id: int):
    data = request.get_json(silent=True) or {}
    feedback = sanitize_text(data.get("feedback") or "", 20).lower()
    comment = sanitize_text(data.get("comment") or "", 500)

    if feedback not in {"helpful", "not_helpful"}:
        raise APIError("Feedback must be 'helpful' or 'not_helpful'.", 400)

    msg = db.session.get(Message, message_id)
    if not msg or msg.sender != "assistant":
        raise APIError("Assistant message not found.", 404)
    if msg.conversation.user_id != g.current_user.id and g.current_user.role != "admin":
        raise APIError("You do not have permission to rate this message.", 403)

    msg.feedback = feedback
    msg.feedback_comment = comment
    db.session.commit()
    return (
        jsonify(
            {
                "message": "Feedback saved. Thank you!",
                "assistant_message": msg.to_dict(),
            }
        ),
        200,
    )


def summarize_conversation(conversation_id: int):
    conv = db.session.get(Conversation, conversation_id)
    if not conv:
        raise APIError("Conversation not found.", 404)
    if conv.user_id != g.current_user.id and g.current_user.role != "admin":
        raise APIError("You do not have permission to view this conversation.", 403)

    summary = build_conversation_summary([m.to_dict() for m in conv.messages])
    return jsonify({"conversation_id": conv.id, "title": conv.title, "summary": summary}), 200


def regenerate_message(message_id: int):
    result = regenerate_assistant_message(g.current_user, message_id)
    return jsonify(result), 200
