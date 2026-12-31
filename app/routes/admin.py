from datetime import date, datetime, time, timezone
import re
from urllib.parse import urlparse
from io import BytesIO
from pathlib import Path
from uuid import uuid4

from flask import Blueprint, current_app, jsonify, request
from PIL import Image, UnidentifiedImageError
from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from werkzeug.utils import secure_filename

from ..extensions import db
from ..models import (
    AdminUser,
    CustomerUser,
    Enquiry,
    HomepageContent,
    MediaAsset,
    Notification,
    Project,
    Rate,
    Service,
    SiteSettings,
)
from .auth import admin_required


admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")
PROJECT_TEXT_FIELDS = (
    "title",
    "category",
    "description",
    "image",
    "live_url",
    "overview",
    "problem",
    "solution",
    "objectives",
    "location",
)
PROJECT_LIST_FIELDS = (
    "tags",
    "features",
    "frontend_technologies",
    "backend_technologies",
    "database_technologies",
    "images",
)
PROJECT_BOOLEAN_FIELDS = ("featured", "published")
SERVICE_FIELDS = (
    "title",
    "category",
    "description",
    "features",
    "icon",
    "image",
    "price_label",
    "active",
    "featured",
    "sort_order",
)
SERVICE_ICONS = {
    "globe",
    "mobile",
    "shield",
    "megaphone",
    "palette",
    "compass",
    "code",
}
IMAGE_FORMATS = {
    ".jpg": "JPEG",
    ".jpeg": "JPEG",
    ".png": "PNG",
    ".gif": "GIF",
    ".webp": "WEBP",
}
IMAGE_MIME_TYPES = {
    "JPEG": "image/jpeg",
    "PNG": "image/png",
    "GIF": "image/gif",
    "WEBP": "image/webp",
}
CONTENT_FIELDS = (
    "hero_eyebrow",
    "hero_headline",
    "hero_description",
    "hero_image",
    "profile_headline",
    "profile_description",
    "mission_statement",
    "vision_statement",
)
ENQUIRY_STATUSES = {"New", "Pending", "In Progress", "Responded", "Completed", "Archived"}
RATE_PRICING_TYPES = {"fixed", "hourly", "range", "custom"}
RATE_TEXT_FIELDS = (
    "name",
    "tier",
    "category",
    "pricing_type",
    "price_label",
    "positioning",
    "description",
    "conditions",
    "action_label",
)
SITE_SETTINGS_TEXT_FIELDS = (
    "contact_email",
    "phone_number",
    "location",
    "footer_tagline",
    "logo_image",
    "seo_title",
    "seo_description",
    "announcement",
)
VALUE_OPTIONS = {
    "Website Development",
    "Mobile App Development",
    "Cybersecurity",
    "Digital Marketing",
    "Branding and Creativity",
    "Technology and Strategy",
    "Software and Digital Solutions",
}
BUDGET_OPTIONS = {
    "Bronze: KSh 16,000–30,000",
    "Silver: KSh 30,000–50,000",
    "Gold: KSh 100,000+",
    "Custom quotation",
}


def _payload():
    payload = request.get_json(silent=True)
    return payload if isinstance(payload, dict) else None


