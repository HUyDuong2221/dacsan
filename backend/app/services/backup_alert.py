"""Cảnh báo qua email khi sao lưu lỗi hoặc quá hạn.

Container backup ghi kết quả lần chạy gần nhất vào BACKUP_DIR/status.json. Luồng nền ở đây đọc tệp đó và gửi thư tới
BACKUP_ALERT_EMAILS khi lần chạy gần nhất lỗi, hoặc đã quá STALE_DAYS ngày không có kết quả mới (container dừng).
Để trống BACKUP_ALERT_EMAILS thì không gửi gì. Mỗi sự cố chỉ báo một lần (ghi ở BACKUP_DIR/alert-sent.json).
"""
import json
import logging
import os
import threading
from datetime import datetime, timedelta, timezone

from ..config import settings
from ..db import SessionLocal
from . import mailer

log = logging.getLogger(__name__)
STALE_DAYS = 8          # lịch hằng tuần: quá 8 ngày không có lượt chạy là bất thường
CHECK_SECONDS = 600


def _read(name: str) -> dict:
    try:
        with open(os.path.join(settings.backup_dir, name), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _problem(status: dict, now: datetime) -> tuple[str, str] | None:
    """(khóa chống gửi lặp, mô tả) hoặc None nếu không có gì phải báo."""
    try:
        when = datetime.strptime(status["time"], "%Y-%m-%dT%H:%M:%S%z")
    except (KeyError, ValueError):
        return None  # chưa chạy lần nào (máy mới) hoặc không dùng container backup
    if not status.get("ok"):
        return f"loi:{status['time']}", f"Lần sao lưu lúc {status['time']} bị lỗi: {status.get('message', '')}"
    if now - when > timedelta(days=STALE_DAYS):
        return f"qua-han:{status['time']}", f"Đã quá {STALE_DAYS} ngày không có lượt sao lưu nào (lần cuối {status['time']})."
    return None


def check(now: datetime | None = None) -> bool:
    """Gửi cảnh báo nếu cần. Trả True nếu vừa tạo thư."""
    to = [a.strip() for a in settings.backup_alert_emails.split(",") if a.strip()]
    if not to:
        return False
    problem = _problem(_read("status.json"), now or datetime.now(timezone.utc))
    if not problem or _read("alert-sent.json").get("key") == problem[0]:
        return False
    with SessionLocal() as db:
        text, page = mailer.render(db, "Sao lưu dữ liệu có sự cố", [
            problem[1], "Hãy kiểm tra container backup và tạo một bản sao lưu mới.",
        ], ("Mở trang quản trị", mailer.site_url("/admin")))
        ids = [mailer.queue(db, a, "Cảnh báo: sao lưu Đặc san có sự cố", text, "backup_alert", page).id for a in to]
        db.commit()
    try:
        with open(os.path.join(settings.backup_dir, "alert-sent.json"), "w", encoding="utf-8") as f:
            json.dump({"key": problem[0]}, f)
    except OSError as e:
        log.warning("Không ghi được alert-sent.json: %s", e)
    log.error("Sao lưu có sự cố: %s", problem[1])
    mailer.deliver(ids)
    return True


def watch(stop: threading.Event) -> None:
    while not stop.wait(CHECK_SECONDS):
        try:
            check()
        except Exception:
            log.exception("Kiểm tra trạng thái sao lưu bị lỗi")
