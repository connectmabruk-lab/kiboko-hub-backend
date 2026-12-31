from datetime import datetime, timezone

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from werkzeug.security import check_password_hash

from ..extensions import db

password_hasher = PasswordHasher()


class AdminUser(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(254), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(32), nullable=False, default="admin")
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    must_change_password = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    def set_password(self, password: str) -> None:
        self.password_hash = password_hasher.hash(password)

    def check_password(self, password: str) -> bool:
        if self.password_hash.startswith("$argon2"):
            try:
                return password_hasher.verify(self.password_hash, password)
            except (InvalidHashError, VerificationError):
                return False
        return check_password_hash(self.password_hash, password)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "email": self.email,
            "role": self.role,
            "must_change_password": self.must_change_password,
        }


class Project(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(120), nullable=False)
    category = db.Column(db.String(80), nullable=False)
    description = db.Column(db.Text, nullable=False)
    image = db.Column(db.String(1000), nullable=False)
    tags = db.Column(db.JSON, nullable=False, default=list)
    live_url = db.Column(db.String(1000), nullable=True)
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    overview = db.Column(db.Text, nullable=True)
    problem = db.Column(db.Text, nullable=True)
    solution = db.Column(db.Text, nullable=True)
    objectives = db.Column(db.Text, nullable=True)
    features = db.Column(db.JSON, nullable=False, default=list)
    frontend_technologies = db.Column(db.JSON, nullable=False, default=list)
    backend_technologies = db.Column(db.JSON, nullable=False, default=list)
    database_technologies = db.Column(db.JSON, nullable=False, default=list)
    images = db.Column(db.JSON, nullable=False, default=list)
    completed_on = db.Column(db.Date, nullable=True)
    featured = db.Column(db.Boolean, nullable=False, default=False)
    published = db.Column(db.Boolean, nullable=False, default=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "category": self.category,
            "description": self.description,
            "image": self.image,
            "tags": self.tags or [],
            "live_url": self.live_url,
            "overview": self.overview or "",
            "problem": self.problem or "",
            "solution": self.solution or "",
            "objectives": self.objectives or "",
            "features": self.features or [],
            "frontend_technologies": self.frontend_technologies or [],
            "backend_technologies": self.backend_technologies or [],
            "database_technologies": self.database_technologies or [],
            "images": self.images or [],
            "completed_on": self.completed_on.isoformat() if self.completed_on else None,
            "featured": self.featured,
            "published": self.published,
        }


class Service(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(120), nullable=False)
    category = db.Column(db.String(80), nullable=False)
    description = db.Column(db.Text, nullable=False)
    features = db.Column(db.JSON, nullable=False, default=list)
    icon = db.Column(db.String(40), nullable=False, default="globe")
    sort_order = db.Column(db.Integer, nullable=False, default=0)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "category": self.category,
            "description": self.description,
            "features": self.features or [],
            "icon": self.icon,
        }


class Enquiry(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(254), nullable=False)
    subject = db.Column(db.String(160), nullable=False)
    message = db.Column(db.Text, nullable=False)
    phone_number = db.Column(db.String(50), nullable=True)
    company = db.Column(db.String(180), nullable=True)
    service_required = db.Column(db.String(120), nullable=True)
    budget_range = db.Column(db.String(80), nullable=True)
    status = db.Column(db.String(20), nullable=False, default="New")
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "email": self.email,
            "subject": self.subject,
            "message": self.message,
            "phone_number": self.phone_number,
            "company": self.company,
            "service_required": self.service_required,
            "budget_range": self.budget_range,
            "status": self.status,
            "created_at": self.created_at.isoformat(),
        }


class HomepageContent(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    hero_eyebrow = db.Column(db.String(180), nullable=False)
    hero_headline = db.Column(db.String(240), nullable=False)
    hero_description = db.Column(db.Text, nullable=False)
    hero_image = db.Column(db.String(1000), nullable=False)
    profile_headline = db.Column(db.String(240), nullable=False)
    profile_description = db.Column(db.Text, nullable=False)
    mission_statement = db.Column(db.Text, nullable=False)
    vision_statement = db.Column(db.Text, nullable=False, default="")
    company_values = db.Column(db.JSON, nullable=False, default=list)

    def to_dict(self) -> dict:
        return {
            "hero_eyebrow": self.hero_eyebrow,
            "hero_headline": self.hero_headline,
            "hero_description": self.hero_description,
            "hero_image": self.hero_image,
            "profile_headline": self.profile_headline,
            "profile_description": self.profile_description,
            "mission_statement": self.mission_statement,
            "vision_statement": self.vision_statement or "",
            "company_values": self.company_values or [],
        }


class RevokedToken(db.Model):
    jti = db.Column(db.String(36), primary_key=True)
    revoked_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )


class LoginAttempt(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email_hash = db.Column(db.String(64), nullable=False, index=True)
    ip_address = db.Column(db.String(45), nullable=False, index=True)
    attempted_at = db.Column(
        db.DateTime(timezone=False),
        nullable=False,
        default=lambda: datetime.now(timezone.utc).replace(tzinfo=None),
        index=True,
    )