def _valid_asset_reference(value: str) -> bool:
    if value.startswith(("/assets/", "/api/uploads/")):
        return True
    parsed = urlparse(value)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def _validate_project(payload, current=None):
    values = {}
    defaults = {
        "tags": [],
        "features": [],
        "frontend_technologies": [],
        "backend_technologies": [],
        "database_technologies": [],
        "images": [],
        "featured": False,
        "published": False,
        "completed_on": None,
    }

    for field in PROJECT_TEXT_FIELDS:
        value = payload.get(field, getattr(current, field, None) if current else "")
        if field == "live_url" and value in ("", None):
            values[field] = None
            continue
        if field == "live_url":
            parsed = urlparse(value) if isinstance(value, str) else None
            if not parsed or parsed.scheme not in {"http", "https"} or not parsed.netloc:
                return None, "Live project URL must be a valid HTTP or HTTPS URL"
        elif field == "image" and isinstance(value, str) and not _valid_asset_reference(value):
            return None, "Project image must be an uploaded image, local asset, or HTTP(S) URL"

        if field in {"overview", "problem", "solution", "objectives", "location"} and value in ("", None):
            values[field] = ""
            continue
        if not isinstance(value, str) or not value.strip():
            return None, f"{field.replace('_', ' ').capitalize()} is required"
        max_length = {
            "title": 120,
            "category": 80,
            "image": 1000,
            "live_url": 1000,
            "description": 5000,
            "overview": 10000,
            "problem": 5000,
            "solution": 5000,
            "objectives": 5000,
            "location": 180,
        }[field]
        if len(value.strip()) > max_length:
            return None, f"{field.replace('_', ' ').capitalize()} is too long"
        values[field] = value.strip()

    for field in PROJECT_LIST_FIELDS:
        value = payload.get(field, getattr(current, field, defaults[field]) if current else defaults[field])
        maximum = 8 if field == "images" else 30
        maximum_length = 1000 if field == "images" else 120
        if not isinstance(value, list) or len(value) > maximum or any(
            not isinstance(item, str) or len(item) > maximum_length
            for item in value
        ):
            return None, f"{field.replace('_', ' ').capitalize()} must be a list of up to {maximum} valid values"
        normalized = [item.strip() for item in value if item.strip()]
        if field == "images" and any(not _valid_asset_reference(item) for item in normalized):
            return None, "Project images must be uploaded images, local assets, or HTTP(S) URLs"
        values[field] = normalized

    for field in PROJECT_BOOLEAN_FIELDS:
        value = payload.get(field, getattr(current, field, defaults[field]) if current else defaults[field])
        if not isinstance(value, bool):
            return None, f"{field.capitalize()} must be true or false"
        values[field] = value

    sort_order = payload.get(
        "sort_order",
        getattr(current, "sort_order", 0) if current else 0,
    )
    if isinstance(sort_order, bool) or not isinstance(sort_order, int) or sort_order < 0:
        return None, "Display order must be a non-negative integer"
    values["sort_order"] = sort_order

    completed_on = payload.get(
        "completed_on",
        getattr(current, "completed_on", None) if current else None,
    )
    if completed_on in ("", None):
        values["completed_on"] = None
    else:
        if not isinstance(completed_on, str):
            return None, "Completion date must use YYYY-MM-DD"
        try:
            values["completed_on"] = date.fromisoformat(completed_on)
        except ValueError:
            return None, "Completion date must use YYYY-MM-DD"

    if values["published"] and not all(
        values.get(field) for field in ("title", "category", "description", "image")
    ):
        return None, "A project needs a title, category, description, and image before publishing"
    return values, None


def _validate_record(payload, fields, list_field, current=None):
    values = {}
    defaults = {
        "icon": "globe",
        "image": "",
        "price_label": "",
        "active": True,
        "featured": False,
        "sort_order": 0,
    }
    for field in fields:
        value = payload.get(
            field,
            getattr(current, field, defaults.get(field)) if current else defaults.get(field),
        )
        if field == "icon":
            if value not in SERVICE_ICONS:
                return None, "Choose a valid service icon"
            values[field] = value
            continue
        if field == list_field:
            if not isinstance(value, list) or len(value) > 20 or any(
                not isinstance(item, str) or len(item) > 120 for item in value
            ):
                return None, f"{field.capitalize()} must be a list of short text values"
            values[field] = [item.strip() for item in value if item.strip()]
            continue
        if field in {"active", "featured"}:
            if not isinstance(value, bool):
                return None, f"{field.capitalize()} must be true or false"
            values[field] = value
            continue
        if field == "sort_order":
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                return None, "Display order must be a non-negative integer"
            values[field] = value
            continue
        if field in {"image", "price_label"} and value in ("", None):
            values[field] = ""
            continue
        if field == "image" and isinstance(value, str) and not _valid_asset_reference(value):
            return None, "Service image must be an uploaded image, local asset, or HTTP(S) URL"
        if not isinstance(value, str) or not value.strip():
            return None, f"{field.replace('_', ' ').capitalize()} is required"
        max_length = (
            5000 if field == "description"
            else 160 if field == "price_label"
            else 1000 if field == "image"
            else 120 if field == "title"
            else 80
        )
        if len(value.strip()) > max_length:
            return None, f"{field.replace('_', ' ').capitalize()} is too long"
        values[field] = value.strip()
    return values, None


