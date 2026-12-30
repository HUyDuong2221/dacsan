"""Quy trình xuất bản: hẹn giờ công bố, lịch sử phiên bản nội dung, các bản thảo cũ của bài gửi.

- issues.publish_at, posts.publish_at: giờ tự công bố (services/scheduler.py).
- content_versions: bản cũ của nội dung mỗi lần sửa (routers/crud.py).
- submission_files: bản thảo cũ khi tác giả nộp bản sửa (routers/submissions.py).
Bỏ qua phần đã có (DB mới do create_all tạo theo model hiện tại).

Revision ID: 0019_publishing_workflow
Revises: 0018_page_attachment
Create Date: 2026-12-30
"""
import sqlalchemy as sa
from alembic import op

revision = "0019_publishing_workflow"
down_revision = "0018_page_attachment"
branch_labels = None
depends_on = None


def upgrade() -> None:
    insp = sa.inspect(op.get_bind())
    tables = insp.get_table_names()
    for t in ("issues", "posts"):
        if "publish_at" not in {c["name"] for c in insp.get_columns(t)}:
            op.add_column(t, sa.Column("publish_at", sa.DateTime(timezone=True), nullable=True))
    if "content_versions" not in tables:
        op.create_table(
            "content_versions",
            sa.Column("id", sa.Integer, primary_key=True),
            sa.Column("entity", sa.String(40), nullable=False),
            sa.Column("entity_id", sa.Integer, nullable=False),
            sa.Column("data", sa.JSON, nullable=False),
            sa.Column("user_name", sa.String(255), nullable=False, server_default=""),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )
        op.create_index("ix_content_versions_entity", "content_versions", ["entity", "entity_id"])
    if "submission_files" not in tables:
        op.create_table(
            "submission_files",
            sa.Column("id", sa.Integer, primary_key=True),
            sa.Column("submission_id", sa.Integer, sa.ForeignKey("submissions.id", ondelete="CASCADE"), nullable=False),
            sa.Column("file_path", sa.String(100), nullable=False),
            sa.Column("file_name", sa.String(300), nullable=False),
            sa.Column("replaced_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )
        op.create_index("ix_submission_files_submission_id", "submission_files", ["submission_id"])


def downgrade() -> None:
    op.drop_table("submission_files")
    op.drop_table("content_versions")
    op.drop_column("posts", "publish_at")
    op.drop_column("issues", "publish_at")
