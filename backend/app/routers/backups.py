"""Sao lưu (quyền "backups.manage").

Container `backup` (thư mục deploy/docker/backup/) tạo bản sao lưu vào volume backups (mount ở BACKUP_DIR):
mỗi bản là một tệp dacsan-YYYYmmdd-HHMMSS.tar.gz gồm db.dump (pg_dump -Fc), media/, private/; trạng thái lần chạy
gần nhất ở status.json. Backend chỉ đọc danh sách, ghi tệp yêu cầu ".request" để container chạy ngay, và cho tải về
bằng link ký ngắn hạn (trình duyệt tải thẳng, không đọc cả tệp vào bộ nhớ). Bản sao lưu chứa toàn bộ dữ liệu
(kể cả mật khẩu đã băm và bản thảo không công khai): mọi lần tạo link tải đều ghi nhật ký.
Khôi phục cũng do container backup làm; backend chỉ xác nhận mật khẩu và gửi yêu cầu (xem services/restore.py).
"""
import json
import os
import re
import unicodedata
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from ..services import audit, restore, scanner
from ..config import settings
from ..models import User
from ..security import require, restore_limiter, verify_password

router = APIRouter(prefix="/backups")
public_router = APIRouter()
NAME_RE = re.compile(r"^dacsan-\d{8}-\d{6}\.tar\.gz$")
LINK_MINUTES = 5
CONFIRM_WORDS = ("KHÔI PHỤC", "KHOI PHUC")
STALE_DAYS = 8  # sao lưu hằng tuần: quá 8 ngày không có bản mới thì cảnh báo


def _dir() -> str:
    return settings.backup_dir


def _status() -> dict | None:
    try:
        with open(os.path.join(_dir(), "status.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _files() -> list[dict]:
    out = []
    try:
        names = os.listdir(_dir())
    except OSError:
        return out
    for n in names:
        if NAME_RE.match(n):
            st = os.stat(os.path.join(_dir(), n))
            out.append({"name": n, "size": st.st_size, "created_at": datetime.fromtimestamp(st.st_mtime, timezone.utc).isoformat()})
    out.sort(key=lambda x: x["name"], reverse=True)
    return out


@public_router.get("/maintenance")
def maintenance_state():
    """Frontend hỏi để hiện trang "đang bảo trì". Không đụng DB (vẫn trả lời được khi đang đổi database)."""
    kind = restore.maintenance()
    return {"active": bool(kind), "kind": kind, "restore": restore.last_result()}


@router.get("", dependencies=[Depends(require("backups.manage"))])
def list_backups():
    files = _files()
    enabled = os.path.isdir(_dir())
    newest = files[0]["created_at"] if files else None
    stale = enabled and (not newest or datetime.now(timezone.utc) - datetime.fromisoformat(newest) > timedelta(days=STALE_DAYS))
    return {
        "enabled": enabled, "status": _status(), "files": files, "stale": stale,
        "requested": os.path.exists(os.path.join(_dir(), ".request")),
        "restore": restore.current() if enabled else None,
        "scanner": {"enabled": scanner.enabled(), "online": scanner.ping() if scanner.enabled() else False,
                    "fail_open": settings.clamav_fail_open},
    }


@router.post("/run", dependencies=[Depends(require("backups.manage"))])
def run_backup(request: Request):
    if not os.path.isdir(_dir()):
        raise HTTPException(409, "Chưa gắn thư mục sao lưu (volume backups) cho backend")
    with open(os.path.join(_dir(), ".request"), "w", encoding="utf-8") as f:
        f.write(datetime.now(timezone.utc).isoformat())
    audit.note(request, "Yêu cầu sao lưu ngay")
    return {"requested": True}


@router.post("/{name}/download-link")
def download_link(name: str, request: Request, user: User = Depends(require("backups.manage"))):
    if not NAME_RE.match(name) or not os.path.isfile(os.path.join(_dir(), name)):
        raise HTTPException(404, "Không tìm thấy bản sao lưu")
    exp = datetime.now(timezone.utc) + timedelta(minutes=LINK_MINUTES)
    tok = jwt.encode({"purpose": "backup", "name": name, "uid": user.id, "exp": exp}, settings.jwt_secret, "HS256")
    audit.note(request, f"Tạo liên kết tải {name}")
    return {"url": f"/api/v1/admin/backups/download?token={tok}", "expires_in": LINK_MINUTES * 60}


class RestoreIn(BaseModel):
    password: str
    confirm: str


@router.post("/{name}/restore")
def request_restore(name: str, body: RestoreIn, request: Request, user: User = Depends(require("backups.manage"))):
    """Yêu cầu đưa toàn bộ dữ liệu về một bản sao lưu. Phải nhập lại mật khẩu và gõ chữ xác nhận."""
    if not NAME_RE.match(name) or not os.path.isfile(os.path.join(_dir(), name)):
        raise HTTPException(404, "Không tìm thấy bản sao lưu")
    typed = " ".join(unicodedata.normalize("NFC", body.confirm).upper().split())
    if typed not in CONFIRM_WORDS:
        raise HTTPException(422, "Hãy gõ đúng chữ KHÔI PHỤC để xác nhận")
    key = str(user.id)
    restore_limiter.check(key)
    if not verify_password(body.password, user.password_hash):  # không trả 401: trang quản trị sẽ đăng xuất
        restore_limiter.record(key)
        audit.record(request, "restore_denied", "backups", name, status=400, user_id=user.id)
        raise HTTPException(400, "Mật khẩu không đúng")
    if restore.busy():
        raise HTTPException(409, "Đang có một lần khôi phục chờ hoặc đang chạy")
    restore.request_restore(name, user.id, user.email)
    audit.note(request, f"Yêu cầu khôi phục dữ liệu từ {name}")
    return {"requested": True}


@router.get("/download")
def download(token: str, request: Request):
    """Tải bản sao lưu bằng liên kết ký (không cần header đăng nhập để trình duyệt tải thẳng)."""
    try:
        data = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(403, "Liên kết tải đã hết hạn hoặc không hợp lệ, hãy tạo lại trong trang quản trị")
    name = data.get("name", "")
    if data.get("purpose") != "backup" or not NAME_RE.match(name):
        raise HTTPException(403, "Liên kết tải không hợp lệ")
    path = os.path.join(_dir(), name)
    if not os.path.isfile(path):
        raise HTTPException(404, "Không tìm thấy bản sao lưu")
    audit.record(request, "download", "backups", name, user_id=data.get("uid"))
    return FileResponse(path, filename=name, media_type="application/gzip")
