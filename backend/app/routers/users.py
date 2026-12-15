"""Quản lý người dùng (quyền "users.manage"). Mỗi người giữ một vai trò (routers/roles.py).

Chống leo thang quyền: người không phải quản trị viên chỉ gán, sửa, xóa được tài khoản có vai trò nằm trong quyền của
mình, nên không tạo hay chiếm được tài khoản quản trị.
"""
import re

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..services import audit, mailer, totp
from ..db import get_db
from ..models import Role, User
from ..permissions import ADMIN_ROLE, DEFAULT_ROLE
from ..security import RESET_MINUTES, check_password, end_sessions, hash_password, make_reset_token, require
from ..services.roles import role_by_code
from .roles import can_assign

router = APIRouter(prefix="/users")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def user_dict(u: User) -> dict:
    return {
        "id": u.id,
        "email": u.email,
        "full_name": u.full_name,
        "role": u.role.code,
        "role_id": u.role_id,
        "role_name": u.role.name,
        "is_active": u.is_active,
        "pending": bool(u.pending),
        "totp_enabled": bool(u.totp_enabled),
        "status_label": "Chờ duyệt" if u.pending else ("Đang hoạt động" if u.is_active else "Đã khóa"),
        "created_at": u.created_at.isoformat() if u.created_at else None,
    }


class UserIn(BaseModel):
    email: str | None = None
    full_name: str | None = None
    role: str | None = None  # mã vai trò (Role.code)
    is_active: bool | None = None
    password: str | None = None


def _check(body: UserIn, creating: bool) -> None:
    if body.email is not None:
        e = body.email.strip().lower()
        if not EMAIL_RE.match(e) or len(e) > 255:
            raise HTTPException(422, "Email không hợp lệ")
    elif creating:
        raise HTTPException(422, "Thiếu email")
    if creating and not body.password:
        raise HTTPException(422, "Thiếu mật khẩu")


def _active_admins(db: Session, exclude_id: int | None = None) -> int:
    q = select(func.count()).select_from(User).join(User.role).where(Role.code == ADMIN_ROLE, User.is_active.is_(True))
    if exclude_id is not None:
        q = q.where(User.id != exclude_id)
    return db.scalar(q) or 0


def _role(db: Session, me: User, code: str) -> Role:
    """Vai trò cần gán: phải tồn tại và người thao tác được phép gán."""
    role = role_by_code(db, code)
    if not role:
        raise HTTPException(422, "Vai trò không tồn tại")
    if not can_assign(me, role):
        raise HTTPException(403, f"Bạn không đủ quyền để gán vai trò “{role.name}”")
    return role


def _manageable(db: Session, me: User, user_id: int) -> User:
    u = db.get(User, user_id)
    if not u:
        raise HTTPException(404, "Không tìm thấy người dùng")
    if u.id != me.id and not can_assign(me, u.role):
        raise HTTPException(403, "Tài khoản này có quyền vượt quá quyền của bạn")
    return u


@router.get("")
def list_users(db: Session = Depends(get_db), me: User = Depends(require("users.manage"))):
    return [user_dict(u) for u in db.scalars(select(User).order_by(User.id))]


@router.post("", status_code=201)
def create_user(body: UserIn, request: Request, db: Session = Depends(get_db), me: User = Depends(require("users.manage"))):
    _check(body, creating=True)
    email = body.email.strip().lower()
    check_password(body.password, email)
    if db.scalars(select(User).where(User.email == email)).first():
        raise HTTPException(409, "Email này đã có tài khoản")
    u = User(
        email=email,
        full_name=(body.full_name or "").strip()[:200],
        role=_role(db, me, body.role or DEFAULT_ROLE),
        is_active=True if body.is_active is None else body.is_active,
        password_hash=hash_password(body.password),
    )
    db.add(u)
    db.commit()
    db.refresh(u)
    audit.note(request, f"{u.email} ({u.role.name})", entity_id=u.id)
    return user_dict(u)


