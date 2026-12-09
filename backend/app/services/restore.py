"""Khôi phục dữ liệu từ bản sao lưu (phần của backend).

Backend không tự khôi phục: nó ghi tệp yêu cầu vào BACKUP_DIR, container `backup` (deploy/docker/backup/backup.sh) thực hiện.
Các tệp trao đổi trong BACKUP_DIR:
  .restore              backend ghi: dòng 1 = mã yêu cầu (epoch giây), dòng 2 = tên bản sao lưu
  restore-by.json       backend ghi: ai yêu cầu (để ghi nhật ký vào DB sau khi khôi phục)
  restore-status.json   container ghi: {id, state: running|swapping|swapped|failed, file, safety, message, epoch}
  restore-done.json     backend ghi khi đã xử lý xong một yêu cầu: {id, ok, message, restored_at}

Trong lúc sao lưu (container ghi tệp .running) hoặc khôi phục, website ở chế độ bảo trì (xem maintenance()):
mọi request ghi dữ liệu bị từ chối (503) và frontend hiện trang "đang bảo trì".
Sau khi đổi database, backend chạy lại init_db() (migration) rồi ghi nhật ký (xem tick()).
Mọi phiên đăng nhập cấp trước thời điểm đổi database đều hết hiệu lực (xem revoked_before()): id người dùng trong
DB cũ có thể trỏ tới người khác.
"""
import json
import logging
import os
import time

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from ..config import settings

log = logging.getLogger(__name__)

QUEUE_SECONDS = 600       # yêu cầu chưa được nhận sau 10 phút thì bỏ (container backup cũng dùng mốc này)
STUCK_SECONDS = 2 * 3600  # trạng thái không đổi quá 2 giờ: coi như hỏng, mở khóa để quản trị viên xử lý
QUEUED_SHOW_SECONDS = 120  # yêu cầu chờ lâu hơn mức này thì không giữ trang bảo trì nữa
FINISH_TRIES = 5
BUSY_MESSAGE = "Website đang bảo trì để sao lưu hoặc khôi phục dữ liệu. Vui lòng thử lại sau ít phút."
WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}

_tries: dict[str, int] = {}


def _path(name: str) -> str:
    return os.path.join(settings.backup_dir, name)


