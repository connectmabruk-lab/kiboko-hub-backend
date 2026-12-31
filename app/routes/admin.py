from datetime import date
from urllib.parse import urlparse
from io import BytesIO
from pathlib import Path
from uuid import uuid4

from flask import Blueprint, current_app, jsonify, request
from PIL import Image, UnidentifiedImageError
from sqlalchemy import select
from werkzeug.utils import secure_filename

from ..extensions import db
from ..models import Enquiry, HomepageContent, Project, Service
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
SERVICE_FIELDS = ("title", "category", "description", "features", "icon")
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

        if field in {"overview", "problem", "solution", "objectives"} and value in ("", None):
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
    for field in fields:
        value = payload.get(field, getattr(current, field, None) if current else None)
        if field == "icon":
            if value is None:
                value = "globe"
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
        if not isinstance(value, str) or not value.strip():
            return None, f"{field.replace('_', ' ').capitalize()} is required"
        max_length = 5000 if field == "description" else 120 if field == "title" else 80
        if len(value.strip()) > max_length:
            return None, f"{field.replace('_', ' ').capitalize()} is too long"
        values[field] = value.strip()
    return values, None


def _get_or_404(model, record_id):
    item = db.session.get(model, record_id)
    if item is None:
        return None, (jsonify(error="Not found", message="Record was not found"), 404)
    return item, None


@admin_bp.get("/enquiries")
@admin_required
def list_enquiries():
    items = db.session.execute(
        select(Enquiry).order_by(Enquiry.created_at.desc())
    ).scalars()
    return jsonify(items=[item.to_dict() for item in items])


@admin_bp.put("/enquiries/<int:enquiry_id>")
@admin_required
def update_enquiry(enquiry_id):
    item, error = _get_or_404(Enquiry, enquiry_id)
    if error:
        return error
    payload = _payload()
    status = payload.get("status") if payload else None
    if status not in ("New", "In progress", "Resolved"):
        return jsonify(error="Bad request", message="Choose a valid enquiry status"), 400
    item.status = status
    db.session.commit()
    return jsonify(item=item.to_dict())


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
                if image.format != expected_format or image.width * image.height > 40_000_000:
                    return jsonify(error="Bad request", message="Image data does not match its file type or size"), 400
                image.verify()
        except (Image.DecompressionBombError, UnidentifiedImageError, OSError, SyntaxError):
            return jsonify(error="Bad request", message="Image data does not match its file type"), 400

        filename = f"{uuid4().hex}{extension}"
        pending_uploads.append((filename, contents))

    for filename, contents in pending_uploads:
        (upload_folder / filename).write_bytes(contents)
    return jsonify(items=[f"/api/uploads/{filename}" for filename, _ in pending_uploads]), 201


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
        max_length = 10000 if field.endswith(("description", "statement")) else 240
        if len(value.strip()) > max_length:
            return jsonify(error="Bad request", message=f"{field} is too long"), 400
        values[field] = value.strip()

    if values["hero_image"] != current_app.config["HERO_IMAGE_PATH"]:
        return jsonify(
            error="Bad request",
            message="The existing hero background image cannot be changed.",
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
