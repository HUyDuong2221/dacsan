"""Tách vai trò ra bảng roles (kèm danh sách quyền); users.role (chuỗi) thành users.role_id (khóa ngoại).

Revision ID: 0014_roles
Revises: 0013_post_cover
Create Date: 2026-11-30
"""
import json

import sqlalchemy as sa
from alembic import op

from app.permissions import DEFAULT_ROLE, DEFAULT_ROLES

revision = "0014_roles"
down_revision = "0013_post_cover"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    # DB trống và DB cũ khi khởi động: init_db() đã create_all bảng roles; chạy alembic riêng thì tạo ở đây
    if "roles" not in sa.inspect(bind).get_table_names():
        op.create_table(
            "roles",
            sa.Column("id", sa.Integer, primary_key=True),
            sa.Column("code", sa.String(60), nullable=False, unique=True),
            sa.Column("name", sa.String(100), nullable=False, unique=True),
            sa.Column("description", sa.String(300), nullable=False, server_default=""),
            sa.Column("permissions", sa.JSON, nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )
    have = {r[0] for r in bind.execute(sa.text("SELECT code FROM roles"))}
    for r in DEFAULT_ROLES:
        if r["code"] not in have:
            bind.execute(
                sa.text("INSERT INTO roles (code, name, description, permissions) VALUES (:code, :name, :description, :permissions)"),
                {**r, "permissions": json.dumps(r["permissions"])},
            )

    cols = {c["name"] for c in sa.inspect(bind).get_columns("users")}
    if "role_id" in cols:
        return
    op.add_column("users", sa.Column("role_id", sa.Integer, nullable=True))
    op.execute("UPDATE users SET role_id = (SELECT roles.id FROM roles WHERE roles.code = users.role)")
    # giá trị lạ (không có vai trò tương ứng): đưa về vai trò ít quyền nhất
    bind.execute(sa.text("UPDATE users SET role_id = (SELECT id FROM roles WHERE code = :c) WHERE role_id IS NULL"),
                 {"c": DEFAULT_ROLE})
    with op.batch_alter_table("users") as batch:  # SQLite phải dựng lại bảng; Postgres chạy ALTER bình thường
        batch.alter_column("role_id", existing_type=sa.Integer, nullable=False)
        batch.create_foreign_key("users_role_id_fkey", "roles", ["role_id"], ["id"], ondelete="RESTRICT")
        batch.create_index("ix_users_role_id", ["role_id"])
        batch.drop_column("role")


def downgrade() -> None:
    op.add_column("users", sa.Column("role", sa.String(20), nullable=True))
    # vai trò tự tạo không biểu diễn được ở dạng cũ: về cộng tác viên
    op.execute(
        "UPDATE users SET role = (SELECT CASE WHEN roles.code IN ('admin', 'editor') THEN roles.code ELSE 'contributor' END "
        "FROM roles WHERE roles.id = users.role_id)"
    )
    with op.batch_alter_table("users") as batch:
        batch.drop_index("ix_users_role_id")
        batch.drop_constraint("users_role_id_fkey", type_="foreignkey")
        batch.drop_column("role_id")
    op.drop_table("roles")