def _get_or_404(model, record_id):
    item = db.session.get(model, record_id)
    if item is None:
        return None, (jsonify(error="Not found", message="Record was not found"), 404)
    return item, None


def _validate_rate(payload, current=None):
    defaults = {
        "tier": "",
        "category": "Web development",
        "pricing_type": "fixed",
        "positioning": "",
        "description": "",
        "benefits": [],
        "conditions": "",
        "action_label": "Get started",
        "active": True,
        "featured": False,
        "sort_order": 0,
    }
    values = {}
    for field in RATE_TEXT_FIELDS:
        value = payload.get(
            field,
            getattr(current, field, defaults.get(field)) if current else defaults.get(field),
        )
        if field in {"tier", "positioning", "description", "conditions"} and value in ("", None):
            values[field] = ""
            continue
        if not isinstance(value, str) or not value.strip():
            return None, f"{field.replace('_', ' ').capitalize()} is required"
        max_length = {
            "name": 120,
            "tier": 120,
            "category": 80,
            "pricing_type": 20,
            "price_label": 160,
            "positioning": 2000,
            "description": 5000,
            "conditions": 2000,
            "action_label": 80,
        }[field]
        if len(value.strip()) > max_length:
            return None, f"{field.replace('_', ' ').capitalize()} is too long"
        value = value.strip()
        if field == "pricing_type" and value not in RATE_PRICING_TYPES:
            return None, "Choose fixed, hourly, range, or custom pricing"
        values[field] = value

    benefits = payload.get(
        "benefits",
        getattr(current, "benefits", []) if current else [],
    )
    if not isinstance(benefits, list) or len(benefits) > 30 or any(
        not isinstance(item, str) or not item.strip() or len(item.strip()) > 180
        for item in benefits
    ):
        return None, "Benefits must be a list of up to 30 short text values"
    values["benefits"] = [item.strip() for item in benefits]

    for field in ("active", "featured"):
        value = payload.get(
            field,
            getattr(current, field, defaults[field]) if current else defaults[field],
        )
        if not isinstance(value, bool):
            return None, f"{field.capitalize()} must be true or false"
        values[field] = value

    sort_order = payload.get(
        "sort_order",
        getattr(current, "sort_order", 0) if current else 0,
    )
    if isinstance(sort_order, bool) or not isinstance(sort_order, int) or sort_order < 0:
        return None, "Display order must be a non-negative integer"
    values["sort_order"] = sort_order
    return values, None


def _validate_site_settings(payload, current=None):
    values = {}
    for field in SITE_SETTINGS_TEXT_FIELDS:
        current_value = getattr(current, field, "") if current else ""
        value = payload.get(field, current_value)
        max_length = {
            "contact_email": 254,
            "phone_number": 50,
            "location": 240,
            "footer_tagline": 500,
            "logo_image": 1000,
            "seo_title": 240,
            "seo_description": 500,
            "announcement": 500,
        }[field]
        if not isinstance(value, str) or len(value.strip()) > max_length:
            return None, f"{field.replace('_', ' ').capitalize()} is invalid"
        value = value.strip()
        if field == "contact_email" and value and not re.fullmatch(
            r"[^@\s]+@[^@\s]+\.[^@\s]+", value
        ):
            return None, "Enter a valid contact email address"
        if field in {"logo_image"} and value and not _valid_asset_reference(value):
            return None, "Logo must be a local asset, uploaded image, or HTTP(S) URL"
        values[field] = value

    social = payload.get("social_links", {})
    if not isinstance(social, dict):
        return None, "Social links must be an object"
    for field in ("instagram_url", "linkedin_url"):
        key = field.removesuffix("_url")
        value = social.get(key, getattr(current, field, "") if current else "")
        if not isinstance(value, str) or len(value.strip()) > 1000:
            return None, f"{key.capitalize()} URL is invalid"
        value = value.strip()
        if value:
            parsed = urlparse(value)
            if parsed.scheme not in {"https", "http"} or not parsed.netloc:
                return None, f"{key.capitalize()} URL must be HTTP or HTTPS"
        values[field] = value

    faqs = payload.get("faqs", current.faqs if current else [])
    if not isinstance(faqs, list) or len(faqs) > 50:
        return None, "FAQs must be a list of up to 50 items"
    normalized_faqs = []
    for faq in faqs:
        if (
            not isinstance(faq, dict)
            or not isinstance(faq.get("question"), str)
            or not faq["question"].strip()
            or len(faq["question"].strip()) > 240
            or not isinstance(faq.get("answer"), str)
            or not faq["answer"].strip()
            or len(faq["answer"].strip()) > 5000
        ):
            return None, "Each FAQ needs a question and answer within the allowed lengths"
        normalized_faqs.append(
            {"question": faq["question"].strip(), "answer": faq["answer"].strip()}
        )
    values["faqs"] = normalized_faqs
    return values, None


