"""Factory CRUD tổng quát cho các mục quản trị đơn giản (dựa trên metadata cột SQLAlchemy).

crud(model, prefix, order, ...) trả về một APIRouter với GET (danh sách, lọc theo ?cột=giá-trị), POST, PUT, DELETE.
read=/write=/remove= là danh sách khóa quyền (app/permissions.py), chỉ cần có một trong số đó.
coerce() đổi kiểu và kiểm tra trường bắt buộc; prepare= sinh trường dẫn xuất; guard= (khi tạo/sửa) và
delete_guard= (khi xóa) kiểm tra quyền theo dữ liệu;
versions= là các trường nội dung được giữ lịch sử: mỗi lần sửa làm đổi một trong số đó thì bản cũ vào content_versions
(tối đa KEEP_VERSIONS bản mỗi mục), xem ở GET /{id}/versions. Khôi phục = giao diện nạp bản cũ vào form rồi lưu như thường,
nên mọi kiểm tra quyền và làm sạch HTML vẫn áp dụng;
after(db, obj, request, bg) chạy sau khi tạo/sửa thành công (ví dụ tự gửi thư báo khi công bố số).
Mỗi thao tác ghi tên đối tượng vào nhật ký hoạt động (audit.note).
"""
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from sqlalchemy import delete as sql_delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import ContentVersion, User
from ..security import require
from ..services import audit
from ..services.util import slugify

READONLY = {"id", "created_at", "updated_at"}
KEEP_VERSIONS = 30
VN = timezone(timedelta(hours=7))


def iso(v: date | datetime) -> str:
    if isinstance(v, datetime) and v.tzinfo is None:  # SQLite trả giờ UTC không kèm múi giờ
        v = v.replace(tzinfo=timezone.utc)
    return v.isoformat()


def parse_datetime(v, name: str = "") -> datetime:
    """Chuỗi ISO -> giờ UTC; không ghi múi giờ thì hiểu là giờ Việt Nam."""
    try:
        d = v if isinstance(v, datetime) else datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except ValueError:
        raise HTTPException(422, f"Thời gian không hợp lệ: {name}")
    return (d if d.tzinfo else d.replace(tzinfo=VN)).astimezone(timezone.utc)


def to_dict(obj) -> dict:
    out = {}
    for c in obj.__table__.columns:
        v = getattr(obj, c.name)
        out[c.name] = iso(v) if isinstance(v, (date, datetime)) else v
    return out


def coerce(model, data: dict, partial: bool) -> dict:
    out = {}
    if not partial:
        for c in model.__table__.columns:
            if (
                not c.nullable and c.default is None and c.server_default is None
                and c.name not in READONLY and c.name != "slug" and c.name not in data
            ):
                raise HTTPException(422, f"Thiếu trường: {c.name}")
    for c in model.__table__.columns:
        if c.name in READONLY or c.name not in data:
            continue
        v = data[c.name]
        pt = c.type.python_type
        if v == "" and pt is not str:
            v = None
        if v is None:
            if not c.nullable and c.default is None and c.server_default is None:
                raise HTTPException(422, f"Thiếu trường: {c.name}")
            if not c.nullable:
                continue
        elif pt is datetime:
            v = parse_datetime(v, c.name)
        elif pt is date:
            try:
                v = date.fromisoformat(str(v)[:10])
            except ValueError:
                raise HTTPException(422, f"Ngày không hợp lệ: {c.name}")
        elif pt is int and not isinstance(v, bool):
            try:
                v = int(v)
            except (TypeError, ValueError):
                raise HTTPException(422, f"Số không hợp lệ: {c.name}")
        elif pt is bool:
            v = bool(v)
        elif pt is str:
            v = str(v).strip() if c.name != "body" and c.name != "value" else str(v)
        out[c.name] = v
    return out


def _versions(entity: str, obj_id: int):
    return select(ContentVersion).where(ContentVersion.entity == entity, ContentVersion.entity_id == obj_id).order_by(ContentVersion.id.desc())


def keep_version(db: Session, entity: str, obj_id: int, data: dict, user: User) -> None:
    """Lưu bản cũ (cùng transaction với lần sửa) và bỏ các bản quá cũ."""
    db.add(ContentVersion(entity=entity, entity_id=obj_id, data=data, user_name=(user.full_name or user.email)[:255]))
    db.flush()
    for v in db.scalars(_versions(entity, obj_id).offset(KEEP_VERSIONS)):
        db.delete(v)


