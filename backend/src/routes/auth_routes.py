from flask import Blueprint
from src.auth.decorators import token_required
from src.controllers.auth_controller import get_profile, login_user, register_user

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")

auth_bp.post("/register")(register_user)
auth_bp.post("/login")(login_user)
auth_bp.get("/profile")(token_required(get_profile))
