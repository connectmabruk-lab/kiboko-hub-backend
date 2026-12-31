import logging
import os

from flask import Flask, jsonify
from flask_cors import CORS
from sqlalchemy.exc import SQLAlchemyError

from .config import Config
from .extensions import db, migrate, jwt
from .routes.health import health_bp
from .routes.main import main_bp
from .routes.public import public_bp
from .routes.auth import auth_bp
from .routes.admin import admin_bp
from .routes.users import users_bp
from .models import AdminUser, RevokedToken


def create_app(config_class=Config) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_class)
    app.config["DEBUG"] = app.config.get("DEBUG", False)
    secret_key = str(app.config["SECRET_KEY"])
    jwt_secret_key = str(app.config["JWT_SECRET_KEY"])
    if not app.config["DEBUG"] and (
        len(secret_key) < 32
        or len(jwt_secret_key) < 32
        or secret_key == jwt_secret_key
        or "replace_" in secret_key
        or "replace_" in jwt_secret_key
    ):
        raise RuntimeError(
            "Set distinct, random SECRET_KEY and JWT_SECRET_KEY values of at least 32 characters before production startup."
        )
    os.makedirs(app.instance_path, exist_ok=True)

    if not app.debug:
        logging.basicConfig(
            level=getattr(logging, app.config["LOG_LEVEL"], logging.INFO),
            format="%(asctime)s %(levelname)s %(name)s %(message)s",
        )

    CORS(app, origins=app.config["CORS_ORIGINS"], supports_credentials=True)
    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    app.register_blueprint(main_bp)
    app.register_blueprint(health_bp)
    app.register_blueprint(public_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(users_bp)
    app.register_blueprint(admin_bp)

    @jwt.token_in_blocklist_loader
    def is_token_revoked(_jwt_header, jwt_payload):
        return db.session.get(RevokedToken, jwt_payload["jti"]) is not None

    @jwt.unauthorized_loader
    def missing_token(reason):
        return jsonify(error="Unauthorized", message=reason), 401

    @jwt.invalid_token_loader
    def invalid_token(reason):
        return jsonify(error="Unauthorized", message=reason), 401

    @jwt.expired_token_loader
    def expired_token(_jwt_header, _jwt_payload):
        return jsonify(error="Unauthorized", message="Access token has expired"), 401

    @jwt.revoked_token_loader
    def revoked_token(_jwt_header, _jwt_payload):
        return jsonify(error="Unauthorized", message="Access token has been revoked"), 401

    @app.errorhandler(400)
    def bad_request(error):
        return jsonify(error="Bad request", message=str(error.description)), 400

    @app.errorhandler(401)
    def unauthorized(error):
        return jsonify(error="Unauthorized", message=str(error.description)), 401

    @app.errorhandler(403)
    def forbidden(error):
        return jsonify(error="Forbidden", message=str(error.description)), 403

    @app.errorhandler(404)
    def not_found(error):
        return jsonify(error="Not found", message=str(error.description)), 404

    @app.errorhandler(413)
    def request_too_large(_error):
        return jsonify(error="Bad request", message="The upload request is too large"), 413

    @app.errorhandler(500)
    def internal_error(error):
        app.logger.exception("Unhandled internal server error")
        return jsonify(error="Internal server error"), 500

    @app.errorhandler(SQLAlchemyError)
    def database_error(error):
        db.session.rollback()
        app.logger.exception("Database operation failed: %s", error)
        return jsonify(error="Database error", message="The request could not be saved"), 500

    @app.cli.command("seed")
    def seed_command():
        """Create or safely update the initial public Kiboko Hub content."""
        from .services.seed import seed_public_data

        seed_public_data()
        print("Public Kiboko Hub content is ready.")

    @app.cli.command("create-admin")
    def create_admin_command():
        """Create the first administrator using an interactive password prompt."""
        import getpass

        email = app.config["ADMIN_EMAIL"]
        if AdminUser.query.filter_by(email=email).first():
            raise SystemExit(f"An administrator already exists for {email}.")
        password = getpass.getpass("New administrator password (12+ characters): ")
        confirmation = getpass.getpass("Confirm administrator password: ")
        if len(password) < 12:
            raise SystemExit("Password must contain at least 12 characters.")
        if password != confirmation:
            raise SystemExit("Passwords did not match.")
        admin = AdminUser(
            email=email,
            role="admin",
            is_active=True,
            must_change_password=True,
        )
        admin.set_password(password)
        db.session.add(admin)
        db.session.commit()
        print(f"Administrator {email} created.")

    return app


# WSGI servers such as Gunicorn can load this module with "app:app".
app = create_app()
