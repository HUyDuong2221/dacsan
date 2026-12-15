"""Bảng user_sessions: phiên đăng nhập phía máy chủ (thu hồi khi đăng xuất, hết hạn khi không hoạt động).

Revision ID: 0017_user_sessions
Revises: 0016_user_totp
Create Date: 2026-12-15
"""
import sqlalchemy as sa
from alembic import op

revision = "0017_user_sessions"
down_revision = "0016_user_totp"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if "user_sessions" in sa.inspect(op.get_bind()).get_table_names():
        return
    op.create_table(
        "user_sessions",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ip", sa.String(64), nullable=False, server_default=""),
        sa.Column("user_agent", sa.String(300), nullable=False, server_default=""),
        sa.Column("weak_password", sa.Boolean, nullable=False, server_default=sa.false()),
    )
    op.create_index("ix_user_sessions_user_id", "user_sessions", ["user_id"])


def downgrade() -> None:
    op.drop_table("user_sessions")
