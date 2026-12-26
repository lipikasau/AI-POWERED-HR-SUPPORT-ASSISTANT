import json
import logging
import time
import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timezone
import requests
from flask import current_app
from src.ai.mock_provider import detect_intent_and_category
from src.ai.provider_factory import get_ai_provider
from src.database import db
from src.models.automation import WorkflowExecution
from src.models.user import User
from src.services.notification_service import send_hr_notification
from src.services.retrieval_service import retriever
from src.services.ticket_service import create_ticket

logger = logging.getLogger(__name__)

IBM_CLOUD_IAM_URL = "https://iam.cloud.ibm.com/identity/token"
SAAS_IAM_URL_TEMPLATE = (
    "https://account-iam.platform.saas.ibm.com/api/2.0/services/{instance_id}/apikeys/token"
)


def _infer_priority(query: str) -> str:
    lowered = (query or "").lower()
    if any(k in lowered for k in ["urgent", "emergency", "stolen", "hacked", "security breach", "blocked"]):
        return "Urgent"
    if any(k in lowered for k in ["salary missing", "payroll", "not paid", "payslip", "deadline", "visa"]):
        return "High"
    if any(k in lowered for k in ["calendar", "holiday list", "dress code", "general"]):
        return "Low"
    return "Medium"


class OrchestrateAdapter(ABC):
    adapter_name: str = "base"
    adapter_label: str = "Base Orchestrate Adapter"
    is_mock: bool = True

    @abstractmethod
    def is_configured(self) -> bool:
        pass

    @abstractmethod
    def execute_hr_flow(self, query: str, context: dict) -> dict:
        pass


class MockOrchestrateAdapter(OrchestrateAdapter):
    """Transparent local workflow orchestrator mirroring IBM watsonx Orchestrate flows."""

    adapter_name = "mock_orchestrate"
    adapter_label = "Mock Workflow Adapter (Local Demo Mode)"
    is_mock = True

    def is_configured(self) -> bool:
        return True

    def execute_hr_flow(self, query: str, context: dict) -> dict:
        intent, category = detect_intent_and_category(query)
        priority = _infer_priority(query)
        return {
            "orchestrate_note": "Simulated locally by MockOrchestrateAdapter (live watsonx Orchestrate not connected).",
            "intent": intent,
            "recommended_category": category,
            "recommended_priority": priority,
            "is_mock": True,
        }


