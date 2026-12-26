from flask import Blueprint
from src.auth.decorators import token_required
from src.controllers.chat_controller import (
    delete_conversation,
    delete_history,
    get_conversation,
    get_history,
    regenerate_message,
    send_message,
    submit_message_feedback,
    summarize_conversation,
)

chat_bp = Blueprint("chat", __name__, url_prefix="/api/chat")

chat_bp.post("/message")(token_required(send_message))
chat_bp.get("/history")(token_required(get_history))
chat_bp.get("/history/<int:conversation_id>")(token_required(get_conversation))
chat_bp.delete("/history")(token_required(delete_history))
chat_bp.delete("/history/<int:conversation_id>")(token_required(delete_conversation))
chat_bp.post("/messages/<int:message_id>/feedback")(token_required(submit_message_feedback))
chat_bp.post("/messages/<int:message_id>/regenerate")(token_required(regenerate_message))
chat_bp.post("/conversations/<int:conversation_id>/summary")(token_required(summarize_conversation))
