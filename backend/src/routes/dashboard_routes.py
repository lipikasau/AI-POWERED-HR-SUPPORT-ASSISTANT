from flask import Blueprint
from src.auth.decorators import token_required
from src.controllers.dashboard_controller import get_dashboard_stats

dashboard_bp = Blueprint("dashboard", __name__, url_prefix="/api/dashboard")

dashboard_bp.get("/stats")(token_required(get_dashboard_stats))
