from flask import Blueprint
from src.auth.decorators import admin_required, token_required
from src.controllers.ticket_controller import (
    assign_support_ticket,
    change_ticket_status,
    create_support_ticket,
    get_ticket,
    list_tickets,
)

tickets_bp = Blueprint("tickets", __name__, url_prefix="/api/tickets")

tickets_bp.post("")(token_required(create_support_ticket))
tickets_bp.get("")(token_required(list_tickets))
tickets_bp.get("/<int:ticket_id>")(token_required(get_ticket))
tickets_bp.put("/<int:ticket_id>/status")(admin_required(change_ticket_status))
tickets_bp.put("/<int:ticket_id>/assign")(admin_required(assign_support_ticket))
