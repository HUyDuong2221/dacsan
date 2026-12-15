"""Tài khoản (/auth): đăng nhập, thông tin phiên, đổi mật khẩu, xác thực hai lớp (TOTP); và các thao tác không cần đăng nhập:
quên mật khẩu, đặt lại mật khẩu, tự đăng ký (chờ quản trị viên duyệt).

Các phản hồi không cho biết một email có tài khoản hay không (chống dò tài khoản).
"""
import re
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response
from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..config import settings
from ..services import audit, mailer, totp
from ..db import get_db
from ..models import User, UserSession
from ..permissions import ALL_PERMISSIONS, DEFAULT_ROLE
from ..security import (RESET_MINUTES, check_login_allowed, check_password, clear_session_cookie, client_ip, current_user, end_sessions,
                        forgot_limiter, hash_password, make_reset_token, needs_totp, password_problem, purge_sessions, record_fail,
                        register_limiter, reset_token_user, set_session_cookie, start_session, token_session_id, verify_password)
from ..services.roles import role_by_code
from .users import EMAIL_RE

router = APIRouter(prefix="/auth")
GENERIC_FORGOT = "Nếu email này có tài khoản đang hoạt động, hệ thống đã gửi hướng dẫn đặt lại mật khẩu. Vui lòng kiểm tra hộp thư (cả mục Thư rác)."


# ---------- đăng nhập ----------
class LoginIn(BaseModel):
    email: str
    password: str
    otp: str = ""  # mã xác thực hai lớp (6 số từ ứng dụng, hoặc mã dự phòng) khi tài khoản đã bật 2FA


MFA_REQUIRED = {"message": "Nhập mã xác thực hai lớp từ ứng dụng trên điện thoại", "mfa_required": True}