def _read(name: str) -> dict:
    try:
        with open(_path(name), encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(name: str, text: str) -> None:
    tmp = _path(f".{name.lstrip('.')}.tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.replace(tmp, _path(name))  # container không bao giờ đọc phải tệp đang ghi dở


def _queued() -> str | None:
    """Mã của yêu cầu đang chờ container nhận (None nếu không có hoặc đã quá hạn)."""
    try:
        with open(_path(".restore"), encoding="utf-8") as f:
            rid = f.readline().strip()
        return rid if time.time() - int(rid) <= QUEUE_SECONDS else None
    except (OSError, ValueError):
        return None


def current() -> dict | None:
    """Tình trạng lần khôi phục gần nhất để hiển thị: state = queued | running | finishing | done | failed."""
    by, st, done = _read("restore-by.json"), _read("restore-status.json"), _read("restore-done.json")
    rid = _queued()
    if rid and st.get("id") != rid:
        return {"id": rid, "state": "queued", "file": by.get("file", ""), "safety": "",
                "message": "Đang chờ container sao lưu nhận yêu cầu", "epoch": int(rid)}
    if not st.get("id"):
        return None
    out = {k: st.get(k, "") for k in ("id", "state", "file", "safety", "message")}
    out["epoch"] = st.get("epoch", 0)
    if done.get("id") == st["id"]:
        out["state"] = "done" if done.get("ok") else "failed"
        out["message"] = done.get("message") or out["message"]
    elif out["state"] != "failed":
        if time.time() - out["epoch"] > STUCK_SECONDS:
            out.update(state="failed", message="Khôi phục quá lâu không phản hồi. Kiểm tra log container backup.")
        else:
            out["state"] = "finishing" if out["state"] == "swapped" else "running"
    return out


def _age(name: str) -> float | None:
    """Số giây từ lần ghi tệp gần nhất (None nếu không có tệp)."""
    try:
        return time.time() - os.path.getmtime(_path(name))
    except OSError:
        return None


def maintenance() -> str | None:
    """Website có đang bảo trì không: "restore" (khôi phục), "backup" (sao lưu) hoặc None.

    Tính cả lúc yêu cầu vừa gửi, nhưng chỉ trong QUEUED_SHOW_SECONDS: container backup không chạy thì website
    không bị kẹt ở trang bảo trì.
    """
    cur = current()
    if cur:
        if cur["state"] in ("running", "finishing"):
            return "restore"
        if cur["state"] == "queued" and time.time() - cur["epoch"] <= QUEUED_SHOW_SECONDS:
            return "restore"
    running, asked = _age(".running"), _age(".request")
    if (running is not None and running <= STUCK_SECONDS) or (asked is not None and asked <= QUEUED_SHOW_SECONDS):
        return "backup"
    return None


def last_result() -> str | None:
    """Kết quả lần khôi phục gần nhất: "done", "failed" hoặc None."""
    cur = current()
    return cur["state"] if cur and cur["state"] in ("done", "failed") else None


def busy() -> bool:
    """Đang có một yêu cầu chờ hoặc đang chạy."""
    cur = current()
    return bool(cur) and cur["state"] in ("queued", "running", "finishing")


def request_restore(file: str, user_id: int, email: str) -> str:
    rid = str(int(time.time()))
    prev = _read("restore-status.json").get("id")
    if prev and prev.isdigit() and int(rid) <= int(prev):  # mã luôn tăng, kể cả hai yêu cầu trong cùng một giây
        rid = str(int(prev) + 1)
    _write("restore-by.json", json.dumps({"id": rid, "file": file, "user_id": user_id, "email": email}))
    _write(".restore", f"{rid}\n{file}\n")
    return rid


def revoked_before() -> int:
    """Phiên đăng nhập cấp trước mốc này (epoch giây) không còn dùng được. 0 = chưa từng khôi phục."""
    st = _read("restore-status.json")
    swapped = st.get("epoch", 0) if st.get("state") == "swapped" else 0
    return max(int(swapped or 0), int(_read("restore-done.json").get("restored_at") or 0))


def tick(init_db) -> None:
    """Xử lý kết quả container vừa ghi: chạy migration cho DB vừa khôi phục, ghi nhật ký, mở khóa."""
    from ..db import engine
    from . import audit

    st = _read("restore-status.json")
    rid, state = st.get("id"), st.get("state")
    done = _read("restore-done.json")
    if not rid or state not in ("swapped", "failed") or done.get("id") == rid:
        return
    ok, message = state == "swapped", st.get("message", "")
    if ok:
        try:
            engine.dispose()  # các kết nối cũ trỏ tới database đã bị thay
            init_db()
            message = "Khôi phục thành công"
        except Exception as e:  # noqa: BLE001
            log.exception("Không cập nhật được cấu trúc dữ liệu sau khi khôi phục")
            _tries[rid] = _tries.get(rid, 0) + 1
            if _tries[rid] < FINISH_TRIES:
                return  # thử lại ở lần sau
            ok, message = False, f"Đã nạp dữ liệu nhưng cập nhật cấu trúc lỗi: {e}"[:400]
    by = _read("restore-by.json")
    email = by.get("email", "") if by.get("id") == rid else ""
    summary = f"{st.get('file', '')}: {message}"
    if st.get("safety"):
        summary += f" (hiện trạng trước đó: {st['safety']})"
    # DB sau khôi phục không còn dòng nhật ký của lúc bấm nút, nên ghi lại ở đây
    audit.system_record("restore_done" if ok else "restore_failed", "backups", summary, email, 200 if ok else 500)
    restored_at = st.get("epoch", 0) if state == "swapped" else done.get("restored_at", 0)
    _write("restore-done.json", json.dumps({"id": rid, "ok": ok, "message": message, "restored_at": restored_at}))


class MaintenanceMiddleware(BaseHTTPMiddleware):
    """Đang sao lưu hoặc khôi phục: từ chối mọi thao tác ghi (vẫn đọc được, để trang quản trị theo dõi tiến trình)."""

    async def dispatch(self, request: Request, call_next):
        if request.method in WRITE_METHODS and request.url.path.startswith("/api/") and maintenance():
            return JSONResponse({"detail": BUSY_MESSAGE}, status_code=503)
        return await call_next(request)
