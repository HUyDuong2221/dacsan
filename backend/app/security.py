import hashlib
import ipaddress
import secrets
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import delete, or_
from sqlalchemy.orm import Session

from .config import settings
from .db import get_db
from .models import User, UserSession
from .permissions import ALL_PERMISSIONS, SENSITIVE
from .services import restore

bearer = HTTPBearer(auto_error=False)

# ---------- chính sách mật khẩu (mọi chỗ đặt mật khẩu: đổi, đặt lại, tự đăng ký, quản trị viên tạo/sửa người dùng) ----------
PASSWORD_MIN = 8
PASSWORD_RULE = "Mật khẩu cần ít nhất 8 ký tự và có ít nhất 3 trong 4 loại: chữ hoa, chữ thường, chữ số, ký tự đặc biệt"
# mật khẩu đủ 3 loại ký tự nhưng nằm trong các danh sách hay bị dò (so sánh chữ thường)
COMMON_PASSWORDS = {
    "password1", "password1!", "password@1", "password@123", "password123!", "p@ssw0rd", "p@ssword", "p@ssword1", "p@ssw0rd1",
    "passw0rd", "passw0rd!", "admin@123", "admin@1234", "admin123!", "admin123@", "admin@2025", "admin@2026", "abc@123",
    "abc@1234", "abc@12345", "abcd@1234", "abc123!@#", "qwerty@123", "qwerty123!", "qwerty1!", "welcome@123", "welcome1!",
    "123456aa@", "123456a@", "1234567a@", "12345678a@", "123@abc", "matkhau@123", "matkhau123!", "matkhau@1", "dacsan@123",
    "danang@123", "vietnam@123", "iloveyou1!", "changeme1!", "123qwe!@#", "1qaz@wsx", "1qaz!qaz", "zaq1@wsx",
}


def password_problem(pw: str, email: str = "") -> str | None:
    """Lý do mật khẩu không đạt chính sách, hoặc None nếu đạt."""
    if len(pw) < PASSWORD_MIN:
        return f"Mật khẩu phải có ít nhất {PASSWORD_MIN} ký tự"
    if len(pw.encode()) > 72:  # bcrypt chỉ dùng 72 byte đầu
        return "Mật khẩu quá dài (tối đa 72 byte; mỗi chữ có dấu tính 2–3 byte)"
    kinds = (any(c.islower() for c in pw) + any(c.isupper() for c in pw) + any(c.isdigit() for c in pw)
             + any(not c.isalnum() for c in pw))
    if kinds < 3:
        return PASSWORD_RULE
    low = pw.lower()
    local = email.strip().lower().split("@")[0]
    if len(local) >= 4 and local in low:
        return "Mật khẩu không được chứa tên tài khoản (phần trước @ của email)"
    if low in COMMON_PASSWORDS:
        return "Mật khẩu này quá phổ biến, dễ bị dò. Hãy chọn mật khẩu khác"
    return None


def check_password(pw: str, email: str = "") -> None:
    problem = password_problem(pw, email)
    if problem:
        raise HTTPException(422, problem)


def hash_password(p: str) -> str:
    return bcrypt.hashpw(p.encode(), bcrypt.gensalt()).decode()


def verify_password(p: str, h: str) -> bool:
    try:
        return bcrypt.checkpw(p.encode(), h.encode())
    except ValueError:
        return False


def make_token(user: User, sid: str, now: datetime) -> str:
    exp = now + timedelta(hours=settings.jwt_hours)
    return jwt.encode({"sub": str(user.id), "sid": sid, "iat": now, "exp": exp}, settings.jwt_secret, "HS256")


# ---------- phiên đăng nhập phía máy chủ (bảng user_sessions) ----------
SESSION_TOUCH_SECONDS = 60  # last_seen được ghi tối đa mỗi phút một lần, không ghi DB ở mọi request


def _utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt  # SQLite trả datetime không múi giờ (UTC)


def _idle() -> timedelta:
    return timedelta(minutes=max(1, settings.session_idle_minutes))