class WatsonxOrchestrateAdapter(OrchestrateAdapter):
    """IBM watsonx Orchestrate REST API adapter.

    Token exchange:
      - IBM Cloud IAM: POST https://iam.cloud.ibm.com/identity/token
      - AWS/SaaS: POST https://account-iam.platform.saas.ibm.com/api/2.0/services/{instance_id}/apikeys/token
    Flow/Agent invocation:
      - POST {url}/v1/orchestrate/{flow_id}/chat/completions
    """

    adapter_name = "watsonx_orchestrate"
    adapter_label = "IBM watsonx Orchestrate (Live)"
    is_mock = False

    def __init__(
        self,
        api_key: str,
        service_url: str,
        flow_id: str,
        instance_id: str = "",
        deployment_type: str = "ibm_cloud",
        timeout_seconds: int = 25,
    ):
        self.api_key = (api_key or "").strip()
        self.service_url = (service_url or "").strip().rstrip("/")
        self.flow_id = (flow_id or "").strip()
        self.instance_id = (instance_id or "").strip()
        self.deployment_type = (deployment_type or "ibm_cloud").strip().lower()
        self.timeout_seconds = timeout_seconds
        self._cached_token: str | None = None
        self._token_expires_at: float = 0.0

    def is_configured(self) -> bool:
        base_ok = bool(self.api_key and self.service_url and self.flow_id)
        if self.deployment_type == "saas":
            return base_ok and bool(self.instance_id)
        return base_ok

    def _get_bearer_token(self, force_refresh: bool = False) -> str:
        now = time.time()
        if not force_refresh and self._cached_token and now < self._token_expires_at:
            return self._cached_token

        if self.deployment_type == "saas":
            token_url = SAAS_IAM_URL_TEMPLATE.format(instance_id=self.instance_id)
            resp = requests.post(
                token_url,
                headers={"Content-Type": "application/json", "Accept": "application/json"},
                json={"apikey": self.api_key},
                timeout=self.timeout_seconds,
            )
            resp.raise_for_status()
            data = resp.json()
            token = data.get("token") or data.get("access_token")
            expires_in = int(data.get("expires_in", 3600))
        else:
            resp = requests.post(
                IBM_CLOUD_IAM_URL,
                headers={"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"},
                data={
                    "grant_type": "urn:ibm:params:oauth:grant-type:apikey",
                    "apikey": self.api_key,
                },
                timeout=self.timeout_seconds,
            )
            resp.raise_for_status()
            data = resp.json()
            token = data.get("access_token")
            expires_in = int(data.get("expires_in", 3600))

        if not token:
            raise RuntimeError("watsonx Orchestrate token response did not contain a bearer token.")
        self._cached_token = token
        self._token_expires_at = now + max(60, expires_in - 60)
        return token

    def execute_hr_flow(self, query: str, context: dict) -> dict:
        if not self.is_configured():
            raise RuntimeError("IBM watsonx Orchestrate credentials are incomplete.")

        token = self._get_bearer_token(force_refresh=False)
        endpoint = f"{self.service_url}/v1/orchestrate/{self.flow_id}/chat/completions"
        payload = {
            "stream": False,
            "messages": [
                {
                    "role": "user",
                    "content": query,
                }
            ],
        }
        resp = requests.post(
            endpoint,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=self.timeout_seconds,
        )
        if resp.status_code == 401:
            token = self._get_bearer_token(force_refresh=True)
            resp = requests.post(
                endpoint,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=self.timeout_seconds,
            )
        resp.raise_for_status()
        data = resp.json()
        choices = data.get("choices", [])
        message_content = ""
        if choices:
            message_content = choices[0].get("message", {}).get("content", "")

        intent, category = detect_intent_and_category(query)
        return {
            "orchestrate_note": message_content or "Executed via IBM watsonx Orchestrate flow.",
            "intent": intent,
            "recommended_category": category,
            "recommended_priority": _infer_priority(query),
            "is_mock": False,
        }


