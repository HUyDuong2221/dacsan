"""Xác thực hai lớp (TOTP): users.totp_enabled, totp_secret (mã hóa Fernet), totp_backup (JSON băm mã dự phòng),
totp_last_step (chống dùng lại mã).

Bỏ qua cột đã có (DB mới do create_all tạo theo model hiện tại).

Revision ID: 0016_user_totp
Revises: 0015_mail_config
Create Date: 2026-12-15
"""
import sqlalchemy as sa
from alembic import op

revision = "0016_user_totp"
down_revision = "0015_mail_config"
branch_labels = None
depends_on = None

COLUMNS = [
    sa.Column("totp_enabled", sa.Boolean, nullable=False, server_default=sa.false()),
    sa.Column("totp_secret", sa.Text, nullable=True),
    sa.Column("totp_backup", sa.Text, nullable=True),
    sa.Column("totp_last_step", sa.BigInteger, nullable=True),
]


def upgrade() -> None:
    have = {c["name"] for c in sa.inspect(op.get_bind()).get_columns("users")}
    for col in COLUMNS:
        if col.name not in have:
            op.add_column("users", col)


def downgrade() -> None:
    for col in reversed(COLUMNS):
        op.drop_column("users", col.name)