@router.put("/{user_id}")
def update_user(user_id: int, body: UserIn, request: Request, bg: BackgroundTasks, db: Session = Depends(get_db),
                me: User = Depends(require("users.manage"))):
    u = _manageable(db, me, user_id)
    _check(body, creating=False)
    if body.password:  # để trống = giữ nguyên mật khẩu
        check_password(body.password, body.email or u.email)
    changing = body.role is not None and body.role != u.role.code
    new_active = body.is_active if body.is_active is not None else u.is_active
    if u.id == me.id and (changing or not new_active):
        raise HTTPException(422, "Bạn không thể tự đổi vai trò hoặc tự khóa tài khoản của mình")
    new_role = _role(db, me, body.role) if changing else u.role
    if u.role.is_admin and u.is_active and (not new_role.is_admin or not new_active) and _active_admins(db, u.id) == 0:
        raise HTTPException(422, "Phải còn ít nhất một quản trị viên đang hoạt động")
    if body.email is not None:
        email = body.email.strip().lower()
        other = db.scalars(select(User).where(User.email == email, User.id != u.id)).first()
        if other:
            raise HTTPException(409, "Email này đã có tài khoản")
        u.email = email
    if body.full_name is not None:
        u.full_name = body.full_name.strip()[:200]
    u.role, u.is_active = new_role, new_active
    if body.password:  # để trống = giữ nguyên mật khẩu
        u.password_hash = hash_password(body.password)
    if body.password or not u.is_active:  # đặt mật khẩu mới hoặc khóa tài khoản: đăng xuất người đó khỏi mọi thiết bị
        mine = getattr(request.state, "session", None)  # tự đặt lại mật khẩu của mình thì giữ phiên đang dùng
        end_sessions(db, u.id, keep=mine.id if mine and u.id == me.id else None)
    approved = bool(u.pending and new_active)  # tài khoản tự đăng ký được quản trị viên bật hoạt động = duyệt
    mail_ids: list[int] = []
    if approved:
        u.pending = False
        text, page = mailer.render(db, "Tài khoản đã được duyệt", [
            f"Chào {u.full_name or u.email},",
            f"Quản trị viên đã duyệt tài khoản của bạn trên trang quản trị Đặc san (vai trò: {u.role.name}).",
            "Đăng nhập bằng email và mật khẩu bạn đã đặt khi đăng ký.",
        ], ("Đăng nhập", mailer.site_url("/admin")))
        mail_ids.append(mailer.queue(db, u.email, "Tài khoản Đặc san KH&PT của bạn đã được duyệt", text, "account_approved", page).id)
    changes = [k for k in ("email", "full_name", "role", "is_active") if getattr(body, k) is not None]
    audit.note(request, f"{u.email}: {', '.join(changes + (['mật khẩu'] if body.password else [])) or 'không đổi'}"
               + ("" if u.is_active else " (đang khóa)") + (" · đã duyệt đăng ký" if approved else ""))
    db.commit()
    if mail_ids:
        bg.add_task(mailer.deliver, mail_ids)
    return user_dict(u)


@router.post("/{user_id}/reset-link")
def send_reset_link(user_id: int, request: Request, bg: BackgroundTasks, db: Session = Depends(get_db),
                    me: User = Depends(require("users.manage"))):
    """Quản trị viên gửi liên kết đặt lại mật khẩu cho một người dùng (cùng luồng với "Quên mật khẩu").
    Trả thêm liên kết để chuyển tay khi chưa cấu hình SMTP."""
    u = _manageable(db, me, user_id)
    if u.pending or not u.is_active:
        raise HTTPException(422, "Chỉ đặt lại mật khẩu cho tài khoản đang hoạt động")
    link = mailer.site_url(f"/admin/dat-lai-mat-khau?token={make_reset_token(u)}")
    text, page = mailer.render(db, "Đặt lại mật khẩu", [
        f"Chào {u.full_name or u.email},",
        "Quản trị viên đã gửi cho bạn liên kết đặt lại mật khẩu tài khoản quản trị Đặc san. Bấm nút dưới đây để đặt mật khẩu mới.",
        f"Liên kết có hiệu lực trong {RESET_MINUTES} phút và chỉ dùng được một lần.",
    ], ("Đặt mật khẩu mới", link), "Nếu bạn không mong đợi email này, hãy bỏ qua; mật khẩu hiện tại vẫn giữ nguyên.")
    row = mailer.queue(db, u.email, "Đặt lại mật khẩu tài khoản Đặc san KH&PT", text, "reset_password", page)
    audit.note(request, f"Gửi liên kết đặt lại mật khẩu cho {u.email}")
    db.commit()
    bg.add_task(mailer.deliver, [row.id])
    return {"message": f"Đã gửi liên kết đặt lại mật khẩu tới {u.email}", "link": link, "minutes": RESET_MINUTES}


@router.post("/{user_id}/totp-reset")
def reset_totp(user_id: int, request: Request, db: Session = Depends(get_db), me: User = Depends(require("users.manage"))):
    """Tắt xác thực hai lớp cho người dùng mất điện thoại và mã dự phòng; họ đăng nhập bằng mật khẩu rồi bật lại."""
    u = _manageable(db, me, user_id)
    if u.id == me.id:
        raise HTTPException(422, "Tự tắt xác thực hai lớp ở trang Tài khoản của tôi")
    if not u.totp_enabled:
        raise HTTPException(409, "Tài khoản này chưa bật xác thực hai lớp")
    totp.disable(u)
    audit.note(request, f"Tắt xác thực hai lớp cho {u.email}")
    db.commit()
    return {"message": f"Đã tắt xác thực hai lớp cho {u.email}"}


@router.delete("/{user_id}", status_code=204)
def delete_user(user_id: int, request: Request, db: Session = Depends(get_db), me: User = Depends(require("users.manage"))):
    u = _manageable(db, me, user_id)
    if u.id == me.id:
        raise HTTPException(422, "Bạn không thể tự xóa tài khoản của mình")
    if u.role.is_admin and u.is_active and _active_admins(db, u.id) == 0:
        raise HTTPException(422, "Phải còn ít nhất một quản trị viên đang hoạt động")
    audit.note(request, u.email)
    db.delete(u)
    db.commit()
