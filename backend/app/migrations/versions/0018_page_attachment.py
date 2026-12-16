"""Tệp đính kèm cho trang nội dung (pages.attachment_url) và trang khung "Thể lệ gửi bài".

Form gửi bài liên kết tới /trang/the-le-gui-bai. Trang được tạo sẵn (đang hiển thị, nội dung chờ cập nhật) để link
không bị 404; ban biên tập điền nội dung hoặc tải tệp Word/PDF lên ở admin "Trang nội dung". Không tạo nếu đã có
trang cùng đường dẫn. Bỏ qua cột đã có (DB mới do create_all tạo theo model hiện tại).

Revision ID: 0018_page_attachment
Revises: 0017_user_sessions
Create Date: 2026-12-16
"""
import sqlalchemy as sa
from alembic import op

revision = "0018_page_attachment"
down_revision = "0017_user_sessions"
branch_labels = None
depends_on = None

SLUG = "the-le-gui-bai"
CONTENT = (
    "<p><em>Ban biên tập đang cập nhật thể lệ gửi bài.</em></p>"
    "<p>Bản thảo gửi trực tuyến tại trang <a href=\"/gui-bai\">Gửi bài</a>.</p>"
)


def upgrade() -> None:
    bind = op.get_bind()
    if "attachment_url" not in {c["name"] for c in sa.inspect(bind).get_columns("pages")}:
        op.add_column("pages", sa.Column("attachment_url", sa.String(500), nullable=True))
    pages = sa.table("pages", sa.column("slug"), sa.column("title"), sa.column("content"), sa.column("sort_order"),
                     sa.column("published"), sa.column("created_at"), sa.column("updated_at"))
    if bind.execute(sa.select(sa.func.count()).select_from(pages).where(pages.c.slug == SLUG)).scalar():
        return
    last = bind.execute(sa.select(sa.func.max(pages.c.sort_order))).scalar() or 0
    bind.execute(pages.insert().values(slug=SLUG, title="Thể lệ gửi bài", content=CONTENT, sort_order=last + 1,
                                       published=True, created_at=sa.func.now(), updated_at=sa.func.now()))


def downgrade() -> None:
    op.drop_column("pages", "attachment_url")