def purge_sessions(db: Session, now: datetime) -> None:
    """Xóa phiên đã hết hạn (không hoạt động quá lâu, hoặc quá thời hạn tối đa jwt_hours)."""
    db.execute(delete(UserSession).where(or_(UserSession.last_seen < now - _idle(),
                                             UserSession.created_at < now - timedelta(hours=settings.jwt_hours)))
               .execution_options(synchronize_session=False))  # không so datetime trong Python (SQLite trả không múi giờ)


def start_session(db: Session, user: User, request: Request, weak_password: bool = False) -> str:
    """Tạo phiên mới cho người dùng vừa đăng nhập đúng; trả token (JWT mang id phiên)."""
    now = datetime.now(timezone.utc)
    purge_sessions(db, now)
    sid = secrets.token_urlsafe(24)
    db.add(UserSession(id=sid, user_id=user.id, created_at=now, last_seen=now, ip=client_ip(request),
                       user_agent=(request.headers.get("user-agent") or "")[:300], weak_password=weak_password))
    db.commit()
    return make_token(user, sid, now)


def end_sessions(db: Session, user_id: int, keep: str | None = None) -> int:
    """Thu hồi mọi phiên của một người dùng (trừ phiên `keep`). Người gọi tự commit. Trả số phiên đã thu hồi."""
    q = delete(UserSession).where(UserSession.user_id == user_id)
    if keep:
        q = q.where(UserSession.id != keep)
    return db.execute(q).rowcount or 0


def token_session_id(request: Request) -> str | None:
    """Id phiên trong token của request (kể cả token đã hết hạn), để đăng xuất xóa đúng phiên."""
    token, _ = request_token(request)
    if not token:
        return None
    try:
        data = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"], options={"verify_exp": False})
    except jwt.PyJWTError:
        return None
    sid = data.get("sid")
    return sid if isinstance(sid, str) and sid else None


PREVIEW_HOURS = 2
RESET_MINUTES = 60


def _pw_fingerprint(user: User) -> str:
    # đổi mật khẩu là đổi dấu vân tay, nên link đặt lại mật khẩu chỉ dùng được một lần
    return hashlib.sha256(user.password_hash.encode()).hexdigest()[:16]


def make_reset_token(user: User) -> str:
    exp = datetime.now(timezone.utc) + timedelta(minutes=RESET_MINUTES)
    return jwt.encode({"purpose": "reset", "uid": user.id, "ph": _pw_fingerprint(user), "exp": exp}, settings.jwt_secret, "HS256")


def reset_token_user(token: str, db: Session) -> User | None:
    try:
        data = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError:
        return None
    if data.get("purpose") != "reset":
        return None
    user = db.get(User, data.get("uid") or 0)
    if not user or not user.is_active or user.pending or data.get("ph") != _pw_fingerprint(user):
        return None
    return user



def make_preview_token(issue_id: int) -> str:
    """Token xem trước một số CHƯA công bố (không cần đăng nhập khi mở liên kết, hết hạn sau PREVIEW_HOURS giờ)."""
    exp = datetime.now(timezone.utc) + timedelta(hours=PREVIEW_HOURS)
    return jwt.encode({"purpose": "preview", "issue": issue_id, "exp": exp}, settings.jwt_secret, "HS256")


def preview_issue_id(token: str | None) -> int | None:
    if not token:
        return None
    try:
        data = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError:
        return None
    return data.get("issue") if data.get("purpose") == "preview" else None


SESSION_COOKIE = "dacsan_session"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
CSRF_HEADER = "x-requested-with"  # trình duyệt không cho trang khác gửi header tùy biến này khi chưa được CORS cho phép


def set_session_cookie(response: Response, token: str) -> None:
    """Phiên đăng nhập nằm trong cookie HttpOnly: JavaScript (kể cả mã XSS) không đọc được token.
    Secure khi SITE_URL là https; SameSite=Strict + header X-Requested-With chặn CSRF."""
    response.set_cookie(SESSION_COOKIE, token, max_age=settings.jwt_hours * 3600, path="/api", httponly=True,
                        secure=settings.site_url.lower().startswith("https://"), samesite="strict")


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(SESSION_COOKIE, path="/api")


def request_token(request: Request) -> tuple[str | None, bool]:
    """(token, từ cookie?). Header Authorization (dùng cho script/Swagger) được ưu tiên hơn cookie."""
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer ") and auth[7:].strip():
        return auth[7:].strip(), False
    cookie = request.cookies.get(SESSION_COOKIE)
    return (cookie, True) if cookie else (None, False)