def _media_is_referenced(asset: MediaAsset) -> bool:
    project_references = db.session.execute(
        select(Project.image, Project.images)
    ).all()
    if any(
        image == asset.public_url or asset.public_url in (images or [])
        for image, images in project_references
    ):
        return True
    return any(
        (
            db.session.execute(
                select(Service.id).where(Service.image == asset.public_url).limit(1)
            ).scalar_one_or_none(),
            db.session.execute(
                select(HomepageContent.id)
                .where(HomepageContent.hero_image == asset.public_url)
                .limit(1)
            ).scalar_one_or_none(),
            db.session.execute(
                select(SiteSettings.id)
                .where(SiteSettings.logo_image == asset.public_url)
                .limit(1)
            ).scalar_one_or_none(),
        )
    )


@admin_bp.get("/overview")
@admin_required
def dashboard_overview():
    counts = {
        "projects": db.session.scalar(select(func.count()).select_from(Project)) or 0,
        "published_projects": db.session.scalar(
            select(func.count()).select_from(Project).where(Project.published.is_(True))
        ) or 0,
        "services": db.session.scalar(
            select(func.count()).select_from(Service).where(Service.active.is_(True))
        ) or 0,
        "enquiries": db.session.scalar(select(func.count()).select_from(Enquiry)) or 0,
        "customers": db.session.scalar(select(func.count()).select_from(CustomerUser)) or 0,
        "unread_notifications": db.session.scalar(
            select(func.count()).select_from(Notification).where(Notification.read_at.is_(None))
        ) or 0,
    }
    recent = db.session.execute(
        select(Enquiry).order_by(Enquiry.created_at.desc(), Enquiry.id.desc()).limit(5)
    ).scalars()
    return jsonify(counts=counts, recent_enquiries=[item.to_dict() for item in recent])


