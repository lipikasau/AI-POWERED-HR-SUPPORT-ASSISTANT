from flask import g, jsonify, request
from src.auth.jwt_handler import create_access_token
from src.database import db
from src.models.user import User
from src.utils.errors import APIError
from src.utils.validators import is_valid_email, sanitize_text, validate_password_strength


def register_user():
    data = request.get_json(silent=True) or {}
    name = sanitize_text(data.get("name"), 120)
    email = sanitize_text(data.get("email"), 180).lower()
    password = data.get("password") or ""
    department = sanitize_text(data.get("department") or "General", 100)

    if len(name) < 2:
        raise APIError("Full name must be at least 2 characters.", 400)
    if not is_valid_email(email):
        raise APIError("Please provide a valid email address.", 400)
    valid_pw, pw_msg = validate_password_strength(password)
    if not valid_pw:
        raise APIError(pw_msg, 400)

    if User.query.filter_by(email=email).first():
        raise APIError("An account with this email already exists.", 409)

    # Always register self-signup users as employees (never allow client-supplied admin role)
    user = User(name=name, email=email, role="employee", department=department)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()

    token = create_access_token(user.id, user.role, user.email)
    return jsonify({"token": token, "user": user.to_dict()}), 201


def login_user():
    data = request.get_json(silent=True) or {}
    email = sanitize_text(data.get("email"), 180).lower()
    password = data.get("password") or ""

    if not email or not password:
        raise APIError("Email and password are required.", 400)

    user = User.query.filter_by(email=email).first()
    if not user or not user.check_password(password):
        raise APIError("Invalid email or password.", 401)

    token = create_access_token(user.id, user.role, user.email)
    return jsonify({"token": token, "user": user.to_dict()}), 200


def get_profile():
    return jsonify({"user": g.current_user.to_dict()}), 200