def crud(model, prefix: str, order, *, read, write, remove=None, slug_from: str | None = None, prepare=None,
         guard=None, delete_guard=None, after=None, versions: tuple[str, ...] = ()):
    remove = remove or write
    entity = prefix.strip("/")
    r = APIRouter(prefix=prefix)

    def unique_slug(db: Session, base: str, exclude_id: int | None = None) -> str:
        base = slugify(base)
        slug, n = base, 2
        while True:
            hit = db.scalars(select(model).where(model.slug == slug)).first()
            if not hit or hit.id == exclude_id:
                return slug
            slug, n = f"{base}-{n}", n + 1

    @r.get("", dependencies=[Depends(require(*read))])
    def list_(request: Request, db: Session = Depends(get_db)):
        stmt = select(model)
        for k, v in request.query_params.items():
            if k in model.__table__.columns and v != "":
                col = model.__table__.columns[k]
                pt = col.type.python_type
                stmt = stmt.where(getattr(model, k) == (int(v) if pt is int else v == "true" if pt is bool else v))
        return [to_dict(o) for o in db.scalars(stmt.order_by(*order)).unique().all()]

    @r.post("", status_code=201)
    def create(data: dict, request: Request, bg: BackgroundTasks, db: Session = Depends(get_db),
               user: User = Depends(require(*write))):
        if guard:
            guard(user, db, data, None)
        if prepare:
            prepare(data, None)
        vals = coerce(model, data, partial=False)
        if slug_from:
            vals["slug"] = unique_slug(db, data.get("slug") or data.get(slug_from) or "muc")
        obj = model(**vals)
        db.add(obj)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, "Dữ liệu trùng hoặc tham chiếu không hợp lệ")
        db.refresh(obj)
        audit.note(request, audit.display_name(obj), entity_id=obj.id)
        if after:
            after(db, obj, request, bg)
        return to_dict(obj)

    @r.put("/{obj_id}")
    def update(obj_id: int, data: dict, request: Request, bg: BackgroundTasks, db: Session = Depends(get_db),
               user: User = Depends(require(*write))):
        obj = db.get(model, obj_id)
        if not obj:
            raise HTTPException(404, "Không tìm thấy")
        if guard:
            guard(user, db, data, obj)
        if prepare:
            prepare(data, obj)
        old = to_dict(obj) if versions else {}
        for k, v in coerce(model, data, partial=True).items():
            setattr(obj, k, v)
        if any((old[k] or "") != (getattr(obj, k) or "") for k in versions):
            keep_version(db, entity, obj_id, {k: old[k] for k in versions}, user)
        if slug_from and not obj.slug:
            obj.slug = unique_slug(db, getattr(obj, slug_from), obj.id)
        elif slug_from and data.get("slug") and data["slug"] != obj.slug:
            obj.slug = unique_slug(db, data["slug"], obj.id)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, "Dữ liệu trùng hoặc tham chiếu không hợp lệ")
        audit.note(request, audit.display_name(obj))
        if after:
            after(db, obj, request, bg)
        return to_dict(obj)

    @r.delete("/{obj_id}", status_code=204)
    def delete(obj_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(require(*remove))):
        obj = db.get(model, obj_id)
        if not obj:
            raise HTTPException(404, "Không tìm thấy")
        if delete_guard:
            delete_guard(user, db, obj)
        audit.note(request, audit.display_name(obj))
        db.delete(obj)
        if versions:
            db.execute(sql_delete(ContentVersion).where(ContentVersion.entity == entity, ContentVersion.entity_id == obj_id))
        db.commit()

    if versions:
        @r.get("/{obj_id}/versions", dependencies=[Depends(require(*write))])
        def list_versions(obj_id: int, db: Session = Depends(get_db)):
            """Các bản cũ, mới nhất trước (không kèm nội dung)."""
            return [{"id": v.id, "title": v.data.get("title") or v.data.get("name") or "", "replaced_by": v.user_name, "replaced_at": iso(v.created_at)}
                    for v in db.scalars(_versions(entity, obj_id))]

        @r.get("/{obj_id}/versions/{vid}", dependencies=[Depends(require(*write))])
        def get_version(obj_id: int, vid: int, db: Session = Depends(get_db)):
            v = db.get(ContentVersion, vid)
            if not v or v.entity != entity or v.entity_id != obj_id:
                raise HTTPException(404, "Không tìm thấy phiên bản")
            return {"id": v.id, "data": v.data, "replaced_by": v.user_name, "replaced_at": iso(v.created_at)}

    return r
