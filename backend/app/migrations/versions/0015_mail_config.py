"""Bảng mail_config: cấu hình SMTP nhập ở trang quản trị.

Revision ID: 0015_mail_config
Revises: 0014_roles
Create Date: 2026-12-09
"""
import sqlalchemy as sa
from alembic import op

revision = "0015_mail_config"
down_revision = "0014_roles"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if "mail_config" in sa.inspect(op.get_bind()).get_table_names():
        return
    op.create_table(
        "mail_config",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("host", sa.String(255), nullable=False),
        sa.Column("port", sa.Integer, nullable=False),
        sa.Column("security", sa.String(10), nullable=False),
        sa.Column("username", sa.String(255), nullable=False, server_default=""),
        sa.Column("password_enc", sa.Text, nullable=False, server_default=""),
        sa.Column("sender", sa.String(255), nullable=False),
        sa.Column("site_url", sa.String(300), nullable=False, server_default=""),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("mail_config")
