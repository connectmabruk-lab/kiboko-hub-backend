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


class CustomerUser(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(254), unique=True, nullable=False, index=True)
    full_name = db.Column(db.String(120), nullable=False)
    phone_number = db.Column(db.String(50), nullable=True)
    password_hash = db.Column(db.String(255), nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    last_login_at = db.Column(db.DateTime(timezone=True), nullable=True)

    def set_password(self, password: str) -> None:
        self.password_hash = password_hasher.hash(password)

    def check_password(self, password: str) -> bool:
        if not self.password_hash.startswith("$argon2"):
            return False
        try:
            return password_hasher.verify(self.password_hash, password)
        except (InvalidHashError, VerificationError):
            return False

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "email": self.email,
            "full_name": self.full_name,
            "phone_number": self.phone_number,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat(),
            "last_login_at": (
                self.last_login_at.isoformat() if self.last_login_at else None
            ),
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
    location = db.Column(db.String(180), nullable=True)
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
            "location": self.location or "",
            "sort_order": self.sort_order,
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
    image = db.Column(db.String(1000), nullable=True)
    price_label = db.Column(db.String(160), nullable=True)
    active = db.Column(db.Boolean, nullable=False, default=True)
    featured = db.Column(db.Boolean, nullable=False, default=False)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "category": self.category,
            "description": self.description,
            "features": self.features or [],
            "icon": self.icon,
            "image": self.image or "",
            "price_label": self.price_label or "",
            "active": self.active,
            "featured": self.featured,
            "sort_order": self.sort_order,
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
    internal_notes = db.Column(db.Text, nullable=False, default="")
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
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
            "internal_notes": self.internal_notes or "",
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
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


class Rate(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False, unique=True)
    tier = db.Column(db.String(120), nullable=False, default="")
    category = db.Column(db.String(80), nullable=False, default="Web development")
    pricing_type = db.Column(db.String(20), nullable=False, default="fixed")
    price_label = db.Column(db.String(160), nullable=False)
    positioning = db.Column(db.Text, nullable=False, default="")
    description = db.Column(db.Text, nullable=False, default="")
    benefits = db.Column(db.JSON, nullable=False, default=list)
    conditions = db.Column(db.Text, nullable=False, default="")
    action_label = db.Column(db.String(80), nullable=False, default="Get started")
    active = db.Column(db.Boolean, nullable=False, default=True)
    featured = db.Column(db.Boolean, nullable=False, default=False)
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "tier": self.tier,
            "category": self.category,
            "pricing_type": self.pricing_type,
            "price_label": self.price_label,
            "positioning": self.positioning,
            "description": self.description,
            "benefits": self.benefits or [],
            "conditions": self.conditions or "",
            "action_label": self.action_label,
            "active": self.active,
            "featured": self.featured,
            "sort_order": self.sort_order,
        }


class SiteSettings(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    contact_email = db.Column(db.String(254), nullable=False, default="")
    phone_number = db.Column(db.String(50), nullable=False, default="")
    location = db.Column(db.String(240), nullable=False, default="")
    instagram_url = db.Column(db.String(1000), nullable=False, default="")
    linkedin_url = db.Column(db.String(1000), nullable=False, default="")
    footer_tagline = db.Column(db.String(500), nullable=False, default="")
    logo_image = db.Column(db.String(1000), nullable=False, default="")
    seo_title = db.Column(db.String(240), nullable=False, default="")
    seo_description = db.Column(db.String(500), nullable=False, default="")
    announcement = db.Column(db.String(500), nullable=False, default="")
    faqs = db.Column(db.JSON, nullable=False, default=list)
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    def to_dict(self) -> dict:
        return {
            "contact_email": self.contact_email,
            "phone_number": self.phone_number,
            "location": self.location,
            "social_links": {
                "instagram": self.instagram_url,
                "linkedin": self.linkedin_url,
            },
            "footer_tagline": self.footer_tagline,
            "logo_image": self.logo_image,
            "seo_title": self.seo_title,
            "seo_description": self.seo_description,
            "announcement": self.announcement,
            "faqs": self.faqs or [],
        }


class MediaAsset(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(255), nullable=False, unique=True)
    public_url = db.Column(db.String(1000), nullable=False, unique=True)
    category = db.Column(db.String(80), nullable=False, default="general")
    content_type = db.Column(db.String(80), nullable=False)
    byte_size = db.Column(db.Integer, nullable=False)
    alt_text = db.Column(db.String(240), nullable=False, default="")
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "filename": self.filename,
            "url": self.public_url,
            "category": self.category,
            "content_type": self.content_type,
            "byte_size": self.byte_size,
            "alt_text": self.alt_text,
            "created_at": self.created_at.isoformat(),
        }


class Notification(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    kind = db.Column(db.String(40), nullable=False)
    title = db.Column(db.String(180), nullable=False)
    message = db.Column(db.String(500), nullable=False)
    enquiry_id = db.Column(
        db.Integer, db.ForeignKey("enquiry.id", ondelete="SET NULL"), nullable=True
    )
    read_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "kind": self.kind,
            "title": self.title,
            "message": self.message,
            "enquiry_id": self.enquiry_id,
            "read_at": self.read_at.isoformat() if self.read_at else None,
            "created_at": self.created_at.isoformat(),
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
