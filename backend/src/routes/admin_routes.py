from flask import Blueprint
from src.auth.decorators import admin_required
from src.controllers.admin_controller import (
    get_conversation_for_admin,
    get_real_analytics,
    list_all_conversations,
    list_employees,
    update_employee_role,
)

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")

admin_bp.get("/employees")(admin_required(list_employees))
admin_bp.put("/employees/<int:user_id>/role")(admin_required(update_employee_role))
admin_bp.get("/conversations")(admin_required(list_all_conversations))
admin_bp.get("/conversations/<int:conversation_id>")(admin_required(get_conversation_for_admin))
admin_bp.get("/analytics")(admin_required(get_real_analytics))
