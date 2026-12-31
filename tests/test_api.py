from app.extensions import db
from app.models import CustomerUser, Notification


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


def test_cors_allows_only_configured_frontend_origin(client):
    allowed = client.get(
        "/api/health",
        headers={"Origin": "http://localhost:5173"},
    )
    shared_browser = client.get(
        "/api/health",
        headers={"Origin": "http://127.0.0.1:5174"},
    )
    denied = client.get(
        "/api/health",
        headers={"Origin": "https://untrusted.example"},
    )

    assert allowed.headers["Access-Control-Allow-Origin"] == "http://localhost:5173"
    assert shared_browser.headers["Access-Control-Allow-Origin"] == "http://127.0.0.1:5174"
    assert "Access-Control-Allow-Origin" not in denied.headers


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
        json={"status": "In Progress"},
    )
    assert status.status_code == 200
    assert status.get_json()["item"]["status"] == "In Progress"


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

    content["hero_image"] = "/api/uploads/a-different-image.jpg"
    assert client.put("/api/admin/content", headers=admin_headers, json=content).status_code == 200
    content["hero_image"] = "javascript:alert(1)"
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


def test_customer_registration_login_and_admin_token_isolation(client, app, admin_headers):
    registration = client.post(
        "/api/users/register",
        json={
            "full_name": "Casey Customer",
            "email": "CASEY@example.com",
            "phone_number": "+254700000000",
            "password": "a-strong-customer-password",
        },
    )
    assert registration.status_code == 201
    user = registration.get_json()["user"]
    assert user["email"] == "casey@example.com"
    assert "password_hash" not in user
    customer_headers = {
        "Authorization": f"Bearer {registration.get_json()['access_token']}"
    }

    with app.app_context():
        customer = CustomerUser.query.filter_by(email="casey@example.com").one()
        assert customer.password_hash.startswith("$argon2id$")
        assert customer.check_password("a-strong-customer-password")
        assert not customer.check_password("incorrect-password")

    duplicate = client.post(
        "/api/users/register",
        json={
            "full_name": "Casey",
            "email": "casey@example.com",
            "password": "a-strong-customer-password",
        },
    )
    assert duplicate.status_code == 409
    assert client.post(
        "/api/users/register",
        json={"full_name": "Casey", "email": "invalid", "password": "short"},
    ).status_code == 400

    login = client.post(
        "/api/users/login",
        json={"email": "CASEY@example.com", "password": "a-strong-customer-password"},
    )
    assert login.status_code == 200
    logged_in_headers = {"Authorization": f"Bearer {login.get_json()['access_token']}"}
    assert client.get("/api/users/me", headers=logged_in_headers).get_json()["user"]["id"] == user["id"]
    assert client.get("/api/admin/projects", headers=logged_in_headers).status_code == 401
    assert client.get("/api/users/me", headers=admin_headers).status_code == 401
    assert client.post("/api/users/logout", headers=logged_in_headers).status_code == 200
    assert client.get("/api/users/me", headers=logged_in_headers).status_code == 401


def test_rates_crud_publication_and_dashboard_statistics(client, admin_headers):
    initial = client.get("/api/rates")
    assert initial.status_code == 200
    assert [item["name"] for item in initial.get_json()["items"]] == ["Bronze", "Silver", "Gold"]

    created = client.post(
        "/api/admin/rates",
        headers=admin_headers,
        json={
            "name": "Consultation",
            "tier": "Hourly",
            "category": "Advisory",
            "pricing_type": "hourly",
            "price_label": "KSh 4,000 / hour",
            "positioning": "For a focused conversation.",
            "description": "A single working session.",
            "benefits": ["Expert guidance"],
            "conditions": "Booked in advance.",
            "action_label": "Book now",
            "sort_order": 3,
        },
    )
    assert created.status_code == 201
    rate_id = created.get_json()["item"]["id"]
    assert client.get("/api/rates").get_json()["items"][-1]["name"] == "Consultation"

    updated = client.put(
        f"/api/admin/rates/{rate_id}",
        headers=admin_headers,
        json={"active": False, "price_label": "KSh 4,500 / hour"},
    )
    assert updated.status_code == 200
    assert all(
        item["name"] != "Consultation"
        for item in client.get("/api/rates").get_json()["items"]
    )
    assert client.delete(f"/api/admin/rates/{rate_id}", headers=admin_headers).status_code == 204

    overview = client.get("/api/admin/overview", headers=admin_headers).get_json()
    assert overview["counts"]["services"] == 7
    assert overview["counts"]["customers"] == 0
    assert "unread_notifications" in overview["counts"]


def test_enquiry_filters_notes_notifications_and_archive(client, admin_headers, app):
    created = client.post(
        "/api/enquiries",
        json={
            "name": "Jamie Example",
            "email": "jamie@example.com",
            "subject": "Brand project",
            "message": "A visual identity and website.",
            "service_required": "Branding and Creativity",
        },
    )
    assert created.status_code == 201
    enquiry_id = created.get_json()["id"]

    with app.app_context():
        notification = Notification.query.one()
        assert notification.enquiry_id == enquiry_id
        assert notification.read_at is None

    results = client.get(
        "/api/admin/enquiries?q=Jamie&status=New",
        headers=admin_headers,
    ).get_json()
    assert results["total"] == 1
    assert results["items"][0]["name"] == "Jamie Example"

    updated = client.put(
        f"/api/admin/enquiries/{enquiry_id}",
        headers=admin_headers,
        json={"status": "Responded", "internal_notes": "Sent a reply."},
    )
    assert updated.get_json()["item"]["status"] == "Responded"
    assert updated.get_json()["item"]["internal_notes"] == "Sent a reply."

    notifications = client.get("/api/admin/notifications", headers=admin_headers).get_json()
    assert notifications["unread_count"] == 1
    notification_id = notifications["items"][0]["id"]
    assert client.put(
        f"/api/admin/notifications/{notification_id}",
        headers=admin_headers,
        json={"read": True},
    ).status_code == 200
    assert client.get(
        "/api/admin/notifications", headers=admin_headers
    ).get_json()["unread_count"] == 0

    assert client.put(
        f"/api/admin/enquiries/{enquiry_id}",
        headers=admin_headers,
        json={"status": "Archived"},
    ).status_code == 200
    assert client.get(
        "/api/admin/enquiries?status=Archived", headers=admin_headers
    ).get_json()["total"] == 1


def test_site_settings_are_database_backed_and_public(client, admin_headers):
    payload = {
        "contact_email": "hello@example.com",
        "phone_number": "+254700000001",
        "location": "Nairobi",
        "social_links": {
            "instagram": "https://instagram.com/kibokohub",
            "linkedin": "",
        },
        "footer_tagline": "Built with care.",
        "logo_image": "",
        "seo_title": "Kiboko Hub",
        "seo_description": "A digital studio.",
        "announcement": "Now booking.",
        "faqs": [{"question": "How do I start?", "answer": "Send us a project enquiry."}],
    }
    update = client.put("/api/admin/settings", headers=admin_headers, json=payload)
    assert update.status_code == 200
    assert client.get("/api/settings").get_json()["contact_email"] == "hello@example.com"
    assert client.get("/api/settings").get_json()["faqs"][0]["question"] == "How do I start?"

    invalid = dict(payload, contact_email="not an email")
    assert client.put("/api/admin/settings", headers=admin_headers, json=invalid).status_code == 400
