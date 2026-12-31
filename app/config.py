import os
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _cors_origins(value: str) -> list[str]:
    return [origin.strip() for origin in value.split(",") if origin.strip()]


def _database_url() -> str:
    value = os.getenv(
        "DATABASE_URL", f"sqlite:///{BASE_DIR / 'instance' / 'verdant_studio.db'}"
    )
    if value.startswith("postgres://"):
        return value.replace("postgres://", "postgresql+psycopg://", 1)
    if value.startswith("postgresql://"):
        return value.replace("postgresql://", "postgresql+psycopg://", 1)
    return value


class Config:
    DEBUG = os.getenv("FLASK_DEBUG", "false").strip().lower() in ("1", "true", "yes")
    SECRET_KEY = os.getenv("SECRET_KEY", "development-only-secret-change-me")
    JWT_SECRET_KEY = os.getenv(
        "JWT_SECRET_KEY", "development-only-jwt-secret-change-me"
    )
    SQLALCHEMY_DATABASE_URI = _database_url()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    CORS_ORIGINS = _cors_origins(
        os.getenv(
            "FRONTEND_ORIGIN",
            "http://localhost:5173,http://127.0.0.1:5173,"
            "http://localhost:5174,http://127.0.0.1:5174",
        )
    )
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
    ADMIN_EMAIL = os.getenv(
        "ADMIN_EMAIL", "kibokohubadmin@gmail.com"
    ).strip().lower()
    CONTACT_EMAIL = os.getenv("CONTACT_EMAIL", "").strip()
    INSTAGRAM_URL = os.getenv("INSTAGRAM_URL", "").strip()
    LINKEDIN_URL = os.getenv("LINKEDIN_URL", "").strip()
    JWT_ACCESS_TOKEN_EXPIRES = 60 * 60
    JWT_TOKEN_LOCATION = ["headers"]
    JWT_BLOCKLIST_ENABLED = True
    UPLOAD_FOLDER = os.getenv("UPLOAD_FOLDER", str(BASE_DIR / "instance" / "uploads"))
    MAX_CONTENT_LENGTH = 25 * 1024 * 1024
    MAX_IMAGE_UPLOAD_BYTES = 5 * 1024 * 1024
    HERO_IMAGE_PATH = "/assets/forest-hero.jpg"
