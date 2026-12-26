from functools import wraps
import jwt
from flask import g, jsonify, request
from src.auth.jwt_handler import decode_access_token
from src.database import db
from src.models.user import User


def _extract_bearer_token() -> str | None:
    auth_header = request.headers.get("Authorization", "")
    parts = auth_header.split()
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1].strip()
    return None


def token_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        token = _extract_bearer_token()
        if not token:
            return jsonify({"error": "Authentication required. Missing bearer token."}), 401
        try:
            payload = decode_access_token(token)
            user_id = int(payload.get("sub", 0))
        except jwt.ExpiredSignatureError:
            return jsonify({"error": "Session expired. Please log in again."}), 401
        except (jwt.InvalidTokenError, ValueError, TypeError):
            return jsonify({"error": "Invalid authentication token."}), 401

        user = db.session.get(User, user_id)
        if not user:
            return jsonify({"error": "User account not found."}), 401

        g.current_user = user
        return fn(*args, **kwargs)

    return wrapper


def admin_required(fn):
    @wraps(fn)
    @token_required
    def wrapper(*args, **kwargs):
        if g.current_user.role != "admin":
            return jsonify({"error": "Admin privileges are required for this action."}), 403
        return fn(*args, **kwargs)

    return wrapper
