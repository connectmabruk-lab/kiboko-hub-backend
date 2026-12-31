from app.extensions import db


def test_public_content_is_seeded_and_readable(client):
    projects = client.get("/api/projects")
    services = client.get("/api/services")
    content = client.get("/api/content")

    assert projects.status_code == 200
    assert projects.get_json()["items"] == []
    assert services.status_code == 200
    assert len(services.get_json()["items"]) == 7
    assert content.get_json()["hero_headline"] == "Where Nature Meets Innovation."
    assert content.get_json()["hero_image"] == "/assets/forest-hero.jpg"
    assert content.get_json()["company_values"] == [
        "Innovation", "Integrity", "Creativity", "Reliability", "Sustainability", "Excellence"
    ]


def test_enquiry_validation_and_persistence(client, app):
    invalid = client.post(
        "/api/enquiries",
        json={"name": "A", "email": "not-an-email", "subject": "Hello", "message": "Hi"},
    )
    assert invalid.status_code == 400

    created = client.post(
        "/api/enquiries",
        json={
            "name": "Ari",
            "email": "ari@example.com",
            "subject": "A thoughtful project",
            "message": "I'd like to talk about a project.",
            "phone_number": "+254700000000",
            "company": "Ari Studio",
            "service_required": "Website Development",
            "budget_range": "Bronze: KSh 16,000–30,000",
        },
    )
    assert created.status_code == 201
    with app.app_context():
        from app.models import Enquiry

        assert Enquiry.query.count() == 1
        enquiry = Enquiry.query.one()
        assert enquiry.status == "New"
        assert enquiry.phone_number == "+254700000000"
        assert enquiry.company == "Ari Studio"
        assert enquiry.service_required == "Website Development"


def test_admin_crud_requires_authentication_and_revokes_logout(client, admin_headers):
    assert client.get("/api/admin/projects").status_code == 401

    created = client.post(
        "/api/admin/projects",
        headers=admin_headers,
        json={
            "title": "New project",
            "category": "Web",
            "description": "A meaningful project.",
            "image": "https://example.com/image.jpg",
            "tags": ["Design"],
            "live_url": "",
            "overview": "Project overview from the portfolio record.",
            "features": ["Accessible forms"],
            "frontend_technologies": ["React"],
            "backend_technologies": ["Flask"],
            "database_technologies": ["PostgreSQL"],
            "published": False,
        },
    )
    assert created.status_code == 201
    project_id = created.get_json()["item"]["id"]
    assert created.get_json()["item"]["published"] is False
    assert client.get("/api/projects").get_json()["items"] == []
    assert client.get(f"/api/projects/{project_id}").status_code == 404

    updated = client.put(
        f"/api/admin/projects/{project_id}",
        headers=admin_headers,
        json={"title": "Updated project", "published": True, "featured": True},
    )
    assert updated.status_code == 200
    assert updated.get_json()["item"]["title"] == "Updated project"
    assert updated.get_json()["item"]["featured"] is True
    assert client.get("/api/projects").get_json()["items"][0]["title"] == "Updated project"
    detail = client.get(f"/api/projects/{project_id}").get_json()["item"]
    assert detail["overview"] == "Project overview from the portfolio record."
    assert detail["frontend_technologies"] == ["React"]

    incomplete = client.post(
        "/api/admin/projects",
        headers=admin_headers,
        json={
            "title": "Incomplete",
            "category": "Web",
            "description": "Missing its image.",
            "image": "",
            "published": True,
        },
    )
    assert incomplete.status_code == 400

    assert client.put(
        f"/api/admin/enquiries/1",
        headers=admin_headers,
        json={"status": "Resolved"},
    ).status_code == 404

    assert client.post("/api/auth/logout", headers=admin_headers).status_code == 200
    assert client.get("/api/admin/projects", headers=admin_headers).status_code == 401


