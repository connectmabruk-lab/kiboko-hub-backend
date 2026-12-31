from datetime import datetime, timezone
from pathlib import Path

from alembic import command
from alembic.config import Config
from flask import Flask
from sqlalchemy import text

from app import create_app


def test_registration_admin_migration_preserves_existing_records(tmp_path):
    database_path = tmp_path / "migration-test.sqlite"

    class MigrationTestConfig:
        TESTING = True
        DEBUG = True
        SECRET_KEY = "migration-test-secret-key"
        JWT_SECRET_KEY = "migration-test-jwt-secret-key"
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{database_path}"
        SQLALCHEMY_TRACK_MODIFICATIONS = False
        CORS_ORIGINS = ["http://localhost:5173"]
        LOG_LEVEL = "INFO"
        ADMIN_EMAIL = "admin@example.com"
        UPLOAD_FOLDER = str(tmp_path / "uploads")
        MAX_IMAGE_UPLOAD_BYTES = 5 * 1024 * 1024
        HERO_IMAGE_PATH = "/assets/forest-hero.jpg"

    app: Flask = create_app(MigrationTestConfig)
    backend_dir = Path(__file__).resolve().parents[1]
    migration_config = Config(str(backend_dir / "migrations" / "alembic.ini"))
    migration_config.set_main_option(
        "script_location", str(backend_dir / "migrations")
    )

    with app.app_context():
        command.upgrade(migration_config, "1f4a8d7c2b90")
        timestamp = datetime.now(timezone.utc).replace(tzinfo=None).isoformat()
        with app.extensions["sqlalchemy"].engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO admin_user "
                    "(email, password_hash, created_at, role, is_active, must_change_password) "
                    "VALUES (:email, :password_hash, :created_at, 'admin', 1, 0)"
                ),
                {
                    "email": "preserved@example.com",
                    "password_hash": "existing-password-hash",
                    "created_at": timestamp,
                },
            )
            connection.execute(
                text(
                    "INSERT INTO project "
                    "(title, category, description, image, tags, live_url, sort_order, "
                    "features, frontend_technologies, backend_technologies, "
                    "database_technologies, images, featured, published) "
                    "VALUES ('Existing project', 'Web', 'Existing description', "
                    "'/existing.jpg', '[]', NULL, 0, '[]', '[]', '[]', '[]', '[]', 0, 1)"
                )
            )
            connection.execute(
                text(
                    "INSERT INTO service "
                    "(title, category, description, features, sort_order, icon) "
                    "VALUES ('Existing service', 'Web', 'Existing service description', '[]', 0, 'globe')"
                )
            )
            connection.execute(
                text(
                    "INSERT INTO enquiry "
                    "(name, email, subject, message, status, created_at, phone_number, "
                    "company, service_required, budget_range) "
                    "VALUES ('Existing customer', 'customer@example.com', 'Existing inquiry', "
                    "'Please call me', 'In progress', :created_at, NULL, NULL, NULL, NULL)"
                ),
                {"created_at": timestamp},
            )
            connection.execute(
                text(
                    "INSERT INTO enquiry "
                    "(name, email, subject, message, status, created_at, phone_number, "
                    "company, service_required, budget_range) "
                    "VALUES ('Another customer', 'another@example.com', 'Resolved inquiry', "
                    "'Resolved before migration', 'Resolved', :created_at, NULL, NULL, NULL, NULL)"
                ),
                {"created_at": timestamp},
            )

        command.upgrade(migration_config, "head")

        with app.extensions["sqlalchemy"].engine.connect() as connection:
            assert connection.execute(
                text("SELECT email FROM admin_user WHERE email = 'preserved@example.com'")
            ).scalar_one() == "preserved@example.com"
            assert connection.execute(
                text("SELECT title FROM project WHERE title = 'Existing project'")
            ).scalar_one() == "Existing project"
            assert connection.execute(
                text("SELECT active FROM service WHERE title = 'Existing service'")
            ).scalar_one() == 1
            assert connection.execute(
                text("SELECT status FROM enquiry WHERE email = 'customer@example.com'")
            ).scalar_one() == "In Progress"
            assert connection.execute(
                text("SELECT status FROM enquiry WHERE email = 'another@example.com'")
            ).scalar_one() == "Completed"
            assert connection.execute(
                text("SELECT internal_notes FROM enquiry WHERE email = 'customer@example.com'")
            ).scalar_one() == ""
            assert connection.execute(
                text("SELECT COUNT(*) FROM customer_user")
            ).scalar_one() == 0
