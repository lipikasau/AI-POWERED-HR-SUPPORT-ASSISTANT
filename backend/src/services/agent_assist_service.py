import json
from datetime import datetime, timezone
from src.ai.mock_provider import detect_intent_and_category
from src.ai.provider_factory import get_ai_provider
from src.database import db
from src.models.automation import AgentAssistLog
from src.models.conversation import Conversation
from src.services.retrieval_service import retriever
from src.utils.errors import APIError
from src.utils.validators import sanitize_text

NEXT_BEST_ACTIONS = {
    "leave_policy": [
        "Verify the employee's remaining leave balance in the HR portal.",
        "Confirm whether supporting documents (e.g., medical certificate) are required.",
        "Share the cited leave policy document and confirm manager approval steps.",
    ],
    "attendance_policy": [
        "Check biometric/portal check-in logs for the requested date.",
        "Verify whether the request falls within the 3-day regularization window.",
        "Notify the reporting manager if approval is still pending.",
    ],
    "payroll_salary": [
        "Verify the employee's bank/payroll cycle status before responding.",
        "Confirm no sensitive personal payroll data is exposed in chat.",
        "Escalate billing/deduction discrepancies to the Payroll Operations specialist.",
    ],
    "benefits_insurance": [
        "Check enrollment window eligibility or qualifying life event dates.",
        "Share the required dependent verification checklist.",
        "Confirm submission deadline for reimbursement receipts.",
    ],
    "wfh_policy": [
        "Verify role eligibility for hybrid/temporary remote arrangements.",
        "Remind the employee about VPN and MFA security compliance.",
        "Coordinate manager sign-off for extended remote work requests.",
    ],
    "onboarding_recruitment": [
        "Confirm pre-joining document completion status in the onboarding portal.",
        "Share Day 1 orientation schedule and IT asset checklist.",
        "Verify 30/60/90-day probation review milestones with the manager.",
    ],
    "documentation": [
        "Confirm employee clearance/employment verification eligibility.",
        "Create a tracked fulfillment task for the requested HR letter.",
        "Communicate standard turnaround time from the policy document.",
    ],
    "technical_support": [
        "Route laptop, VPN, or portal access issues to IT Service Desk.",
        "Verify MFA/password reset security requirements.",
        "Track resolution SLA and follow up with the employee.",
    ],
    "holiday_calendar": [
        "Share the current holiday calendar excerpt and floating holiday rules.",
        "Confirm whether Comp-Off eligibility applies for on-call coverage.",
    ],
    "company_rules": [
        "Quote the exact policy section neutrally and professionally.",
        "Flag sensitive conduct/harassment concerns for confidential HR review.",
    ],
    "general_hr_query": [
        "Clarify missing details (dates, department, or policy type) with the employee.",
        "Search uploaded documents using alternate keywords.",
        "Convert to an assigned HR support ticket if policy guidance is unavailable.",
    ],
}


def build_conversation_summary(messages: list[dict]) -> str:
    """Create a concise, strictly grounded summary of an HR conversation."""
    if not messages:
        return "No messages recorded in this conversation yet."

    user_msgs = [m.get("message", "").strip() for m in messages if m.get("sender") == "user"]
    asst_msgs = [m for m in messages if m.get("sender") == "assistant"]
    intents = sorted(
        {m.get("intent", "") for m in asst_msgs if m.get("intent") and m.get("intent") not in {"greeting", "gratitude"}}
    )
    sources = sorted(
        {
            s.get("filename", "")
            for m in asst_msgs
            for s in (m.get("sources") or [])
            if s.get("filename")
        }
    )
    escalated = any(m.get("needs_escalation") for m in asst_msgs)

    first_q = user_msgs[0][:140] if user_msgs else "General inquiry"
    parts = [
        f"Conversation contains {len(user_msgs)} employee question(s) and {len(asst_msgs)} assistant response(s).",
        f"Primary topic opened: \"{first_q}\".",
    ]
    if intents:
        parts.append(f"Detected intent(s): {', '.join(i.replace('_', ' ') for i in intents)}.")
    if sources:
        parts.append(f"Referenced policy source(s): {', '.join(sources)}.")
    parts.append(
        "Status: Escalation / human HR follow-up recommended."
        if escalated
        else "Status: Answered using uploaded knowledge-base documents."
    )
    return " ".join(parts)