def current_user(
    request: Request, cred: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)
) -> User:
    """Người dùng đăng nhập hợp lệ. Vai trò và trạng thái được đọc lại từ DB ở mỗi request nên có hiệu lực ngay."""
    token, from_cookie = request_token(request)
    if not token:
        raise HTTPException(401, "Chưa đăng nhập")
    if from_cookie and request.method not in SAFE_METHODS and not request.headers.get(CSRF_HEADER):
        raise HTTPException(403, "Thiếu header chống CSRF")
    try:
        data = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(401, "Phiên đăng nhập không hợp lệ")
    if data.get("purpose") or not str(data.get("sub", "")).isdigit():  # token xem trước... không phải phiên đăng nhập
        raise HTTPException(401, "Phiên đăng nhập không hợp lệ")
    if int(data.get("iat") or 0) < restore.revoked_before():  # id người dùng có thể đã đổi sau khi khôi phục
        raise HTTPException(401, "Dữ liệu vừa được khôi phục, vui lòng đăng nhập lại")
    sid = data.get("sid")
    if not isinstance(sid, str) or not sid:  # token cấp trước khi có bảng phiên
        raise HTTPException(401, "Phiên đăng nhập không hợp lệ, vui lòng đăng nhập lại")
    user = db.get(User, int(data["sub"]))
    if not user or not user.is_active:
        raise HTTPException(401, "Tài khoản không tồn tại hoặc đã bị khóa")
    sess = db.get(UserSession, sid)
    if not sess or sess.user_id != user.id:  # đã đăng xuất, đổi mật khẩu hoặc bị đăng xuất từ thiết bị khác
        raise HTTPException(401, "Phiên đăng nhập đã kết thúc, vui lòng đăng nhập lại")
    now = datetime.now(timezone.utc)
    idle = now - _utc(sess.last_seen)
    if idle > _idle():
        db.delete(sess)
        db.commit()
        raise HTTPException(401, "Phiên đăng nhập đã hết hạn do lâu không thao tác, vui lòng đăng nhập lại")
    if idle.total_seconds() >= SESSION_TOUCH_SECONDS:
        sess.last_seen = now
        db.commit()
    request.state.session = sess
    return user


TOTP_REQUIRED = {"message": "Tài khoản có quyền quản trị nhạy cảm phải bật xác thực hai lớp trước khi dùng chức năng này "
                          "(Tài khoản của tôi › Xác thực hai lớp)", "totp_required": True}


def needs_totp(user: User) -> bool:
    """Bắt buộc bật xác thực hai lớp: vai trò có ít nhất một quyền nhạy cảm (chi phối tài khoản hoặc toàn bộ dữ liệu)."""
    return settings.require_2fa and bool(user.role.permission_set & SENSITIVE)


def require(*permissions: str):
    """Cần ít nhất một trong các quyền (khóa trong app/permissions.py). Vai trò và quyền đọc lại từ DB mỗi request.

    Tài khoản bắt buộc 2FA (needs_totp) mà chưa bật thì mọi chức năng đều bị chặn, chỉ còn các endpoint tự phục vụ ở
    routers/accounts.py (dùng thẳng current_user): xem/sửa thông tin, đổi mật khẩu, cài 2FA, phiên đăng nhập."""
    unknown = set(permissions) - set(ALL_PERMISSIONS)
    if unknown or not permissions:  # sai khóa quyền là lỗi lập trình, phát hiện ngay khi khởi động
        raise ValueError(f"Khóa quyền không hợp lệ: {', '.join(sorted(unknown)) or '(trống)'}")

    def dep(user: User = Depends(current_user)) -> User:
        if not user.totp_enabled and needs_totp(user):
            raise HTTPException(403, TOTP_REQUIRED)
        if not user.can(*permissions):
            raise HTTPException(403, "Bạn không có quyền thực hiện thao tác này")
        return user

    return dep


