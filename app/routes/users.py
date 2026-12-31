import re
from datetime import datetime, timezone

from flask import Blueprint, jsonify, request
from flask_jwt_extended import (
    create_access_token,
    get_jwt,
    get_jwt_identity,
    jwt_required,
)
from sqlalchemy.exc import IntegrityError

from ..extensions import db
from ..models import AdminUser, CustomerUser, LoginAttempt, RevokedToken
from .auth import (
    _email_fingerprint,
    _login_limit,
    _record_failed_login,
)


users_bp = Blueprint("users", __name__, url_prefix="/api/users")
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _user_from_token():
    claims = get_jwt()
    if claims.get("principal") != "customer":
        return None
    try:
        user_id = int(get_jwt_identity())
    except (TypeError, ValueError):
        return None
    user = db.session.get(CustomerUser, user_id)
    if user is None or not user.is_active:
        return None
    return user


def _issue_customer_token(user: CustomerUser) -> str:
    return create_access_token(
        identity=str(user.id),
        additional_claims={"principal": "customer", "role": "customer"},
    )


@users_bp.post("/register")
def register():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="Bad request", message="A JSON object is required"), 400

    full_name = payload.get("full_name")
    email = payload.get("email")
    password = payload.get("password")
    phone_number = payload.get("phone_number", "")
    if (
        not isinstance(full_name, str)
        or not full_name.strip()
        or len(full_name.strip()) > 120
    ):
        return jsonify(error="Bad request", message="Enter your name (up to 120 characters)"), 400
    if (
        not isinstance(email, str)
        or len(email) > 254
        or not EMAIL_PATTERN.fullmatch(email.strip())
    ):
        return jsonify(error="Bad request", message="Enter a valid email address"), 400
    if not isinstance(password, str) or len(password) < 12 or len(password) > 1024:
        return jsonify(error="Bad request", message="Password must contain 12 to 1024 characters"), 400
    if (
        not isinstance(phone_number, str)
        or len(phone_number.strip()) > 50
    ):
        return jsonify(error="Bad request", message="Phone number is invalid"), 400

    normalized_email = email.strip().lower()
    if (
        CustomerUser.query.filter_by(email=normalized_email).first()
        or AdminUser.query.filter_by(email=normalized_email).first()
    ):
        return jsonify(error="Conflict", message="An account with this email already exists"), 409

    user = CustomerUser(
        email=normalized_email,
        full_name=full_name.strip(),
        phone_number=phone_number.strip() or None,
    )
    user.set_password(password)
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(error="Conflict", message="An account with this email already exists"), 409

    return jsonify(
        message="Your account has been created",
        access_token=_issue_customer_token(user),
        user=user.to_dict(),
    ), 201


@users_bp.post("/login")
def login():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="Bad request", message="A JSON object is required"), 400
    email = payload.get("email")
    password = payload.get("password")
    if (
        not isinstance(email, str)
        or not isinstance(password, str)
        or not email.strip()
        or not password
        or len(email) > 254
        or len(password) > 1024
    ):
        return jsonify(error="Bad request", message="Email and password are required"), 400

    normalized_email = email.strip().lower()
    email_hash = _email_fingerprint(normalized_email)
    ip_address = request.remote_addr or "unknown"
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    limit_response = _login_limit(email_hash, ip_address, now)
    if limit_response:
        return limit_response

    user = CustomerUser.query.filter_by(email=normalized_email).first()
    if user is None or not user.is_active or not user.check_password(password):
        _record_failed_login(email_hash, ip_address, now)
        return jsonify(error="Unauthorized", message="Email or password is incorrect"), 401

    LoginAttempt.query.filter(
        LoginAttempt.email_hash == email_hash,
        LoginAttempt.ip_address == ip_address,
    ).delete(synchronize_session=False)
    user.last_login_at = datetime.now(timezone.utc)
    db.session.commit()
    return jsonify(access_token=_issue_customer_token(user), user=user.to_dict())


@users_bp.get("/me")
@jwt_required()
def me():
    user = _user_from_token()
    if user is None:
        return jsonify(error="Unauthorized", message="Customer account is unavailable"), 401
    return jsonify(user=user.to_dict())


@users_bp.post("/logout")
@jwt_required()
def logout():
    if _user_from_token() is None:
        return jsonify(error="Unauthorized", message="Customer account is unavailable"), 401
    db.session.add(RevokedToken(jti=get_jwt()["jti"]))
    db.session.commit()
    return jsonify(message="Signed out")
