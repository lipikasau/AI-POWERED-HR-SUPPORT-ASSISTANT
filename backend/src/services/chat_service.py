import json
import logging
from datetime import datetime, timezone
from flask import current_app
from src.ai.base_provider import AIProviderError
from src.ai.mock_provider import MockAIProvider
from src.ai.provider_factory import get_ai_provider
from src.database import db
from src.models.conversation import Conversation, Message
from src.services.retrieval_service import retriever
from src.utils.errors import APIError

logger = logging.getLogger(__name__)

FOLLOW_UP_SUGGESTIONS = {
    "leave_policy": [
        "How do I apply for leave?",
        "Can unused casual leave be carried forward?",
        "When is a medical certificate required for sick leave?",
    ],
    "attendance_policy": [
        "What is the grace period for morning clock-in?",
        "How do I submit an attendance regularization request?",
    ],
    "payroll_salary": [
        "How do I download my monthly payslip?",
        "How do I update my salary bank account?",
        "What is the reimbursement submission deadline?",
    ],
    "benefits_insurance": [
        "How can I add a dependent to health insurance?",
        "Does the company offer a wellness allowance?",
    ],
    "wfh_policy": [
        "How many days can I work from home?",
        "What are the VPN and security rules for remote work?",
    ],
    "holiday_calendar": [
        "How many floating holidays do employees get?",
        "What is the Comp-Off policy for public holidays?",
    ],
    "onboarding_recruitment": [
        "How long is the probation period?",
        "How does the employee referral bonus work?",
    ],
    "documentation": [
        "How do I request a bonafide or salary certificate?",
        "When are experience and relieving letters issued?",
    ],
    "general_hr_query": [
        "How many casual leaves can I take?",
        "When is payday and how do I get my payslip?",
        "What is the work-from-home hybrid policy?",
    ],
}


def _build_conversation_title(first_message: str) -> str:
    cleaned = " ".join((first_message or "").strip().split())
    if len(cleaned) <= 58:
        return cleaned or "New HR Conversation"
    return cleaned[:55].rstrip() + "..."


def _expand_followup_query(message: str, history: list[dict]) -> str:
    """For short follow-up questions or pronoun references, append recent user context to improve KB retrieval."""
    cleaned = (message or "").strip()
    words = cleaned.split()
    lowered = cleaned.lower()
    pronoun_followup = any(
        token in lowered.split()
        for token in {"it", "its", "them", "they", "those", "this", "that", "same"}
    )
    if (len(words) <= 7 or pronoun_followup) and history:
        recent_user_msgs = [m["message"] for m in history[-4:] if m.get("sender") == "user"]
        if recent_user_msgs:
            return f"{recent_user_msgs[-1]} {cleaned}"
    return cleaned


def process_chat_message(user, message_text: str, conversation_id: int | None = None) -> dict:
    cleaned = (message_text or "").strip()
    if not cleaned:
        raise APIError("Message cannot be empty.", 400)
    if len(cleaned) > 2000:
        raise APIError("Message exceeds maximum length of 2,000 characters.", 400)

    # Locate or create conversation
    conversation = None
    if conversation_id is not None:
        conversation = db.session.get(Conversation, conversation_id)
        if not conversation or conversation.user_id != user.id:
            raise APIError("Conversation not found.", 404)
    else:
        conversation = Conversation(
            user_id=user.id,
            title=_build_conversation_title(cleaned),
        )
        db.session.add(conversation)
        db.session.flush()

    # Load recent conversation history BEFORE appending current turn
    recent_messages = [
        {"sender": m.sender, "message": m.message}
        for m in conversation.messages[-8:]
    ]

    # Save user message
    user_msg = Message(
        conversation_id=conversation.id,
        sender="user",
        message=cleaned,
        provider_name="user",
        is_mock=False,
    )
    db.session.add(user_msg)
    conversation.updated_at = datetime.now(timezone.utc)

    # Retrieve relevant KB document chunks
    search_query = _expand_followup_query(cleaned, recent_messages)
    retrieved_chunks = retriever.retrieve(search_query, top_k=4)

    # Get active AI provider (honestly flags mock/fallback state)
    provider, provider_status = get_ai_provider()
    fallback_note = None

    try:
        ai_response = provider.generate_response(
            message=cleaned,
            retrieved_chunks=retrieved_chunks,
            conversation_history=recent_messages,
            session_id=conversation.watsonx_session_id,
        )
    except AIProviderError as exc:
        logger.error("Active AI provider '%s' failed: %s", provider.provider_name, exc)
        if current_app.config.get("AI_FALLBACK_TO_MOCK", True) and not provider.is_mock:
            fallback_note = f"Live IBM provider unavailable ({exc}). Responded using local Mock AI fallback."
            mock = MockAIProvider()
            ai_response = mock.generate_response(
                message=cleaned,
                retrieved_chunks=retrieved_chunks,
                conversation_history=recent_messages,
            )
            ai_response.provider_label = "Mock AI Provider (API Error Fallback)"
            provider_status["fallback_active"] = True
            provider_status["is_mock"] = True
            provider_status["ibm_connected"] = False
            provider_status["status_note"] = fallback_note
        else:
            db.session.rollback()
            raise APIError(f"AI service error: {exc}", 502) from exc

    if ai_response.session_id:
        conversation.watsonx_session_id = ai_response.session_id

    assistant_msg = Message(
        conversation_id=conversation.id,
        sender="assistant",
        message=ai_response.answer,
        intent=ai_response.intent,
        confidence=ai_response.confidence,
        sources_json=json.dumps(ai_response.sources),
        needs_escalation=ai_response.needs_escalation,
        provider_name=ai_response.provider_name,
        is_mock=ai_response.is_mock,
    )
    db.session.add(assistant_msg)
    db.session.commit()

    follow_ups = FOLLOW_UP_SUGGESTIONS.get(
        ai_response.intent, FOLLOW_UP_SUGGESTIONS["general_hr_query"]
    )
    return {
        "conversation": conversation.to_dict(include_messages=False),
        "user_message": user_msg.to_dict(),
        "assistant_message": assistant_msg.to_dict(),
        "suggested_category": ai_response.suggested_category,
        "follow_up_questions": follow_ups,
        "provider_status": provider_status,
        "fallback_notice": fallback_note,
    }


