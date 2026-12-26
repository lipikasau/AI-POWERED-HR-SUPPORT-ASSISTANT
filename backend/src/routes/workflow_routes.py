from flask import Blueprint
from src.auth.decorators import admin_required, token_required
from src.controllers.workflow_controller import (
    escalate_workflow,
    execute_hr_workflow,
    get_workflow_status,
    list_notifications,
    list_workflow_executions,
    mark_notification_read,
)

workflow_bp = Blueprint("workflows", __name__, url_prefix="/api/workflows")

workflow_bp.get("/status")(token_required(get_workflow_status))
workflow_bp.post("/hr-query")(token_required(execute_hr_workflow))
workflow_bp.post("/escalate")(token_required(escalate_workflow))
workflow_bp.get("/executions")(token_required(list_workflow_executions))
workflow_bp.get("/notifications")(admin_required(list_notifications))
workflow_bp.put("/notifications/<int:notification_id>/read")(admin_required(mark_notification_read))
