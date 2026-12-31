"""Add Kiboko Hub portfolio, contact, and admin-onboarding fields.

Revision ID: 1f4a8d7c2b90
Revises: b9cd8397ae5e
Create Date: 2026-12-31
"""
from alembic import op
import sqlalchemy as sa


revision = "1f4a8d7c2b90"
down_revision = "b9cd8397ae5e"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "admin_user",
        sa.Column("role", sa.String(length=32), nullable=False, server_default="admin"),
    )
    op.add_column(
        "admin_user",
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.add_column(
        "admin_user",
        sa.Column(
            "must_change_password",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )

    project_columns = (
        ("overview", sa.Text(), True, None),
        ("problem", sa.Text(), True, None),
        ("solution", sa.Text(), True, None),
        ("objectives", sa.Text(), True, None),
        ("features", sa.JSON(), False, "'[]'"),
        ("frontend_technologies", sa.JSON(), False, "'[]'"),
        ("backend_technologies", sa.JSON(), False, "'[]'"),
        ("database_technologies", sa.JSON(), False, "'[]'"),
        ("images", sa.JSON(), False, "'[]'"),
        ("completed_on", sa.Date(), True, None),
        ("featured", sa.Boolean(), False, sa.false()),
        ("published", sa.Boolean(), False, sa.true()),
    )
    for name, column_type, nullable, default in project_columns:
        op.add_column(
            "project",
            sa.Column(
                name,
                column_type,
                nullable=nullable,
                server_default=(
                    sa.text(default) if isinstance(default, str) else default
                ),
            ),
        )

    op.add_column(
        "service",
        sa.Column("icon", sa.String(length=40), nullable=False, server_default="globe"),
    )

    for name, column_type in (
        ("phone_number", sa.String(length=50)),
        ("company", sa.String(length=180)),
        ("service_required", sa.String(length=120)),
        ("budget_range", sa.String(length=80)),
    ):
        op.add_column("enquiry", sa.Column(name, column_type, nullable=True))

    op.add_column(
        "homepage_content",
        sa.Column(
            "vision_statement",
            sa.Text(),
            nullable=False,
            server_default="",
        ),
    )
    op.add_column(
        "homepage_content",
        sa.Column(
            "company_values",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
    )

    op.create_table(
        "login_attempt",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("email_hash", sa.String(length=64), nullable=False),
        sa.Column("ip_address", sa.String(length=45), nullable=False),
        sa.Column("attempted_at", sa.DateTime(timezone=False), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_login_attempt_email_hash", "login_attempt", ["email_hash"])
    op.create_index("ix_login_attempt_ip_address", "login_attempt", ["ip_address"])
    op.create_index("ix_login_attempt_attempted_at", "login_attempt", ["attempted_at"])


def downgrade():
    op.drop_index("ix_login_attempt_attempted_at", table_name="login_attempt")
    op.drop_index("ix_login_attempt_ip_address", table_name="login_attempt")
    op.drop_index("ix_login_attempt_email_hash", table_name="login_attempt")
    op.drop_table("login_attempt")

    op.drop_column("homepage_content", "company_values")
    op.drop_column("homepage_content", "vision_statement")

    for name in ("budget_range", "service_required", "company", "phone_number"):
        op.drop_column("enquiry", name)

    op.drop_column("service", "icon")

    for name in (
        "published",
        "featured",
        "completed_on",
        "images",
        "database_technologies",
        "backend_technologies",
        "frontend_technologies",
        "features",
        "objectives",
        "solution",
        "problem",
        "overview",
    ):
        op.drop_column("project", name)

    for name in ("must_change_password", "is_active", "role"):
        op.drop_column("admin_user", name)
