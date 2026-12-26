from flask import Blueprint
from src.auth.decorators import admin_required
from src.controllers.agent_assist_controller import (
    analyze_query,
    list_agent_assist_logs,
    submit_suggestion_decision,
    summarize_for_agent,
)

agent_assist_bp = Blueprint("agent_assist", __name__, url_prefix="/api/agent-assist")

agent_assist_bp.post("/analyze")(admin_required(analyze_query))
agent_assist_bp.post("/suggestions/<int:log_id>/decision")(admin_required(submit_suggestion_decision))
agent_assist_bp.get("/logs")(admin_required(list_agent_assist_logs))
agent_assist_bp.post("/conversations/<int:conversation_id>/summary")(admin_required(summarize_for_agent))
