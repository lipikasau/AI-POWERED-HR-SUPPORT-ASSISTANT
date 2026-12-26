from flask import g, jsonify, request
from src.database import db
from src.models.automation import Notification, WorkflowExecution
from src.services.orchestrate_service import (
    escalate_via_workflow,
    get_orchestrate_adapter,
    run_hr_query_workflow,
)
from src.utils.errors import APIError
from src.utils.validators import sanitize_text


def get_workflow_status():
    _, adapter_status = get_orchestrate_adapter()
    return jsonify({"orchestrate_status": adapter_status}), 200


def execute_hr_workflow():
    data = request.get_json(silent=True) or {}
    query = sanitize_text(data.get("query") or "", 2000)
    auto_create = bool(data.get("auto_create_ticket", False))
    if not query:
        raise APIError("Workflow query cannot be empty.", 400)
    result = run_hr_query_workflow(g.current_user, query, auto_create_ticket=auto_create)
    return jsonify(result), 200


def escalate_workflow():
    data = request.get_json(silent=True) or {}
    result = escalate_via_workflow(g.current_user, data)
    return jsonify(result), 201


def list_workflow_executions():
    query = WorkflowExecution.query
    if g.current_user.role != "admin":
        query = query.filter_by(user_id=g.current_user.id)
    executions = (
        query.order_by(WorkflowExecution.created_at.desc(), WorkflowExecution.id.desc())
        .limit(40)
        .all()
    )
    _, adapter_status = get_orchestrate_adapter()
    return (
        jsonify(
            {
                "executions": [e.to_dict() for e in executions],
                "orchestrate_status": adapter_status,
            }
        ),
        200,
    )


def list_notifications():
    notifs = (
        Notification.query.order_by(Notification.created_at.desc(), Notification.id.desc())
        .limit(30)
        .all()
    )
    unread_count = Notification.query.filter_by(is_read=False).count()
    return (
        jsonify(
            {
                "notifications": [n.to_dict() for n in notifs],
                "unread_count": unread_count,
            }
        ),
        200,
    )


def mark_notification_read(notification_id: int):
    notif = db.session.get(Notification, notification_id)
    if not notif:
        raise APIError("Notification not found.", 404)
    notif.is_read = True
    db.session.commit()
    return jsonify({"notification": notif.to_dict()}), 200
