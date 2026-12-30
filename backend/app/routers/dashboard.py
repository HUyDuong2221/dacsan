"""Trang "Việc cần làm" của quản trị: gom những việc đang chờ, theo quyền của người xem. Chỉ đọc."""
from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from ..db import get_db
from ..models import SUBMISSION_STATUSES, EmailOutbox, Issue, Post, Submission, TocEntry, User
from ..permissions import ALL_PERMISSIONS
from ..security import require
from ..services import mailer
from .crud import iso
from .submissions import review_summary

router = APIRouter()


def _count(db: Session, model, *where) -> int:
    return db.scalar(select(func.count()).select_from(model).where(*where)) or 0


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db), user: User = Depends(require(*ALL_PERMISSIONS))):
    """tasks: việc cần xử lý (bỏ mục bằng 0); tab + filter là chỗ mở trong trang quản trị. pipeline: số bài theo trạng thái."""
    tasks: list[dict] = []

    def add(key: str, label: str, count: int, tab: str, flt: str = "", urgent: bool = False) -> None:
        if count:
            tasks.append({"key": key, "label": label, "count": count, "tab": tab, "filter": flt, "urgent": urgent})

    pipeline = None
    if user.can("submissions.view"):
        subs = db.scalars(select(Submission).options(selectinload(Submission.reviews))).all()
        by = {k: sum(s.status == k for s in subs) for k in SUBMISSION_STATUSES}
        open_ = [review_summary(s) for s in subs if s.status not in ("accepted", "rejected")]
        add("sub_overdue", "Bài có phản biện quá hạn", sum(r["overdue"] > 0 for r in open_), "submissions", "overdue", True)
        add("sub_new", "Bài gửi mới chưa xử lý", by["new"], "submissions", "new", True)
        add("sub_ready", "Đủ đánh giá, chờ quyết định", sum(r["ready"] for r in open_), "submissions", "ready")
        add("sub_reviewing", "Bài đang xét duyệt", by["reviewing"], "submissions", "reviewing")
        add("sub_toc", "Đã nhận đăng, chưa đưa vào mục lục",
            sum(s.status == "accepted" and s.toc_entry_id is None for s in subs), "submissions", "no_toc")
        pipeline = [{"status": k, "label": v, "count": by[k]} for k, v in SUBMISSION_STATUSES.items()]
    if user.can("users.manage"):
        add("users_pending", "Tài khoản chờ duyệt", _count(db, User, User.pending.is_(True)), "users")
    if user.can("outbox.manage"):
        add("mail_failed", "Thư gửi lỗi", _count(db, EmailOutbox, EmailOutbox.status == "failed"), "outbox", "", True)

    drafts, scheduled = [], []
    for model, tab, perms in ((Issue, "issues", ("issues.manage", "toc.edit")), (Post, "posts", ("posts.manage",))):
        if not user.can(*perms):
            continue
        for o in db.scalars(select(model).where(model.published.is_(False)).order_by(model.updated_at.desc()).limit(20)):
            item = {"tab": tab, "id": o.id, "title": o.label if tab == "issues" else o.title, "updated_at": iso(o.updated_at),
                    "publish_at": iso(o.publish_at) if o.publish_at else None}
            if tab == "issues":
                item["entries"] = _count(db, TocEntry, TocEntry.issue_id == o.id)
                item["missing"] = [n for n, v in (("ảnh bìa", o.cover_url), ("tệp PDF", o.pdf_url), ("mục lục", item["entries"])) if not v]
            (scheduled if o.publish_at else drafts).append(item)
    scheduled.sort(key=lambda x: x["publish_at"])
    return {"tasks": tasks, "pipeline": pipeline, "drafts": drafts, "scheduled": scheduled,
            "mail_ready": mailer.configured(db)}