@router.post("/login")
def login(body: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    email = body.email.strip().lower()[:255]
    ip = check_login_allowed(request, email)
    user = db.scalars(select(User).where(User.email == email)).first()
    audit.note(request, email=body.email.strip().lower()[:255], user_id=user.id if user else None)
    if not user or not verify_password(body.password, user.password_hash):
        record_fail(ip, email)
        audit.note(request, "Sai email hoặc mật khẩu")
        raise HTTPException(401, "Sai email hoặc mật khẩu")
    if user.pending:
        audit.note(request, "Tài khoản đang chờ duyệt")
        raise HTTPException(401, "Tài khoản đang chờ quản trị viên duyệt. Bạn sẽ nhận email khi được duyệt.")
    if not user.is_active:
        audit.note(request, "Tài khoản đã bị khóa")
        raise HTTPException(401, "Tài khoản đã bị khóa, hãy liên hệ quản trị viên")
    if user.totp_enabled:
        # mật khẩu đúng nhưng chưa có mã: trang đăng nhập hiện ô nhập mã rồi gửi lại cả mật khẩu lẫn mã
        if not body.otp.strip():
            audit.note(request, "Mật khẩu đúng, chờ mã xác thực hai lớp")
            raise HTTPException(401, MFA_REQUIRED)
        if not totp.verify(user, body.otp):
            record_fail(ip, email)
            audit.note(request, "Sai mã xác thực hai lớp")
            raise HTTPException(401, {**MFA_REQUIRED, "message": "Mã xác thực không đúng hoặc đã dùng"})
        db.commit()  # lưu bước thời gian đã dùng / mã dự phòng đã dùng
    # mật khẩu cũ chưa đạt chính sách hiện hành: vẫn cho vào, trang quản trị nhắc đổi (me.weak_password)
    token = start_session(db, user, request, weak_password=password_problem(body.password, user.email) is not None)
    set_session_cookie(response, token)
    # token vẫn trả về trong body cho script gọi API (Authorization: Bearer); trang quản trị chỉ dùng cookie
    return {"token": token, "email": user.email, "full_name": user.full_name, **role_info(user)}


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    """Thu hồi phiên ở máy chủ (token không dùng lại được, kể cả khi đã bị sao chép) rồi xóa cookie."""
    sid = token_session_id(request)
    if sid:
        db.execute(delete(UserSession).where(UserSession.id == sid))
        db.commit()
    clear_session_cookie(response)
    return {"ok": True}


def _session_id(request: Request) -> str | None:
    sess = getattr(request.state, "session", None)  # current_user đặt
    return sess.id if sess else None


@router.get("/sessions")
def sessions(request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Các phiên đang đăng nhập của chính mình (không trả id phiên)."""
    purge_sessions(db, datetime.now(timezone.utc))
    db.commit()
    cur = _session_id(request)
    rows = db.scalars(select(UserSession).where(UserSession.user_id == user.id).order_by(UserSession.last_seen.desc()))
    out = [{"current": r.id == cur, "created_at": _iso(r.created_at), "last_seen": _iso(r.last_seen), "ip": r.ip,
            "user_agent": r.user_agent} for r in rows]
    return sorted(out, key=lambda r: not r["current"])  # phiên đang dùng lên đầu, còn lại mới hoạt động trước


def _iso(d: datetime) -> str:
    return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).isoformat()


@router.post("/logout-others")
def logout_others(request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Đăng xuất mọi thiết bị khác (ví dụ khi mất máy hoặc quên đăng xuất ở máy dùng chung)."""
    n = end_sessions(db, user.id, keep=_session_id(request))
    audit.note(request, f"Đăng xuất {n} phiên khác của {user.email}")
    db.commit()
    return {"ended": n}


def role_info(user: User) -> dict:
    """Mã, tên vai trò và quyền thực tế; trang quản trị dựa vào permissions để hiện menu và nút."""
    have = user.role.permission_set
    return {"role": user.role.code, "role_name": user.role.name, "permissions": [p for p in ALL_PERMISSIONS if p in have]}


def profile_dict(user: User) -> dict:
    return {"email": user.email, **role_info(user), "full_name": user.full_name, "phone": user.phone or "",
            "position": user.position or "", "created_at": user.created_at.isoformat() if user.created_at else None,
            "totp_enabled": bool(user.totp_enabled), "totp_required": needs_totp(user),
            "totp_backup_left": totp.backup_left(user.totp_backup) if user.totp_enabled else 0}


# ---------- xác thực hai lớp (TOTP) ----------
class TotpSetupIn(BaseModel):
    password: str


class TotpCodeIn(BaseModel):
    code: str


class TotpConfirmIn(BaseModel):
    password: str
    code: str


def _recheck_password(request: Request, user: User, password: str) -> str:
    """Thao tác nhạy cảm với 2FA phải nhập lại mật khẩu (phiên bị lấy cắp không tự tắt được 2FA). Chung bộ đếm sai với đăng nhập."""
    ip = check_login_allowed(request, user.email)
    if not verify_password(password, user.password_hash):
        record_fail(ip, user.email)
        audit.note(request, "Sai mật khẩu")
        raise HTTPException(400, "Mật khẩu không đúng")
    return ip


@router.post("/totp-setup")
def totp_setup(body: TotpSetupIn, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Bước 1: tạo khóa bí mật mới (chưa bật), trả mã QR để quét bằng ứng dụng xác thực."""
    if user.totp_enabled:
        raise HTTPException(409, "Xác thực hai lớp đã được bật")
    _recheck_password(request, user, body.password)
    secret = totp.new_secret()
    user.totp_secret = totp.encrypt(secret)
    user.totp_last_step = None
    audit.note(request, f"Bắt đầu cài xác thực hai lớp cho {user.email}")
    db.commit()
    uri = totp.otpauth_uri(secret, user.email)
    return {"secret": secret, "uri": uri, "qr_svg": totp.qr_svg(uri)}


@router.post("/totp-enable")
def totp_enable(body: TotpCodeIn, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Bước 2: nhập mã từ ứng dụng để xác nhận đã quét đúng; bật 2FA và trả mã dự phòng (chỉ hiện một lần)."""
    if user.totp_enabled:
        raise HTTPException(409, "Xác thực hai lớp đã được bật")
    secret = totp.decrypt(user.totp_secret)
    if not secret:
        raise HTTPException(400, "Hãy bắt đầu lại bước cài đặt")
    step = totp.match_step(secret, body.code)
    if step is None:
        raise HTTPException(400, "Mã không đúng. Kiểm tra giờ trên điện thoại và nhập mã mới nhất")
    codes, stored = totp.new_backup_codes()
    user.totp_enabled, user.totp_last_step, user.totp_backup = True, step, stored
    end_sessions(db, user.id, keep=_session_id(request))  # phiên khác chỉ qua một lớp mật khẩu
    audit.note(request, f"Bật xác thực hai lớp cho {user.email}")
    db.commit()
    return {"backup_codes": codes}


@router.post("/totp-disable")
def totp_disable(body: TotpConfirmIn, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not user.totp_enabled:
        raise HTTPException(409, "Xác thực hai lớp chưa bật")
    if needs_totp(user):
        raise HTTPException(409, "Tài khoản có quyền quản trị nhạy cảm bắt buộc dùng xác thực hai lớp, không tắt được")
    ip = _recheck_password(request, user, body.password)
    if not totp.verify(user, body.code):
        record_fail(ip, user.email)
        raise HTTPException(400, "Mã xác thực không đúng hoặc đã dùng")
    totp.disable(user)
    audit.note(request, f"Tắt xác thực hai lớp cho {user.email}")
    db.commit()
    return {"ok": True}


@router.post("/totp-backup")
def totp_backup(body: TotpConfirmIn, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Tạo bộ mã dự phòng mới (bộ cũ hết hiệu lực)."""
    if not user.totp_enabled:
        raise HTTPException(409, "Xác thực hai lớp chưa bật")
    ip = _recheck_password(request, user, body.password)
    if not totp.verify(user, body.code):
        record_fail(ip, user.email)
        raise HTTPException(400, "Mã xác thực không đúng hoặc đã dùng")
    codes, user.totp_backup = totp.new_backup_codes()
    audit.note(request, f"Tạo lại mã dự phòng xác thực hai lớp cho {user.email}")
    db.commit()
    return {"backup_codes": codes}


@router.get("/me")
def me(request: Request, user: User = Depends(current_user)):
    # idle_minutes: trang quản trị dựa vào đây để giữ phiên khi người dùng còn thao tác (gõ bài chưa lưu...)
    sess = getattr(request.state, "session", None)
    return {**profile_dict(user), "idle_minutes": settings.session_idle_minutes, "weak_password": bool(sess and sess.weak_password)}


class ProfileIn(BaseModel):
    full_name: str
    phone: str = ""
    position: str = ""


@router.put("/me")
def update_me(body: ProfileIn, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    name = body.full_name.strip()
    phone = body.phone.strip()
    if not name:
        raise HTTPException(422, "Họ tên không được để trống")
    if phone and not re.fullmatch(r"[0-9+\-\s().]{8,20}", phone):
        raise HTTPException(422, "Số điện thoại không hợp lệ")
    user.full_name = name[:200]
    user.phone = phone
    user.position = body.position.strip()[:200]
    audit.note(request, f"Cập nhật hồ sơ {user.email}", user_id=user.id, email=user.email)
    db.commit()
    return profile_dict(user)


class ChangePasswordIn(BaseModel):
    old_password: str
    new_password: str


@router.post("/change-password")
def change_password(body: ChangePasswordIn, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not verify_password(body.old_password, user.password_hash):
        raise HTTPException(422, "Mật khẩu hiện tại không đúng")
    check_password(body.new_password, user.email)
    if verify_password(body.new_password, user.password_hash):
        raise HTTPException(422, "Mật khẩu mới phải khác mật khẩu hiện tại")
    user.password_hash = hash_password(body.new_password)
    end_sessions(db, user.id, keep=_session_id(request))  # thiết bị khác phải đăng nhập bằng mật khẩu mới
    if getattr(request.state, "session", None):
        request.state.session.weak_password = False
    audit.note(request, f"Đổi mật khẩu tài khoản {user.email}", user_id=user.id, email=user.email)
    db.commit()
    return {"ok": True}


# ---------- quên mật khẩu / tự đăng ký ----------
class ForgotIn(BaseModel):
    email: str


@router.post("/forgot-password")
def forgot_password(body: ForgotIn, request: Request, bg: BackgroundTasks, db: Session = Depends(get_db)):
    ip = client_ip(request)
    forgot_limiter.check(ip)
    forgot_limiter.record(ip)
    email = body.email.strip().lower()[:255]
    audit.note(request, email, email=email)
    user = db.scalars(select(User).where(User.email == email)).first() if EMAIL_RE.match(email) else None
    if user and user.is_active and not user.pending:
        link = mailer.site_url(f"/admin/dat-lai-mat-khau?token={make_reset_token(user)}")
        text, page = mailer.render(db, "Đặt lại mật khẩu", [
            f"Chào {user.full_name or user.email},",
            "Có yêu cầu đặt lại mật khẩu cho tài khoản quản trị Đặc san của bạn. Bấm nút dưới đây để đặt mật khẩu mới.",
            f"Liên kết có hiệu lực trong {RESET_MINUTES} phút và chỉ dùng được một lần.",
        ], ("Đặt mật khẩu mới", link), "Nếu bạn không yêu cầu, hãy bỏ qua email này; mật khẩu hiện tại vẫn giữ nguyên.")
        row = mailer.queue(db, user.email, "Đặt lại mật khẩu tài khoản Đặc san KH&PT", text, "reset_password", page)
        db.commit()
        bg.add_task(mailer.deliver, [row.id])
    return {"message": GENERIC_FORGOT}


class ResetIn(BaseModel):
    token: str
    password: str


@router.post("/reset-password")
def reset_password(body: ResetIn, request: Request, db: Session = Depends(get_db)):
    user = reset_token_user(body.token, db)
    if not user:
        raise HTTPException(400, "Liên kết đặt lại mật khẩu không hợp lệ, đã hết hạn hoặc đã được dùng. Hãy yêu cầu lại.")
    check_password(body.password, user.email)
    user.password_hash = hash_password(body.password)
    end_sessions(db, user.id)  # có thể đặt lại vì nghi bị lộ mật khẩu: thu hồi mọi phiên
    audit.note(request, user.email, user_id=user.id, email=user.email)
    db.commit()
    return {"message": "Đã đặt mật khẩu mới. Bạn có thể đăng nhập."}


class RegisterIn(BaseModel):
    email: str
    full_name: str
    password: str
    note: str = ""  # đơn vị công tác / lý do, gửi kèm thư báo cho quản trị viên
    website: str = ""  # ô bẫy cho bot


@router.post("/register", status_code=201)
def register(body: RegisterIn, request: Request, bg: BackgroundTasks, db: Session = Depends(get_db)):
    if not settings.allow_register:
        raise HTTPException(404, "Chức năng tự đăng ký tài khoản đang tắt")
    ip = client_ip(request)
    register_limiter.check(ip)
    ok = {"message": "Đã gửi yêu cầu. Tài khoản sẽ dùng được sau khi quản trị viên duyệt; bạn sẽ nhận email khi được duyệt."}
    if body.website.strip():
        return ok
    email, name, note = body.email.strip().lower(), " ".join(body.full_name.split()), body.note.strip()[:500]
    if not EMAIL_RE.match(email) or len(email) > 255:
        raise HTTPException(422, "Email không hợp lệ")
    if not 2 <= len(name) <= 200:
        raise HTTPException(422, "Vui lòng nhập họ tên")
    check_password(body.password, email)
    register_limiter.record(ip)
    audit.note(request, f"{email} ({name}){': ' + note if note else ''}", email=email)
    if db.scalars(select(User).where(User.email == email)).first():
        return ok  # không tiết lộ email đã có tài khoản
    role = role_by_code(db, DEFAULT_ROLE)
    u = User(email=email, full_name=name, role=role, is_active=False, pending=True, password_hash=hash_password(body.password))
    db.add(u)
    db.flush()
    # báo cho những người duyệt được tài khoản (quản trị viên và vai trò có quyền Quản lý người dùng)
    admins = [a for a in db.scalars(select(User).where(User.is_active.is_(True))) if a.can("users.manage")]
    text, page = mailer.render(db, "Có tài khoản mới chờ duyệt", [
        f"{name} ({email}) vừa đăng ký tài khoản trên trang quản trị Đặc san (vai trò mặc định: {role.name}).",
        *([f"Ghi chú của người đăng ký: {note}"] if note else []),
        "Vào mục Người dùng, kiểm tra thông tin rồi đánh dấu “Đang hoạt động” để duyệt (có thể đổi vai trò), hoặc xóa nếu không hợp lệ.",
    ], ("Mở trang quản trị", mailer.site_url("/admin")))
    ids = [mailer.queue(db, a.email, f"Tài khoản chờ duyệt: {name}", text, "register_admin", page).id for a in admins]
    db.commit()
    bg.add_task(mailer.deliver, ids)
    return ok