@admin_bp.get("/enquiries")
@admin_required
def list_enquiries():
    try:
        page = int(request.args.get("page", "1"))
        per_page = int(request.args.get("per_page", "25"))
    except ValueError:
        return jsonify(error="Bad request", message="Page values must be integers"), 400
    if page < 1 or not 1 <= per_page <= 100:
        return jsonify(error="Bad request", message="Page must be positive and per_page must be 1–100"), 400

    query = select(Enquiry)
    status = request.args.get("status", "").strip()
    if status:
        if status not in ENQUIRY_STATUSES:
            return jsonify(error="Bad request", message="Choose a valid enquiry status"), 400
        query = query.where(Enquiry.status == status)
    search = request.args.get("q", "").strip()
    if len(search) > 200:
        return jsonify(error="Bad request", message="Search text is too long"), 400
    if search:
        pattern = f"%{search}%"
        query = query.where(
            or_(
                Enquiry.name.ilike(pattern),
                Enquiry.email.ilike(pattern),
                Enquiry.subject.ilike(pattern),
                Enquiry.message.ilike(pattern),
                Enquiry.company.ilike(pattern),
            )
        )

    try:
        start = request.args.get("date_from")
        end = request.args.get("date_to")
        if start:
            start_date = date.fromisoformat(start)
            query = query.where(
                Enquiry.created_at >= datetime.combine(
                    start_date, time.min, tzinfo=timezone.utc
                )
            )
        if end:
            end_date = date.fromisoformat(end)
            query = query.where(
                Enquiry.created_at < datetime.combine(
                    date.fromordinal(end_date.toordinal() + 1),
                    time.min,
                    tzinfo=timezone.utc,
                )
            )
    except ValueError:
        return jsonify(error="Bad request", message="Dates must use YYYY-MM-DD"), 400

    total = db.session.scalar(select(func.count()).select_from(query.subquery())) or 0
    items = db.session.execute(
        query.order_by(Enquiry.created_at.desc(), Enquiry.id.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
    ).scalars()
    return jsonify(
        items=[item.to_dict() for item in items],
        page=page,
        per_page=per_page,
        total=total,
        pages=(total + per_page - 1) // per_page,
    )


@admin_bp.get("/enquiries/<int:enquiry_id>")
@admin_required
def get_enquiry(enquiry_id):
    item, error = _get_or_404(Enquiry, enquiry_id)
    if error:
        return error
    return jsonify(item=item.to_dict())


@admin_bp.put("/enquiries/<int:enquiry_id>")
@admin_required
def update_enquiry(enquiry_id):
    item, error = _get_or_404(Enquiry, enquiry_id)
    if error:
        return error
    payload = _payload()
    status = payload.get("status") if payload else None
    internal_notes = payload.get("internal_notes") if payload else None
    if not payload or not any(field in payload for field in ("status", "internal_notes")):
        return jsonify(error="Bad request", message="Provide a status or internal notes"), 400
    if status is not None and status not in ENQUIRY_STATUSES:
        return jsonify(error="Bad request", message="Choose a valid enquiry status"), 400
    if status is not None:
        item.status = status
    if "internal_notes" in payload:
        if not isinstance(internal_notes, str) or len(internal_notes) > 10000:
            return jsonify(error="Bad request", message="Internal notes are invalid"), 400
        item.internal_notes = internal_notes.strip()
    db.session.commit()
    return jsonify(item=item.to_dict())


@admin_bp.delete("/enquiries/<int:enquiry_id>")
@admin_required
def delete_enquiry(enquiry_id):
    item, error = _get_or_404(Enquiry, enquiry_id)
    if error:
        return error
    db.session.delete(item)
    db.session.commit()
    return "", 204


@admin_bp.get("/notifications")
@admin_required
def list_notifications():
    items = db.session.execute(
        select(Notification)
        .order_by(Notification.created_at.desc(), Notification.id.desc())
        .limit(100)
    ).scalars()
    unread = db.session.scalar(
        select(func.count()).select_from(Notification).where(Notification.read_at.is_(None))
    ) or 0
    return jsonify(items=[item.to_dict() for item in items], unread_count=unread)


@admin_bp.put("/notifications/<int:notification_id>")
@admin_required
def update_notification(notification_id):
    item, error = _get_or_404(Notification, notification_id)
    if error:
        return error
    payload = _payload()
    read = payload.get("read") if payload else None
    if not isinstance(read, bool):
        return jsonify(error="Bad request", message="Read must be true or false"), 400
    item.read_at = datetime.now(timezone.utc) if read else None
    db.session.commit()
    return jsonify(item=item.to_dict())


@admin_bp.post("/notifications/read-all")
@admin_required
def read_all_notifications():
    db.session.execute(
        update(Notification)
        .where(Notification.read_at.is_(None))
        .values(read_at=datetime.now(timezone.utc))
    )
    db.session.commit()
    return jsonify(message="Notifications marked as read")


@admin_bp.get("/rates")
@admin_required
def list_rates():
    items = db.session.execute(
        select(Rate).order_by(Rate.sort_order, Rate.id)
    ).scalars()
    return jsonify(items=[item.to_dict() for item in items])


@admin_bp.post("/rates")
@admin_required
def create_rate():
    payload = _payload()
    if payload is None:
        return jsonify(error="Bad request", message="A JSON object is required"), 400
    values, error = _validate_rate(payload)
    if error:
        return jsonify(error="Bad request", message=error), 400
    if Rate.query.filter_by(name=values["name"]).first():
        return jsonify(error="Conflict", message="A rate with this name already exists"), 409
    item = Rate(**values)
    db.session.add(item)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(error="Conflict", message="A rate with this name already exists"), 409
    return jsonify(item=item.to_dict()), 201


@admin_bp.put("/rates/<int:rate_id>")
@admin_required
def update_rate(rate_id):
    item, error = _get_or_404(Rate, rate_id)
    if error:
        return error
    payload = _payload()
    if payload is None:
        return jsonify(error="Bad request", message="A JSON object is required"), 400
    values, error = _validate_rate(payload, current=item)
    if error:
        return jsonify(error="Bad request", message=error), 400
    duplicate = Rate.query.filter(Rate.name == values["name"], Rate.id != item.id).first()
    if duplicate:
        return jsonify(error="Conflict", message="A rate with this name already exists"), 409
    for field, value in values.items():
        setattr(item, field, value)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(error="Conflict", message="A rate with this name already exists"), 409
    return jsonify(item=item.to_dict())


@admin_bp.delete("/rates/<int:rate_id>")
@admin_required
def delete_rate(rate_id):
    item, error = _get_or_404(Rate, rate_id)
    if error:
        return error
    db.session.delete(item)
    db.session.commit()
    return "", 204


@admin_bp.get("/settings")
@admin_required
def get_site_settings():
    item = db.session.execute(
        select(SiteSettings).order_by(SiteSettings.id).limit(1)
    ).scalar_one_or_none()
    if item is None:
        item = SiteSettings(
            contact_email=current_app.config.get("CONTACT_EMAIL", ""),
            location="Nairobi, Kenya · Serving clients across Africa and beyond",
            instagram_url=current_app.config.get("INSTAGRAM_URL", ""),
            linkedin_url=current_app.config.get("LINKEDIN_URL", ""),
        )
    return jsonify(item=item.to_dict())


@admin_bp.put("/settings")
@admin_required
def update_site_settings():
    payload = _payload()
    if payload is None:
        return jsonify(error="Bad request", message="A JSON object is required"), 400
    item = db.session.execute(
        select(SiteSettings).order_by(SiteSettings.id).limit(1)
    ).scalar_one_or_none()
    values, error = _validate_site_settings(payload, current=item)
    if error:
        return jsonify(error="Bad request", message=error), 400
    if item is None:
        item = SiteSettings(**values)
        db.session.add(item)
    else:
        for field, value in values.items():
            setattr(item, field, value)
    db.session.commit()
    return jsonify(item=item.to_dict())


@admin_bp.get("/users")
@admin_required
def list_customer_users():
    try:
        page = max(1, int(request.args.get("page", "1")))
        per_page = min(100, max(1, int(request.args.get("per_page", "25"))))
    except ValueError:
        return jsonify(error="Bad request", message="Page values must be integers"), 400
    search = request.args.get("q", "").strip()
    if len(search) > 200:
        return jsonify(error="Bad request", message="Search text is too long"), 400
    query = select(CustomerUser)
    if search:
        pattern = f"%{search}%"
        query = query.where(
            or_(
                CustomerUser.full_name.ilike(pattern),
                CustomerUser.email.ilike(pattern),
                CustomerUser.phone_number.ilike(pattern),
            )
        )
    total = db.session.scalar(select(func.count()).select_from(query.subquery())) or 0
    users = db.session.execute(
        query.order_by(CustomerUser.created_at.desc(), CustomerUser.id.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
    ).scalars()
    return jsonify(
        items=[user.to_dict() for user in users],
        page=page,
        per_page=per_page,
        total=total,
        pages=(total + per_page - 1) // per_page,
    )


@admin_bp.put("/users/<int:user_id>")
@admin_required
def update_customer_user(user_id):
    item, error = _get_or_404(CustomerUser, user_id)
    if error:
        return error
    payload = _payload()
    is_active = payload.get("is_active") if payload else None
    if not isinstance(is_active, bool):
        return jsonify(error="Bad request", message="is_active must be true or false"), 400
    item.is_active = is_active
    db.session.commit()
    return jsonify(item=item.to_dict())


@admin_bp.get("/media")
@admin_required
def list_media():
    category = request.args.get("category", "").strip()
    query = select(MediaAsset)
    if category:
        if len(category) > 80:
            return jsonify(error="Bad request", message="Category is too long"), 400
        query = query.where(MediaAsset.category == category)
    items = db.session.execute(
        query.order_by(MediaAsset.created_at.desc(), MediaAsset.id.desc()).limit(200)
    ).scalars()
    return jsonify(items=[item.to_dict() for item in items])


@admin_bp.delete("/media/<int:asset_id>")
@admin_required
def delete_media(asset_id):
    item, error = _get_or_404(MediaAsset, asset_id)
    if error:
        return error
    if _media_is_referenced(item):
        return jsonify(
            error="Conflict",
            message="This media file is in use. Remove its references before deleting it.",
        ), 409
    upload_folder = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    file_path = (upload_folder / item.filename).resolve()
    if file_path.parent != upload_folder:
        return jsonify(error="Bad request", message="Stored media path is invalid"), 400
    db.session.delete(item)
    db.session.commit()
    file_path.unlink(missing_ok=True)
    return "", 204


@admin_bp.get("/projects")
@admin_required
def list_projects():
    items = db.session.execute(
        select(Project).order_by(Project.sort_order, Project.id)
    ).scalars()
    return jsonify(items=[item.to_dict() for item in items])


@admin_bp.post("/projects")
@admin_required
def create_project():
    payload = _payload()
    if payload is None:
        return jsonify(error="Bad request", message="A JSON object is required"), 400
    values, error = _validate_project(payload)
    if error:
        return jsonify(error="Bad request", message=error), 400
    item = Project(**values)
    db.session.add(item)
    db.session.commit()
    return jsonify(item=item.to_dict()), 201


@admin_bp.put("/projects/<int:project_id>")
@admin_required
def update_project(project_id):
    item, error = _get_or_404(Project, project_id)
    if error:
        return error
    payload = _payload()
    if payload is None:
        return jsonify(error="Bad request", message="A JSON object is required"), 400
    values, error = _validate_project(payload, current=item)
    if error:
        return jsonify(error="Bad request", message=error), 400
    for field, value in values.items():
        setattr(item, field, value)
    db.session.commit()
    return jsonify(item=item.to_dict())


@admin_bp.delete("/projects/<int:project_id>")
@admin_required
def delete_project(project_id):
    item, error = _get_or_404(Project, project_id)
    if error:
        return error
    db.session.delete(item)
    db.session.commit()
    return "", 204


@admin_bp.post("/uploads")
@admin_required
def upload_project_images():
    files = request.files.getlist("files")
    if not files or len(files) > 8:
        return jsonify(error="Bad request", message="Select between one and eight images"), 400

    category = request.form.get("category", "projects").strip()
    alt_text = request.form.get("alt_text", "").strip()
    if not category or len(category) > 80 or len(alt_text) > 240:
        return jsonify(error="Bad request", message="Media category or alternative text is invalid"), 400

    upload_folder = Path(current_app.config["UPLOAD_FOLDER"])
    upload_folder.mkdir(parents=True, exist_ok=True)
    pending_uploads = []
    for file in files:
        if not file.filename:
            return jsonify(error="Bad request", message="Each image needs a filename"), 400
        safe_name = secure_filename(file.filename)
        extension = Path(safe_name).suffix.lower()
        expected_format = IMAGE_FORMATS.get(extension)
        if not safe_name or expected_format is None:
            return jsonify(error="Bad request", message="Use a JPEG, PNG, GIF, or WebP image"), 400

        contents = file.stream.read(current_app.config["MAX_IMAGE_UPLOAD_BYTES"] + 1)
        if len(contents) > current_app.config["MAX_IMAGE_UPLOAD_BYTES"]:
            return jsonify(error="Bad request", message="Each image must be 5 MB or smaller"), 400
        try:
            with Image.open(BytesIO(contents)) as image:
                if (
                    image.format != expected_format
                    or image.width * image.height > 40_000_000
                ):
                    return jsonify(error="Bad request", message="Image data does not match its file type or size"), 400
                detected_format = image.format
                image.verify()
        except (Image.DecompressionBombError, UnidentifiedImageError, OSError, SyntaxError):
            return jsonify(error="Bad request", message="Image data does not match its file type"), 400

        filename = f"{uuid4().hex}{extension}"
        pending_uploads.append(
            (filename, contents, detected_format, f"/api/uploads/{filename}")
        )

    written_paths = []
    try:
        for filename, contents, detected_format, public_url in pending_uploads:
            path = upload_folder / filename
            path.write_bytes(contents)
            written_paths.append(path)
            db.session.add(
                MediaAsset(
                    filename=filename,
                    public_url=public_url,
                    category=category,
                    content_type=IMAGE_MIME_TYPES[detected_format],
                    byte_size=len(contents),
                    alt_text=alt_text,
                )
            )
        db.session.commit()
    except (OSError, SQLAlchemyError):
        db.session.rollback()
        for path in written_paths:
            path.unlink(missing_ok=True)
        raise
    return jsonify(
        items=[public_url for _, _, _, public_url in pending_uploads],
        assets=[
            asset.to_dict()
            for asset in db.session.execute(
                select(MediaAsset)
                .where(MediaAsset.public_url.in_([entry[3] for entry in pending_uploads]))
                .order_by(MediaAsset.id)
            ).scalars()
        ],
    ), 201


@admin_bp.get("/services")
@admin_required
def list_services():
    items = db.session.execute(
        select(Service).order_by(Service.sort_order, Service.id)
    ).scalars()
    return jsonify(items=[item.to_dict() for item in items])


@admin_bp.post("/services")
@admin_required
def create_service():
    payload = _payload()
    if payload is None:
        return jsonify(error="Bad request", message="A JSON object is required"), 400
    values, error = _validate_record(payload, SERVICE_FIELDS, "features")
    if error:
        return jsonify(error="Bad request", message=error), 400
    item = Service(**values)
    db.session.add(item)
    db.session.commit()
    return jsonify(item=item.to_dict()), 201


@admin_bp.put("/services/<int:service_id>")
@admin_required
def update_service(service_id):
    item, error = _get_or_404(Service, service_id)
    if error:
        return error
    payload = _payload()
    if payload is None:
        return jsonify(error="Bad request", message="A JSON object is required"), 400
    values, error = _validate_record(payload, SERVICE_FIELDS, "features", current=item)
    if error:
        return jsonify(error="Bad request", message=error), 400
    for field, value in values.items():
        setattr(item, field, value)
    db.session.commit()
    return jsonify(item=item.to_dict())


@admin_bp.delete("/services/<int:service_id>")
@admin_required
def delete_service(service_id):
    item, error = _get_or_404(Service, service_id)
    if error:
        return error
    db.session.delete(item)
    db.session.commit()
    return "", 204


@admin_bp.put("/content")
@admin_required
def update_content():
    payload = _payload()
    if payload is None:
        return jsonify(error="Bad request", message="A JSON object is required"), 400
    values = {}
    for field in CONTENT_FIELDS:
        value = payload.get(field)
        if not isinstance(value, str) or not value.strip():
            return jsonify(
                error="Bad request",
                message=f"{field.replace('_', ' ').capitalize()} is required",
            ), 400
        max_length = (
            10000
            if field.endswith(("description", "statement"))
            else 1000
            if field == "hero_image"
            else 240
        )
        if len(value.strip()) > max_length:
            return jsonify(error="Bad request", message=f"{field} is too long"), 400
        values[field] = value.strip()

    if not _valid_asset_reference(values["hero_image"]):
        return jsonify(
            error="Bad request",
            message="Hero image must be an uploaded image, local asset, or HTTP(S) URL",
        ), 400

    company_values = payload.get("company_values")
    if not isinstance(company_values, list) or not 1 <= len(company_values) <= 12 or any(
        not isinstance(value, str) or not value.strip() or len(value) > 80
        for value in company_values
    ):
        return jsonify(error="Bad request", message="Provide up to 12 company values"), 400
    values["company_values"] = [value.strip() for value in company_values]

    item = db.session.execute(select(HomepageContent).limit(1)).scalar_one_or_none()
    if item is None:
        item = HomepageContent(**values)
        db.session.add(item)
    else:
        for field, value in values.items():
            setattr(item, field, value)
    db.session.commit()
    return jsonify(item=item.to_dict())