def regenerate_assistant_message(user, message_id: int) -> dict:
    """Re-run KB retrieval and the active AI provider for an existing assistant turn."""
    assistant_msg = db.session.get(Message, message_id)
    if not assistant_msg or assistant_msg.sender != "assistant":
        raise APIError("Assistant message not found.", 404)

    conversation = assistant_msg.conversation
    if not conversation or conversation.user_id != user.id:
        raise APIError("You do not have permission to regenerate this message.", 403)

    ordered_msgs = list(conversation.messages)
    try:
        target_idx = next(i for i, m in enumerate(ordered_msgs) if m.id == assistant_msg.id)
    except StopIteration as exc:
        raise APIError("Message not found in conversation.", 404) from exc

    # Locate the user message that prompted this assistant response
    user_msg = None
    user_idx = -1
    for i in range(target_idx - 1, -1, -1):
        if ordered_msgs[i].sender == "user":
            user_msg = ordered_msgs[i]
            user_idx = i
            break

    if not user_msg:
        raise APIError("Original user question could not be found for regeneration.", 400)

    prior_history = [
        {"sender": m.sender, "message": m.message}
        for m in ordered_msgs[max(0, user_idx - 8):user_idx]
    ]

    search_query = _expand_followup_query(user_msg.message, prior_history)
    retrieved_chunks = retriever.retrieve(search_query, top_k=4)

    provider, provider_status = get_ai_provider()
    fallback_note = None
    try:
        ai_response = provider.generate_response(
            message=user_msg.message,
            retrieved_chunks=retrieved_chunks,
            conversation_history=prior_history,
            session_id=conversation.watsonx_session_id,
        )
    except AIProviderError as exc:
        logger.error("Regenerate failed with provider '%s': %s", provider.provider_name, exc)
        if current_app.config.get("AI_FALLBACK_TO_MOCK", True) and not provider.is_mock:
            fallback_note = f"Live IBM provider unavailable ({exc}). Regenerated using local Mock AI fallback."
            mock = MockAIProvider()
            ai_response = mock.generate_response(
                message=user_msg.message,
                retrieved_chunks=retrieved_chunks,
                conversation_history=prior_history,
            )
            ai_response.provider_label = "Mock AI Provider (API Error Fallback)"
            provider_status["fallback_active"] = True
            provider_status["is_mock"] = True
            provider_status["ibm_connected"] = False
            provider_status["status_note"] = fallback_note
        else:
            raise APIError(f"AI service error: {exc}", 502) from exc

    if ai_response.session_id:
        conversation.watsonx_session_id = ai_response.session_id

    assistant_msg.message = ai_response.answer
    assistant_msg.intent = ai_response.intent
    assistant_msg.confidence = ai_response.confidence
    assistant_msg.sources_json = json.dumps(ai_response.sources)
    assistant_msg.needs_escalation = ai_response.needs_escalation
    assistant_msg.provider_name = ai_response.provider_name
    assistant_msg.is_mock = ai_response.is_mock
    assistant_msg.feedback = None
    assistant_msg.feedback_comment = None
    conversation.updated_at = datetime.now(timezone.utc)
    db.session.commit()

    follow_ups = FOLLOW_UP_SUGGESTIONS.get(
        ai_response.intent, FOLLOW_UP_SUGGESTIONS["general_hr_query"]
    )
    return {
        "conversation": conversation.to_dict(include_messages=False),
        "assistant_message": assistant_msg.to_dict(),
        "suggested_category": ai_response.suggested_category,
        "follow_up_questions": follow_ups,
        "provider_status": provider_status,
        "fallback_notice": fallback_note,
    }


def clear_user_history(user, conversation_id: int | None = None) -> int:
    provider, _ = get_ai_provider()
    if conversation_id is not None:
        conversation = db.session.get(Conversation, conversation_id)
        if not conversation or conversation.user_id != user.id:
            raise APIError("Conversation not found.", 404)
        if conversation.watsonx_session_id:
            provider.close_session(conversation.watsonx_session_id)
        db.session.delete(conversation)
        db.session.commit()
        return 1

    conversations = Conversation.query.filter_by(user_id=user.id).all()
    count = len(conversations)
    for conv in conversations:
        if conv.watsonx_session_id:
            provider.close_session(conv.watsonx_session_id)
        db.session.delete(conv)
    db.session.commit()
    return count