def get_orchestrate_adapter() -> tuple[OrchestrateAdapter, dict]:
    cfg = current_app.config
    requested = (cfg.get("ORCHESTRATE_PROVIDER") or "mock").strip().lower()
    fallback = bool(cfg.get("ORCHESTRATE_FALLBACK_TO_MOCK", True))

    live = WatsonxOrchestrateAdapter(
        api_key=cfg.get("ORCHESTRATE_API_KEY", ""),
        service_url=cfg.get("ORCHESTRATE_URL", ""),
        flow_id=cfg.get("ORCHESTRATE_FLOW_ID", ""),
        instance_id=cfg.get("ORCHESTRATE_INSTANCE_ID", ""),
        deployment_type=cfg.get("ORCHESTRATE_DEPLOYMENT_TYPE", "ibm_cloud"),
    )

    if requested == "watsonx_orchestrate" and live.is_configured():
        return live, {
            "requested_provider": requested,
            "active_adapter": live.adapter_name,
            "adapter_label": live.adapter_label,
            "is_mock": False,
            "live_connected": True,
            "status_note": "Connected to IBM watsonx Orchestrate REST API.",
        }

    mock = MockOrchestrateAdapter()
    fallback_active = requested == "watsonx_orchestrate" and fallback
    return mock, {
        "requested_provider": requested,
        "active_adapter": mock.adapter_name,
        "adapter_label": (
            "Mock Orchestrate Adapter (Fallback — IBM credentials missing)"
            if fallback_active
            else mock.adapter_label
        ),
        "is_mock": True,
        "live_connected": False,
        "fallback_active": fallback_active,
        "status_note": (
            "ORCHESTRATE_API_KEY, ORCHESTRATE_URL, or ORCHESTRATE_FLOW_ID missing; running local mock workflow."
            if fallback_active
            else "Running local MockOrchestrateAdapter (ORCHESTRATE_PROVIDER=mock). Live Orchestrate not connected."
        ),
    }


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def run_hr_query_workflow(user, query: str, auto_create_ticket: bool = False) -> dict:
    """Execute the full HR Support Automation workflow and persist step-by-step audit trace."""
    run_id = f"WF-{uuid.uuid4().hex[:10].upper()}"
    adapter, adapter_status = get_orchestrate_adapter()
    steps = []

    # Step 1: Query received
    steps.append(
        {
            "step": 1,
            "name": "Employee Query Submitted",
            "status": "completed",
            "detail": f"Received query from {user.name} ({user.role}).",
            "timestamp": _now_iso(),
        }
    )

    # Step 2: Orchestrate / Intent analysis
    try:
        flow_meta = adapter.execute_hr_flow(query, {"user_id": user.id, "role": user.role})
    except Exception as exc:
        logger.warning("Live Orchestrate failed, falling back to MockOrchestrateAdapter: %s", exc)
        mock = MockOrchestrateAdapter()
        flow_meta = mock.execute_hr_flow(query, {"user_id": user.id})
        adapter_status["fallback_active"] = True
        adapter_status["is_mock"] = True
        adapter_status["live_connected"] = False
        adapter_status["status_note"] = f"Live Orchestrate failed ({exc}); fell back to mock."

    intent = flow_meta["intent"]
    category = flow_meta["recommended_category"]
    priority = flow_meta["recommended_priority"]
    steps.append(
        {
            "step": 2,
            "name": "AI Intent & Triage Analysis",
            "status": "completed",
            "detail": f"Intent: {intent} | Category: {category} | Priority: {priority}",
            "timestamp": _now_iso(),
        }
    )

    # Step 3: Semantic HR Knowledge Base Search
    retrieved = retriever.retrieve(query, top_k=4)
    steps.append(
        {
            "step": 3,
            "name": "HR Knowledge Base Vector Search",
            "status": "completed",
            "detail": f"Retrieved {len(retrieved)} matching chunk(s). Top score: {retrieved[0]['score'] if retrieved else 0.0}",
            "timestamp": _now_iso(),
        }
    )

    # Step 4: AI Provider grounded answer check
    ai_provider, ai_status = get_ai_provider()
    ai_resp = ai_provider.generate_response(query, retrieved)
    outcome = "escalation_offered" if ai_resp.needs_escalation else "answered"

    steps.append(
        {
            "step": 4,
            "name": "Policy Answer Evaluation",
            "status": "completed",
            "detail": (
                "No confident policy match found — escalation recommended."
                if ai_resp.needs_escalation
                else f"Grounded answer generated from {len(ai_resp.sources)} source document(s)."
            ),
            "timestamp": _now_iso(),
        }
    )

    ticket = None
    notification = None
    if ai_resp.needs_escalation and auto_create_ticket:
        # Auto-assign to first available admin agent
        default_agent = User.query.filter_by(role="admin").order_by(User.id.asc()).first()
        ticket = create_ticket(
            user,
            {
                "category": category,
                "priority": priority,
                "subject": f"Escalated: {query[:90]}",
                "description": (
                    f"Auto-escalated via HR Automation Workflow ({run_id}).\n\n"
                    f"Employee Question:\n{query}"
                ),
            },
        )
        ticket.workflow_run_id = run_id
        if default_agent:
            ticket.assigned_to_id = default_agent.id
        db.session.commit()
        outcome = "ticket_created"

        steps.append(
            {
                "step": 5,
                "name": "Support Ticket Created & Assigned",
                "status": "completed",
                "detail": f"Created {ticket.ticket_number} ({category} / {priority})"
                + (f" → Assigned to {default_agent.name}" if default_agent else ""),
                "timestamp": _now_iso(),
            }
        )

        notification = send_hr_notification(
            title=f"New Escalated Ticket: {ticket.ticket_number}",
            message=f"{user.name} escalated a {priority}-priority {category} query via workflow {run_id}.",
            related_ticket_id=ticket.id,
            recipient_role="admin",
            metadata={"run_id": run_id, "ticket_number": ticket.ticket_number},
        )
        steps.append(
            {
                "step": 6,
                "name": "HR Team Notified",
                "status": "completed",
                "detail": f"Channel: {notification.channel} | Status: {notification.delivery_status}",
                "timestamp": _now_iso(),
            }
        )
    else:
        steps.append(
            {
                "step": 5,
                "name": "Escalation Decision",
                "status": "completed",
                "detail": (
                    "Escalation offered to employee (manual confirmation required)."
                    if ai_resp.needs_escalation
                    else "Answered directly — no support ticket required."
                ),
                "timestamp": _now_iso(),
            }
        )

    execution = WorkflowExecution(
        run_id=run_id,
        user_id=user.id,
        workflow_type="hr_support_automation",
        adapter_name=adapter_status["active_adapter"],
        is_mock=adapter_status["is_mock"],
        input_query=query,
        outcome=outcome,
        ticket_id=ticket.id if ticket else None,
        steps_json=json.dumps(steps),
        status="completed",
    )
    db.session.add(execution)
    db.session.commit()

    return {
        "execution": execution.to_dict(),
        "answer": ai_resp.to_dict(),
        "ticket": ticket.to_dict(include_history=True) if ticket else None,
        "notification": notification.to_dict() if notification else None,
        "orchestrate_status": adapter_status,
        "ai_status": ai_status,
    }


