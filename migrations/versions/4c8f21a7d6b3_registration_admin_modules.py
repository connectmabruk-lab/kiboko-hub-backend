"""Add customer accounts and database-backed admin modules.

Revision ID: 4c8f21a7d6b3
Revises: 1f4a8d7c2b90
Create Date: 2026-12-31
"""
from alembic import op
import sqlalchemy as sa


revision = "4c8f21a7d6b3"
down_revision = "1f4a8d7c2b90"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("project", sa.Column("location", sa.String(length=180), nullable=True))

    op.add_column("service", sa.Column("image", sa.String(length=1000), nullable=True))
    op.add_column("service", sa.Column("price_label", sa.String(length=160), nullable=True))
    op.add_column(
        "service",
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.add_column(
        "service",
        sa.Column("featured", sa.Boolean(), nullable=False, server_default=sa.false()),
    )

    op.add_column(
        "enquiry",
        sa.Column("internal_notes", sa.Text(), nullable=False, server_default=""),
    )
    op.add_column(
        "enquiry",
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.execute("UPDATE enquiry SET updated_at = CURRENT_TIMESTAMP")
    with op.batch_alter_table("enquiry") as batch_op:
        batch_op.alter_column(
            "updated_at",
            existing_type=sa.DateTime(timezone=True),
            nullable=False,
        )
    op.execute("UPDATE enquiry SET status = 'In Progress' WHERE status = 'In progress'")
    op.execute("UPDATE enquiry SET status = 'Completed' WHERE status = 'Resolved'")

    op.create_table(
        "customer_user",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("phone_number", sa.String(length=50), nullable=True),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
    )
    op.create_index("ix_customer_user_email", "customer_user", ["email"], unique=True)

    op.create_table(
        "rate",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("tier", sa.String(length=120), nullable=False, server_default=""),
        sa.Column("category", sa.String(length=80), nullable=False, server_default="Web development"),
        sa.Column("pricing_type", sa.String(length=20), nullable=False, server_default="fixed"),
        sa.Column("price_label", sa.String(length=160), nullable=False),
        sa.Column("positioning", sa.Text(), nullable=False, server_default=""),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("benefits", sa.JSON(), nullable=False, server_default=sa.text("'[]'")),
        sa.Column("conditions", sa.Text(), nullable=False, server_default=""),
        sa.Column("action_label", sa.String(length=80), nullable=False, server_default="Get started"),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("featured", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )

    op.create_table(
        "site_settings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("contact_email", sa.String(length=254), nullable=False, server_default=""),
        sa.Column("phone_number", sa.String(length=50), nullable=False, server_default=""),
        sa.Column("location", sa.String(length=240), nullable=False, server_default=""),
        sa.Column("instagram_url", sa.String(length=1000), nullable=False, server_default=""),
        sa.Column("linkedin_url", sa.String(length=1000), nullable=False, server_default=""),
        sa.Column("footer_tagline", sa.String(length=500), nullable=False, server_default=""),
        sa.Column("logo_image", sa.String(length=1000), nullable=False, server_default=""),
        sa.Column("seo_title", sa.String(length=240), nullable=False, server_default=""),
        sa.Column("seo_description", sa.String(length=500), nullable=False, server_default=""),
        sa.Column("announcement", sa.String(length=500), nullable=False, server_default=""),
        sa.Column("faqs", sa.JSON(), nullable=False, server_default=sa.text("'[]'")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "media_asset",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("public_url", sa.String(length=1000), nullable=False),
        sa.Column("category", sa.String(length=80), nullable=False, server_default="general"),
        sa.Column("content_type", sa.String(length=80), nullable=False),
        sa.Column("byte_size", sa.Integer(), nullable=False),
        sa.Column("alt_text", sa.String(length=240), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("filename"),
        sa.UniqueConstraint("public_url"),
    )

    op.create_table(
        "notification",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(length=40), nullable=False),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("message", sa.String(length=500), nullable=False),
        sa.Column("enquiry_id", sa.Integer(), nullable=True),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["enquiry_id"], ["enquiry.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_notification_read_at", "notification", ["read_at"])
    op.create_index("ix_notification_created_at", "notification", ["created_at"])


def downgrade():
    raise RuntimeError(
        "This data-preserving feature migration has no automatic downgrade. "
        "Back up and plan any rollback explicitly."
    )
