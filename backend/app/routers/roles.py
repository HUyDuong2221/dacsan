"""Quản lý vai trò: tạo vai trò và tích chọn chức năng (quyền "roles.manage").

Chống leo thang quyền: không ai cấp được quyền mình không có, không sửa/xóa được vai trò có quyền vượt quá quyền của
mình, và (trừ quản trị viên) không sửa được vai trò của chính mình. Vai trò Quản trị viên luôn toàn quyền, không đổi được.
"""
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..models import Role, User
from ..permissions import ALL_PERMISSIONS, LABELS, PERMISSION_GROUPS, SYSTEM_ROLES, expand
from ..security import require
from ..services import audit
from ..services.util import slugify

router = APIRouter(prefix="/roles")


def within(me: User, permissions) -> bool:
    """Người dùng `me` có đủ mọi quyền trong `permissions` (điều kiện để cấp hoặc quản lý chúng)."""
    return me.role.is_admin or set(permissions) <= me.role.permission_set


def can_assign(me: User, role: Role) -> bool:
    return me.role.is_admin or (not role.is_admin and within(me, role.permission_set))


def role_dict(r: Role, me: User, user_count: int) -> dict:
    have = r.permission_set
    editable = not r.is_admin and can_assign(me, r) and (me.role.is_admin or me.role_id != r.id)
    return {
        "id": r.id, "code": r.code, "name": r.name, "description": r.description or "",
        "permissions": [p for p in ALL_PERMISSIONS if p in have], "user_count": user_count,
        "is_admin": r.is_admin, "is_system": r.code in SYSTEM_ROLES,
        "assignable": can_assign(me, r), "editable": editable,
        "deletable": editable and r.code not in SYSTEM_ROLES and user_count == 0,
    }


def _user_count(db: Session, role_id: int) -> int:
    return db.scalar(select(func.count()).select_from(User).where(User.role_id == role_id)) or 0


@router.get("")
def list_roles(db: Session = Depends(get_db), me: User = Depends(require("users.manage", "roles.manage"))):
    counts = dict(db.execute(select(User.role_id, func.count()).group_by(User.role_id)).all())
    return [role_dict(r, me, counts.get(r.id, 0)) for r in db.scalars(select(Role).order_by(Role.id))]


@router.get("/permissions")
def list_permissions(me: User = Depends(require("roles.manage"))):
    """Mọi chức năng của hệ thống, theo nhóm; grantable = người đang đăng nhập được phép cấp."""
    have = me.role.permission_set
    totp = " Người được cấp phải bật xác thực hai lớp mới dùng được trang quản trị." if settings.require_2fa else ""
    return [{"title": g["title"], "items": [
        {"key": p["key"], "label": p["label"], "hint": p.get("hint", "") + (totp if p.get("sensitive") else ""),
         "requires": p.get("requires", []),
         "sensitive": bool(p.get("sensitive")), "grantable": p["key"] in have}
        for p in g["items"]]} for g in PERMISSION_GROUPS]


class RoleIn(BaseModel):
    name: str | None = None
    description: str | None = None
    permissions: list[str] | None = None


def _name(db: Session, raw: str, exclude_id: int | None = None) -> str:
    name = " ".join(raw.split())
    if not 2 <= len(name) <= 100:
        raise HTTPException(422, "Tên vai trò phải từ 2 đến 100 ký tự")
    # so bằng casefold ở Python: lower() của DB không phải lúc nào cũng xử lý được chữ tiếng Việt
    if any(r.name.casefold() == name.casefold() and r.id != exclude_id for r in db.scalars(select(Role))):
        raise HTTPException(409, "Tên vai trò này đã có")
    return name


def _permissions(me: User, keys: list[str]) -> list[str]:
    unknown = sorted(set(keys) - set(ALL_PERMISSIONS))
    if unknown:
        raise HTTPException(422, f"Chức năng không tồn tại: {', '.join(unknown)}")
    out = expand(keys)
    if not within(me, out):
        raise HTTPException(403, "Bạn không thể cấp chức năng mà chính mình không có")
    return out


def _editable(db: Session, me: User, role_id: int) -> Role:
    r = db.get(Role, role_id)
    if not r:
        raise HTTPException(404, "Không tìm thấy vai trò")
    if r.is_admin:
        raise HTTPException(422, "Vai trò Quản trị viên luôn có toàn quyền, không sửa hoặc xóa được")
    if not me.role.is_admin and me.role_id == r.id:
        raise HTTPException(403, "Bạn không thể sửa vai trò của chính mình")
    if not within(me, r.permission_set):
        raise HTTPException(403, "Vai trò này có quyền vượt quá quyền của bạn")
    return r


@router.post("", status_code=201)
def create_role(body: RoleIn, request: Request, db: Session = Depends(get_db), me: User = Depends(require("roles.manage"))):
    name = _name(db, body.name or "")
    permissions = _permissions(me, body.permissions or [])
    base = slugify(name)[:50] or "vai-tro"
    code, n = base, 2
    while db.scalars(select(Role.id).where(Role.code == code)).first():
        code, n = f"{base}-{n}", n + 1
    r = Role(code=code, name=name, description=" ".join((body.description or "").split())[:300], permissions=permissions)
    db.add(r)
    db.commit()
    db.refresh(r)
    audit.note(request, f"{r.name} ({len(permissions)} chức năng)", entity_id=r.id)
    return role_dict(r, me, 0)


@router.put("/{role_id}")
def update_role(role_id: int, body: RoleIn, request: Request, db: Session = Depends(get_db),
                me: User = Depends(require("roles.manage"))):
    """Trường bỏ trống (không gửi) giữ nguyên. Quyền mới có hiệu lực ngay với mọi người đang giữ vai trò."""
    r = _editable(db, me, role_id)
    changes: list[str] = []
    if body.name is not None:
        name = _name(db, body.name, r.id)
        if name != r.name:
            changes.append(f"đổi tên từ “{r.name}”")
            r.name = name
    if body.description is not None:
        r.description = " ".join(body.description.split())[:300]
    if body.permissions is not None:
        new = _permissions(me, body.permissions)
        old = r.permission_set
        added = [LABELS[p] for p in new if p not in old]
        removed = [LABELS[p] for p in ALL_PERMISSIONS if p in old and p not in new]
        if added:
            changes.append("thêm: " + "; ".join(added))
        if removed:
            changes.append("bỏ: " + "; ".join(removed))
        r.permissions = new
    audit.note(request, f"{r.name}: {', '.join(changes) or 'không đổi quyền'}")
    db.commit()
    return role_dict(r, me, _user_count(db, r.id))


@router.delete("/{role_id}", status_code=204)
def delete_role(role_id: int, request: Request, db: Session = Depends(get_db), me: User = Depends(require("roles.manage"))):
    r = _editable(db, me, role_id)
    if r.code in SYSTEM_ROLES:
        raise HTTPException(422, "Đây là vai trò mặc định cho tài khoản tự đăng ký, không xóa được")
    n = _user_count(db, r.id)
    if n:
        raise HTTPException(409, f"Còn {n} người dùng đang giữ vai trò này, hãy chuyển họ sang vai trò khác trước")
    audit.note(request, r.name)
    db.delete(r)
    db.commit()
