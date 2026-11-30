"""Tra cứu và khởi tạo vai trò."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Role
from ..permissions import DEFAULT_ROLES, SYSTEM_ROLES


def role_by_code(db: Session, code: str) -> Role | None:
    return db.scalars(select(Role).where(Role.code == code)).first()


def ensure_roles(db: Session) -> None:
    """Bảng trống: tạo đủ vai trò mặc định. Đã có vai trò: chỉ bù vai trò hệ thống bị thiếu, để vai trò mà quản trị viên
    đã xóa (ví dụ Biên tập viên) không tự mọc lại khi khởi động."""
    have = set(db.scalars(select(Role.code)))
    for r in DEFAULT_ROLES:
        if r["code"] not in have and (not have or r["code"] in SYSTEM_ROLES):
            db.add(Role(**r))
    db.commit()