def escalate_via_workflow(user, payload: dict) -> dict:
    """Create an HR support ticket through the tracked Orchestrate escalation workflow."""
    run_id = f"WF-{uuid.uuid4().hex[:10].upper()}"
    _, adapter_status = get_orchestrate_adapter()
    query = (payload.get("query") or payload.get("description") or "").strip()
    inferred_intent, inferred_cat = detect_intent_and_category(query)
    category = payload.get("category") or inferred_cat
    priority = payload.get("priority") or _infer_priority(query)
    subject = payload.get("subject") or f"HR Escalation: {query[:75]}"
    description = payload.get("description") or query

    default_agent = User.query.filter_by(role="admin").order_by(User.id.asc()).first()
    ticket = create_ticket(
        user,
        {
            "category": category,
            "priority": priority,
            "subject": subject,
            "description": description,
        },
    )
    ticket.workflow_run_id = run_id
    if default_agent:
        ticket.assigned_to_id = default_agent.id
    db.session.commit()

    notification = send_hr_notification(
        title=f"Escalated HR Ticket: {ticket.ticket_number}",
        message=f"{user.name} submitted a {priority} {category} request via workflow {run_id}.",
        related_ticket_id=ticket.id,
        recipient_role="admin",
        metadata={"run_id": run_id, "ticket_number": ticket.ticket_number},
    )

    steps = [
        {"step": 1, "name": "Query Analyzed", "status": "completed", "detail": f"Intent: {inferred_intent}", "timestamp": _now_iso()},
        {"step": 2, "name": "Ticket Created", "status": "completed", "detail": f"ID: {ticket.ticket_number} ({category} / {priority})", "timestamp": _now_iso()},
        {"step": 3, "name": "Auto-Assigned to HR", "status": "completed", "detail": f"Assigned to: {default_agent.name if default_agent else 'Unassigned'}", "timestamp": _now_iso()},
        {"step": 4, "name": "HR Team Notified", "status": "completed", "detail": f"{notification.channel} ({notification.delivery_status})", "timestamp": _now_iso()},
    ]

    execution = WorkflowExecution(
        run_id=run_id,
        user_id=user.id,
        workflow_type="ticket_escalation",
        adapter_name=adapter_status["active_adapter"],
        is_mock=adapter_status["is_mock"],
        input_query=query,
        outcome="ticket_created",
        ticket_id=ticket.id,
        steps_json=json.dumps(steps),
        status="completed",
    )
    db.session.add(execution)
    db.session.commit()

    return {
        "execution": execution.to_dict(),
        "ticket": ticket.to_dict(include_history=True),
        "notification": notification.to_dict(),
        "orchestrate_status": adapter_status,
    }