def analyze_for_agent(
    agent_user,
    query: str,
    conversation_id: int | None = None,
    ticket_id: int | None = None,
) -> dict:
    """Generate Agent Assist intelligence: intent, KB citations, draft reply, summary, next best actions."""
    cleaned_query = sanitize_text(query, 2500)
    history = []
    conv = None

    if conversation_id is not None:
        conv = db.session.get(Conversation, conversation_id)
        if not conv:
            raise APIError("Conversation not found.", 404)
        history = [m.to_dict() for m in conv.messages]
        if not cleaned_query:
            user_msgs = [m["message"] for m in history if m["sender"] == "user"]
            cleaned_query = user_msgs[-1] if user_msgs else ""

    if not cleaned_query:
        raise APIError("Please provide an employee query or select a conversation.", 400)

    intent, category = detect_intent_and_category(cleaned_query)
    retrieved = retriever.retrieve(cleaned_query, top_k=4)
    ai_provider, provider_status = get_ai_provider()
    ai_resp = ai_provider.generate_response(
        message=cleaned_query,
        retrieved_chunks=retrieved,
        conversation_history=history[-6:] if history else None,
    )

    # Frame draft response clearly as an agent-ready reply
    if ai_resp.needs_escalation and not ai_resp.sources:
        draft_reply = (
            "Hello,\n\n"
            "Thank you for reaching out to HR. Our currently indexed policy documents do not "
            "explicitly specify the answer to your request, so I am reviewing this internally "
            "with the relevant HR team to ensure we give you accurate guidance.\n\n"
            "I will follow up shortly with a confirmed response.\n\nBest regards,\nHR Support Team"
        )
    else:
        draft_reply = (
            f"Hello,\n\n"
            f"Thank you for contacting HR regarding your {category.lower()} question.\n\n"
            f"{ai_resp.answer}\n\n"
            f"Please let me know if you need any further clarification.\n\nBest regards,\nHR Support Team"
        )

    summary = (
        build_conversation_summary(history)
        if history
        else (
            f"Single employee query categorized as {category} (intent: {intent.replace('_', ' ')}). "
            f"{len(ai_resp.sources)} supporting policy document(s) retrieved."
        )
    )
    next_actions = list(NEXT_BEST_ACTIONS.get(intent, NEXT_BEST_ACTIONS["general_hr_query"]))
    if ai_resp.needs_escalation:
        next_actions.insert(0, "Human review required: policy coverage confidence is low.")

    log = AgentAssistLog(
        agent_id=agent_user.id,
        conversation_id=conv.id if conv else None,
        ticket_id=ticket_id,
        employee_query=cleaned_query,
        detected_intent=intent,
        confidence=ai_resp.confidence,
        suggested_response=draft_reply,
        action_taken="pending",
        summary=summary,
        next_best_actions_json=json.dumps(next_actions),
        sources_json=json.dumps(ai_resp.sources),
        provider_name=ai_resp.provider_name,
        is_mock=ai_resp.is_mock,
    )
    db.session.add(log)
    db.session.commit()

    return {
        "suggestion": log.to_dict(),
        "retrieved_chunks": retrieved,
        "provider_status": provider_status,
        "suggested_category": category,
        "needs_escalation": ai_resp.needs_escalation,
    }


def record_agent_decision(log_id: int, agent_user, action: str, final_response: str = "") -> AgentAssistLog:
    log = db.session.get(AgentAssistLog, log_id)
    if not log:
        raise APIError("Agent Assist suggestion not found.", 404)

    normalized = (action or "").strip().lower()
    if normalized not in {"accepted", "edited", "rejected"}:
        raise APIError("Action must be 'accepted', 'edited', or 'rejected'.", 400)

    log.action_taken = normalized
    log.agent_id = agent_user.id
    if normalized == "accepted":
        log.final_response = log.suggested_response
    elif normalized == "edited":
        cleaned_final = sanitize_text(final_response, 4000)
        if len(cleaned_final) < 5:
            raise APIError("Please provide an edited response of at least 5 characters.", 400)
        log.final_response = cleaned_final
    else:
        log.final_response = ""

    log.reviewed_at = datetime.now(timezone.utc)
    db.session.commit()
    return log
