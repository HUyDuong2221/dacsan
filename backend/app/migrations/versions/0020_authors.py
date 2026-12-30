"""Hồ sơ tác giả (bảng authors) và quyền authors.manage cho vai trò Biên tập viên.

Vai trò tự tạo không được cấp quyền mới: quản trị viên tự tích chọn ở "Quản lý vai trò".

Revision ID: 0020_authors
Revises: 0019_publishing_workflow
Create Date: 2026-12-30
"""
import sqlalchemy as sa
from alembic import op

revision = "0020_authors"
down_revision = "0019_publishing_workflow"
branch_labels = None
depends_on = None

KEY = "authors.manage"
ROLES = sa.table("roles", sa.column("code", sa.String), sa.column("permissions", sa.JSON))


def _editor(bind) -> list | None:
    row = bind.execute(sa.select(ROLES.c.permissions).where(ROLES.c.code == "editor")).first()
    return list(row[0] or []) if row else None


def upgrade() -> None:
    bind = op.get_bind()
    if "authors" not in sa.inspect(bind).get_table_names():
        op.create_table(
            "authors",
            sa.Column("id", sa.Integer, primary_key=True),
            sa.Column("slug", sa.String(200), nullable=False),
            sa.Column("name", sa.String(200), nullable=False),
            sa.Column("aliases", sa.Text, nullable=True),
            sa.Column("degree", sa.String(100), nullable=False, server_default=""),
            sa.Column("workplace", sa.String(300), nullable=False, server_default=""),
            sa.Column("photo_url", sa.String(500), nullable=True),
            sa.Column("bio", sa.Text, nullable=True),
            sa.Column("link", sa.String(500), nullable=True),
            sa.Column("published", sa.Boolean, nullable=False, server_default=sa.false()),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )
        op.create_index("ix_authors_slug", "authors", ["slug"], unique=True)
    have = _editor(bind)
    if have is not None and KEY not in have:
        bind.execute(ROLES.update().where(ROLES.c.code == "editor").values(permissions=[*have, KEY]))


def downgrade() -> None:
    bind = op.get_bind()
    have = _editor(bind)
    if have is not None and KEY in have:
        bind.execute(ROLES.update().where(ROLES.c.code == "editor").values(permissions=[k for k in have if k != KEY]))
    op.drop_table("authors")