class Limiter:
    """Giới hạn số lần theo khóa (IP) trong một cửa sổ thời gian. Bộ nhớ tiến trình, đủ cho 1 instance."""

    def __init__(self, limit: int, window: int, message: str):
        self.limit, self.window, self.message = limit, window, message
        self.hits: dict[str, list[float]] = defaultdict(list)

    def check(self, key: str) -> None:
        now = time.time()
        self.hits[key] = [t for t in self.hits[key] if now - t < self.window]
        if len(self.hits[key]) >= self.limit:
            raise HTTPException(429, self.message)

    def record(self, key: str) -> None:
        self.hits[key].append(time.time())

    def reset(self) -> None:
        self.hits.clear()


login_limiter = Limiter(8, 900, "Đăng nhập sai quá nhiều lần, thử lại sau ít phút")
# theo từng tài khoản (email): chặn dò mật khẩu kể cả khi kẻ tấn công đổi IP
account_limiter = Limiter(20, 900, "Tài khoản này bị tạm khóa đăng nhập do sai mật khẩu nhiều lần, thử lại sau 15 phút")
submit_limiter = Limiter(5, 3600, "Bạn gửi bài quá nhiều lần, vui lòng thử lại sau")
track_limiter = Limiter(20, 900, "Tra cứu quá nhiều lần, vui lòng thử lại sau")
forgot_limiter = Limiter(5, 3600, "Bạn đã yêu cầu đặt lại mật khẩu nhiều lần, vui lòng thử lại sau")
register_limiter = Limiter(5, 3600, "Bạn đã đăng ký nhiều lần, vui lòng thử lại sau")
subscribe_limiter = Limiter(10, 3600, "Bạn đã đăng ký nhận tin nhiều lần, vui lòng thử lại sau")
search_limiter = Limiter(max(1, settings.search_rate_limit), 60, "Bạn tìm kiếm quá nhiều lần, vui lòng thử lại sau ít phút")
chat_limiter = Limiter(max(1, settings.chat_rate_limit), 300, "Bạn hỏi quá nhiều lần, vui lòng thử lại sau ít phút")
restore_limiter = Limiter(5, 900, "Nhập sai mật khẩu quá nhiều lần, thử lại sau 15 phút")  # xác nhận khôi phục dữ liệu
# theo tài khoản, chung cho mọi chỗ tải tệp lên trong trang quản trị (UPLOAD_LIMIT lần / 15 phút)
upload_limiter = Limiter(max(1, settings.upload_limit), 900,
                         "Bạn đã tải lên quá nhiều tệp trong 15 phút, vui lòng chờ ít phút rồi thử lại")


def count_upload(user: User) -> None:
    """Gọi ở đầu mỗi endpoint nhận tệp của trang quản trị: quá giới hạn thì trả 429, không nhận tệp."""
    key = f"user:{user.id}"
    upload_limiter.check(key)
    upload_limiter.record(key)


def _internal(host: str) -> bool:
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    return ip.is_private or ip.is_loopback


def client_ip(request: Request) -> str:
    """IP thật của người dùng.

    Trình duyệt gọi backend qua rewrite của Next.js (và có thể thêm nginx phía trước), nên request.client.host là IP
    của container frontend, chung cho mọi người. IP thật nằm trong X-Forwarded-For. Chỉ tin header này khi request
    đến từ địa chỉ nội bộ, và lấy phần tử thứ `forwarded_hops` tính từ phải: phần bên trái do client tự gửi được,
    phần bên phải do proxy tin cậy ghi vào.
    """
    host = request.client.host if request.client else "?"
    hops = settings.forwarded_hops
    xff = request.headers.get("x-forwarded-for", "")
    if hops > 0 and xff and _internal(host):
        parts = [p.strip() for p in xff.split(",") if p.strip()]
        if len(parts) >= hops:
            return parts[-hops][:64]
    return host


def check_login_allowed(request: Request, email: str = "") -> str:
    ip = client_ip(request)
    login_limiter.check(ip)
    if email:
        account_limiter.check(email)
    return ip


def record_fail(ip: str, email: str = "") -> None:
    login_limiter.record(ip)
    if email:
        account_limiter.record(email)


def reset_fails() -> None:
    for lim in (login_limiter, account_limiter, submit_limiter, track_limiter, forgot_limiter, register_limiter, subscribe_limiter,
                restore_limiter, search_limiter, chat_limiter):
        lim.reset()
