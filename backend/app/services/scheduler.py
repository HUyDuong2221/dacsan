"""Việc chạy nền theo giờ: công bố nội dung đã hẹn giờ và tự nhắc hạn phản biện.

Một luồng trong tiến trình backend (lifespan ở main.py), mỗi CHECK_SECONDS giây kiểm tra một lần. Máy chủ tắt đúng giờ hẹn
thì nội dung được công bố ở lần kiểm tra đầu tiên sau khi bật lại. Đang sao lưu/khôi phục thì chờ lượt sau.
"""
import logging
import threading
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select

from ..db import SessionLocal
from ..models import Issue, Post
from . import audit, mailer, newsletter, restore

log = logging.getLogger(__name__)
CHECK_SECONDS = 30
REMIND_HOURS = range(8, 18)  # giờ Việt Nam: không gửi thư nhắc ban đêm
VN = timezone(timedelta(hours=7))
_last_remind: date | None = None


def publish_due(now: datetime | None = None) -> int:
    """Công bố các số và bài viết đã đến giờ hẹn. Trả số mục vừa công bố."""
    now, done = now or datetime.now(timezone.utc), 0
    with SessionLocal() as db:
        for model, entity in ((Issue, "issues"), (Post, "posts")):
            due = select(model.id).where(model.published.is_(False), model.publish_at.is_not(None), model.publish_at <= now)
            for oid in db.scalars(due).all():
                # khóa dòng rồi kiểm tra lại: người dùng có thể vừa đổi giờ hẹn
                obj = db.scalars(select(model).where(model.id == oid).with_for_update()
                                 .execution_options(populate_existing=True)).first()
                when = obj.publish_at if obj else None
                if when and when.tzinfo is None:
                    when = when.replace(tzinfo=timezone.utc)
                if not obj or obj.published or not when or when > now:
                    db.rollback()
                    continue
                obj.published, obj.publish_at = True, None
                if obj.published_at is None:
                    obj.published_at = now.astimezone(VN).date()
                ids = newsletter.queue_new_issue(db, obj) if isinstance(obj, Issue) and newsletter.needs_notice(obj) else []
                name = audit.display_name(obj)
                db.commit()
                done += 1
                audit.system_record("auto_publish", entity, name + (f" · gửi thư báo tới {len(ids)} người đăng ký" if ids else ""))
                mailer.deliver(ids)
    return done


def remind_due(now: datetime | None = None) -> int:
    """Mỗi ngày một lượt, trong giờ làm việc."""
    global _last_remind
    from ..routers.reviews import auto_remind  # import muộn: routers import services

    local = (now or datetime.now(timezone.utc)).astimezone(VN)
    if local.hour not in REMIND_HOURS or _last_remind == local.date():
        return 0
    with SessionLocal() as db:
        ids = auto_remind(db)
    _last_remind = local.date()
    if ids:
        audit.system_record("auto_remind", "submissions", f"{len(ids)} thư nhắc hạn phản biện")
        mailer.deliver(ids)
    return len(ids)


def watch(stop: threading.Event) -> None:
    while not stop.wait(CHECK_SECONDS):
        if restore.maintenance():
            continue
        for job in (publish_due, remind_due):
            try:
                job()
            except Exception:  # noqa: BLE001 - luồng nền không được chết
                log.exception("Việc chạy nền %s bị lỗi", job.__name__)
