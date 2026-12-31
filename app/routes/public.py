import re

from flask import Blueprint, current_app, jsonify, request, send_from_directory
from sqlalchemy import select

from ..extensions import db
from ..models import Enquiry, HomepageContent, Project, Service


public_bp = Blueprint("public", __name__, url_prefix="/api")
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
SERVICE_OPTIONS = {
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


@public_bp.get("/projects")
def projects():
    items = db.session.execute(
        select(Project)
        .where(Project.published.is_(True))
        .order_by(Project.sort_order, Project.id)
    ).scalars()
    return jsonify(items=[project.to_dict() for project in items])


@public_bp.get("/projects/<int:project_id>")
def project_detail(project_id):
    project = db.session.execute(
        select(Project).where(
            Project.id == project_id,
            Project.published.is_(True),
        )
    ).scalar_one_or_none()
    if project is None:
        return jsonify(error="Not found", message="Published project was not found"), 404
    return jsonify(item=project.to_dict())


@public_bp.get("/services")
def services():
    items = db.session.execute(
        select(Service).order_by(Service.sort_order, Service.id)
    ).scalars()
    return jsonify(items=[service.to_dict() for service in items])


@public_bp.get("/content")
def content():
    item = db.session.execute(select(HomepageContent).limit(1)).scalar_one_or_none()
    if item is None:
        from ..services.seed import SEED_CONTENT

        return jsonify(SEED_CONTENT)
    return jsonify(item.to_dict())


@public_bp.get("/settings")
def settings():
    contact_email = current_app.config.get("CONTACT_EMAIL", "")
    if "verdant" in contact_email.lower():
        current_app.logger.warning(
            "The configured public contact address still uses the previous brand; "
            "configure a verified Kiboko Hub contact address."
        )
        contact_email = ""
    return jsonify(
        contact_email=contact_email,
        location="Nairobi, Kenya · Serving clients across Africa and beyond",
        social_links={
            "instagram": current_app.config.get(
                "INSTAGRAM_URL", ""
            ),
            "linkedin": current_app.config.get(
                "LINKEDIN_URL", ""
            ),
        },
    )


@public_bp.get("/uploads/<path:filename>")
def uploaded_image(filename):
    return send_from_directory(
        current_app.config["UPLOAD_FOLDER"],
        filename,
        conditional=True,
        max_age=3600,
    )


@public_bp.post("/enquiries")
def create_enquiry():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="Bad request", message="A JSON object is required"), 400

    fields = ("name", "email", "subject", "message")
    values = {field: payload.get(field) for field in fields}
    for field, value in values.items():
        if not isinstance(value, str) or not value.strip():
            return jsonify(
                error="Bad request", message=f"{field.capitalize()} is required"
            ), 400
    values = {field: value.strip() for field, value in values.items()}
    if len(values["name"]) > 120 or len(values["email"]) > 254:
        return jsonify(error="Bad request", message="A field is too long"), 400
    if len(values["subject"]) > 160 or len(values["message"]) > 5000:
        return jsonify(error="Bad request", message="A field is too long"), 400
    if not EMAIL_PATTERN.match(values["email"]):
        return jsonify(error="Bad request", message="Enter a valid email address"), 400

    optional_fields = {
        "phone_number": 50,
        "company": 180,
        "service_required": 120,
        "budget_range": 80,
    }
    for field, max_length in optional_fields.items():
        value = payload.get(field, "")
        if value is None:
            value = ""
        if not isinstance(value, str) or len(value.strip()) > max_length:
            return jsonify(error="Bad request", message=f"{field.replace('_', ' ').capitalize()} is invalid"), 400
        values[field] = value.strip() or None

    if values["service_required"] and values["service_required"] not in SERVICE_OPTIONS:
        return jsonify(error="Bad request", message="Choose a valid service"), 400
    if values["budget_range"] and values["budget_range"] not in BUDGET_OPTIONS:
        return jsonify(error="Bad request", message="Choose a valid budget range"), 400

    enquiry = Enquiry(**values)
    db.session.add(enquiry)
    db.session.commit()
    return jsonify(message="Your message has been received", id=enquiry.id), 201