def test_admin_service_crud_and_enquiry_status(client, admin_headers):
    service = client.post(
        "/api/admin/services",
        headers=admin_headers,
        json={
            "title": "Field research",
            "category": "Strategy",
            "description": "Research to shape a useful digital product.",
            "features": ["Interviews", "Prototyping"],
        },
    )
    assert service.status_code == 201
    service_id = service.get_json()["item"]["id"]
    updated = client.put(
        f"/api/admin/services/{service_id}",
        headers=admin_headers,
        json={"title": "Field research & strategy"},
    )
    assert updated.status_code == 200
    assert updated.get_json()["item"]["title"] == "Field research & strategy"
    assert client.delete(
        f"/api/admin/services/{service_id}", headers=admin_headers
    ).status_code == 204

    enquiry = client.post(
        "/api/enquiries",
        json={
            "name": "Ari",
            "email": "ari@example.com",
            "subject": "A project",
            "message": "Let's discuss.",
        },
    )
    enquiry_id = enquiry.get_json()["id"]
    status = client.put(
        f"/api/admin/enquiries/{enquiry_id}",
        headers=admin_headers,
        json={"status": "In progress"},
    )
    assert status.status_code == 200
    assert status.get_json()["item"]["status"] == "In progress"


def test_homepage_changes_are_publicly_visible(client, admin_headers):
    response = client.get("/api/content")
    content = response.get_json()
    content["hero_headline"] = "Technology for a better future."
    content["vision_statement"] = "Trusted digital progress across Africa."
    content["company_values"] = ["Trust", "Care"]

    update = client.put("/api/admin/content", headers=admin_headers, json=content)
    assert update.status_code == 200
    public_content = client.get("/api/content").get_json()
    assert public_content["hero_headline"] == "Technology for a better future."
    assert public_content["vision_statement"] == "Trusted digital progress across Africa."
    assert public_content["company_values"] == ["Trust", "Care"]

    content["hero_image"] = "/assets/a-different-image.jpg"
    assert client.put("/api/admin/content", headers=admin_headers, json=content).status_code == 400


def test_login_rate_limit_and_first_login_password_change(client, app):
    with app.app_context():
        from app.models import AdminUser

        admin = AdminUser(email="first-login@example.com", must_change_password=True)
        admin.set_password("Temporary-QA-Password-123!")
        db.session.add(admin)
        db.session.commit()
        assert admin.password_hash.startswith("$argon2id$")

    response = client.post(
        "/api/auth/login",
        json={"email": "first-login@example.com", "password": "Temporary-QA-Password-123!"},
    )
    assert response.status_code == 200
    headers = {"Authorization": f"Bearer {response.get_json()['access_token']}"}
    assert response.get_json()["admin"]["must_change_password"] is True
    assert client.get("/api/admin/projects", headers=headers).status_code == 403

    changed = client.post(
        "/api/auth/change-password",
        headers=headers,
        json={
            "current_password": "Temporary-QA-Password-123!",
            "new_password": "Permanent-QA-Password-456!",
            "confirm_password": "Permanent-QA-Password-456!",
        },
    )
    assert changed.status_code == 200
    assert changed.get_json()["admin"]["must_change_password"] is False
    assert client.get("/api/admin/projects", headers=headers).status_code == 200


def test_admin_image_upload_validates_content_and_serves_image(client, admin_headers, app, tmp_path):
    from io import BytesIO
    from PIL import Image

    image_buffer = BytesIO()
    Image.new("RGB", (4, 4), color=(18, 59, 42)).save(image_buffer, format="PNG")
    image_buffer.seek(0)
    with app.app_context():
        app.config["UPLOAD_FOLDER"] = str(tmp_path)

    response = client.post(
        "/api/admin/uploads",
        headers=admin_headers,
        data={"files": (image_buffer, "forest.png")},
        content_type="multipart/form-data",
    )
    assert response.status_code == 201
    image_path = response.get_json()["items"][0]
    assert image_path.startswith("/api/uploads/")
    assert client.get(image_path).status_code == 200

    bad_image = client.post(
        "/api/admin/uploads",
        headers=admin_headers,
        data={"files": (BytesIO(b"<svg></svg>"), "unsafe.svg")},
        content_type="multipart/form-data",
    )
    assert bad_image.status_code == 400


def test_login_locks_out_only_after_repeated_failures(client):
    for _ in range(5):
        assert client.post(
            "/api/auth/login",
            json={"email": "unknown@example.com", "password": "wrong"},
        ).status_code == 401
    assert client.post(
        "/api/auth/login",
        json={"email": "unknown@example.com", "password": "wrong"},
    ).status_code == 429
