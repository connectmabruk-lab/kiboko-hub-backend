import hashlib
import hmac
import math
from datetime import datetime, timedelta, timezone
from functools import wraps

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import (
    create_access_token,
    get_jwt,
    get_jwt_identity,
    jwt_required,
)

from ..extensions import db
from ..models import AdminUser, LoginAttempt, RevokedToken


auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")
LOGIN_WINDOW = timedelta(minutes=15)
LOGIN_ATTEMPT_LIMIT = 5


def _current_admin():
    claims = get_jwt()
    if claims.get("role") != "admin" or claims.get("principal") == "customer":
        return None
    try:
        admin_id = int(get_jwt_identity())
    except (TypeError, ValueError):
        return None
    return db.session.get(AdminUser, admin_id)


def _email_fingerprint(email: str) -> str:
    secret = current_app.config["SECRET_KEY"].encode("utf-8")
    return hmac.new(secret, email.encode("utf-8"), hashlib.sha256).hexdigest()


def _login_limit(email_hash: str, ip_address: str, now: datetime):
    cutoff = now - LOGIN_WINDOW
    attempts_for_email = LoginAttempt.query.filter(
        LoginAttempt.email_hash == email_hash,
        LoginAttempt.attempted_at >= cutoff,
    ).order_by(LoginAttempt.attempted_at.asc()).all()
    attempts_for_ip = LoginAttempt.query.filter(
        LoginAttempt.ip_address == ip_address,
        LoginAttempt.attempted_at >= cutoff,
    ).order_by(LoginAttempt.attempted_at.asc()).all()

    if (
        len(attempts_for_email) >= LOGIN_ATTEMPT_LIMIT
        or len(attempts_for_ip) >= LOGIN_ATTEMPT_LIMIT
    ):
        oldest = min(
            attempt.attempted_at
            for attempt in (attempts_for_email + attempts_for_ip)
        )
        retry_after = max(
            1, math.ceil((oldest + LOGIN_WINDOW - now).total_seconds())
        )
        response = jsonify(
            error="Too many requests",
            message="Too many sign-in attempts. Try again after the wait period.",
        )
        response.headers["Retry-After"] = str(retry_after)
        return response, 429
    return None


def _record_failed_login(email_hash: str, ip_address: str, now: datetime) -> None:
    LoginAttempt.query.filter(
        LoginAttempt.attempted_at < now - timedelta(days=1)
    ).delete(synchronize_session=False)
    db.session.add(
        LoginAttempt(
            email_hash=email_hash,
            ip_address=ip_address,
            attempted_at=now,
        )
    )
    db.session.commit()


def admin_required(function):
    @wraps(function)
    @jwt_required()
    def wrapped(*args, **kwargs):
        admin = _current_admin()
        if admin is None or not admin.is_active:
            return jsonify(error="Unauthorized", message="Administrator account is unavailable"), 401
        if admin.role != "admin":
            return jsonify(error="Forbidden", message="Administrator role is required"), 403
        if admin.must_change_password:
            return jsonify(
                error="Password change required",
                message="Change your password before using the admin workspace.",
            ), 403
        return function(*args, **kwargs)

    return wrapped


@auth_bp.post("/login")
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

    admin = AdminUser.query.filter_by(email=normalized_email).first()
    if (
        admin is None
        or not admin.is_active
        or not admin.check_password(password)
    ):
        _record_failed_login(email_hash, ip_address, now)
        return jsonify(error="Unauthorized", message="Email or password is incorrect"), 401
    if admin.role != "admin":
        _record_failed_login(email_hash, ip_address, now)
        return jsonify(error="Unauthorized", message="Email or password is incorrect"), 401

    LoginAttempt.query.filter(
        LoginAttempt.email_hash == email_hash,
        LoginAttempt.ip_address == ip_address,
    ).delete(synchronize_session=False)
    if admin.password_hash.startswith("scrypt:"):
        admin.set_password(password)
    db.session.commit()
    token = create_access_token(
        identity=str(admin.id),
        additional_claims={"role": admin.role},
    )
    return jsonify(access_token=token, admin=admin.to_dict())


@auth_bp.get("/me")
@jwt_required()
def me():
    admin = _current_admin()
    if admin is None or not admin.is_active or admin.role != "admin":
        return jsonify(error="Unauthorized", message="Administrator account is unavailable"), 401
    return jsonify(admin=admin.to_dict())


@auth_bp.post("/change-password")
@jwt_required()
def change_password():
    admin = _current_admin()
    if admin is None or not admin.is_active or admin.role != "admin":
        return jsonify(error="Unauthorized", message="Administrator account is unavailable"), 401

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="Bad request", message="A JSON object is required"), 400
    current_password = payload.get("current_password")
    new_password = payload.get("new_password")
    confirmation = payload.get("confirm_password")
    if not all(isinstance(value, str) for value in (current_password, new_password, confirmation)):
        return jsonify(error="Bad request", message="All password fields are required"), 400
    if not admin.check_password(current_password):
        return jsonify(error="Unauthorized", message="Current password is incorrect"), 401
    if len(new_password) < 12:
        return jsonify(error="Bad request", message="New password must contain at least 12 characters"), 400
    if new_password != confirmation:
        return jsonify(error="Bad request", message="New password confirmation does not match"), 400
    if hmac.compare_digest(current_password, new_password):
        return jsonify(error="Bad request", message="Choose a password different from the temporary password"), 400

    admin.set_password(new_password)
    admin.must_change_password = False
    db.session.commit()
    return jsonify(message="Password updated", admin=admin.to_dict())


@auth_bp.post("/logout")
@jwt_required()
def logout():
    db.session.add(RevokedToken(jti=get_jwt()["jti"]))
    db.session.commit()
    return jsonify(message="Signed out")
