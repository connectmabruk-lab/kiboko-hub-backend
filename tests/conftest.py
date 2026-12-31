import pytest

from app import create_app
from app.extensions import db
from app.models import AdminUser
from app.services.seed import seed_public_data


class TestConfig:
    TESTING = True
    DEBUG = False
    SECRET_KEY = "test-secret-key-with-at-least-thirty-two-bytes"
    JWT_SECRET_KEY = "test-jwt-secret-key-with-at-least-thirty-two-bytes"
    JWT_ACCESS_TOKEN_EXPIRES = 3600
    JWT_TOKEN_LOCATION = ["headers"]
    JWT_BLOCKLIST_ENABLED = True
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    CORS_ORIGINS = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
    ]
    LOG_LEVEL = "INFO"
    ADMIN_EMAIL = "admin@example.com"
    UPLOAD_FOLDER = "/tmp/kiboko-hub-test-uploads"
    MAX_IMAGE_UPLOAD_BYTES = 5 * 1024 * 1024
    HERO_IMAGE_PATH = "/assets/forest-hero.jpg"


@pytest.fixture
def app():
    application = create_app(TestConfig)
    with application.app_context():
        db.create_all()
        seed_public_data()
        admin = AdminUser(email="admin@example.com")
        admin.set_password("a-secure-test-password")
        db.session.add(admin)
        db.session.commit()
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def admin_headers(client):
    response = client.post(
        "/api/auth/login",
        json={"email": "admin@example.com", "password": "a-secure-test-password"},
    )
    token = response.get_json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
