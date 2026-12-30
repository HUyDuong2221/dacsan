"""Các mục quản trị nội dung dùng factory CRUD (routers/crud.py), cùng vài thao tác riêng của chúng:
gộp chuyên mục, danh sách đăng ký nhận tin, liên kết xem trước số chưa công bố."""
from datetime import date, datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import (BANNER_POSITIONS, Activity, ActivityType, Author, Banner, Field, Issue, Page, Post, Setting,
                      Spotlight, Subscriber, TocEntry, User)
from ..security import make_preview_token, require
from ..services import audit, authors, mailer, newsletter
from ..services.sanitize import clean_html
from .crud import crud, iso, parse_datetime
from .media import pdf_page_count

router = APIRouter()


def prepare_schedule(data: dict, existing) -> None:
    """Hẹn giờ công bố (publish_at): phải ở tương lai. Đang công bố, hoặc công bố ngay, thì không còn lịch hẹn."""
    published = data["published"] if "published" in data else bool(existing and existing.published)
    if published:
        data["publish_at"] = None
        return
    if not data.get("publish_at"):
        return
    when = parse_datetime(data["publish_at"], "publish_at")
    kept = existing is not None and existing.publish_at is not None and iso(existing.publish_at) == iso(when)
    if when <= datetime.now(timezone.utc) and not kept:
        raise HTTPException(422, "Giờ hẹn công bố phải ở tương lai")
    data["publish_at"] = when


def prepare_issue(data: dict, existing: Issue | None) -> None:
    """Nhãn ("Số 17 (6-2026)") và năm tự sinh từ Số đặc san + Ngày đăng, không nhập tay.
    Số trang để trống thì tự đếm từ file PDF."""
    prepare_schedule(data, existing)
    if data.get("page_count") in (None, "") and ("page_count" in data or "pdf_url" in data or existing is None):
        pdf = data.get("pdf_url", existing.pdf_url if existing else None)
        n_pages = pdf_page_count(pdf)
        if n_pages:
            data["page_count"] = n_pages
    if "number" not in data and "published_at" not in data:
        return
    number = data.get("number", existing.number if existing else None)
    raw = data.get("published_at", existing.published_at if existing else None)
    try:
        n = int(number)
        d = raw if isinstance(raw, date) else (date.fromisoformat(str(raw)[:10]) if raw else None)
    except (TypeError, ValueError):
        return  # để coerce() báo lỗi 422 đúng trường
    data["label"] = f"Số {n:02d}" + (f" ({d.month}-{d.year})" if d else "")
    data["year"] = d.year if d else (existing.year if existing else date.today().year)


def after_issue(db: Session, issue: Issue, request: Request, bg: BackgroundTasks) -> None:
    """Công bố số lần đầu: tự gửi thư báo số mới tới người đăng ký nhận tin (services/newsletter.py)."""
    if not newsletter.needs_notice(issue):
        return
    ids = newsletter.queue_new_issue(db, issue)
    db.commit()
    audit.note(request, f"{issue.label} · công bố, gửi thư báo số mới tới {len(ids)} người đăng ký")
    if ids:
        bg.add_task(mailer.deliver, ids)


def guard_entry(user: User, db: Session, data: dict, obj: TocEntry | None) -> None:
    """Thiếu quyền Công bố số thì chỉ được nhập/sửa/xóa mục lục của số CHƯA công bố."""
    if user.can("issues.publish"):
        return
    ids = {obj.issue_id} if obj else set()
    try:
        if data.get("issue_id") not in (None, ""):
            ids.add(int(data["issue_id"]))
    except (TypeError, ValueError):
        pass
    for i in ids:
        issue = db.get(Issue, i)
        if issue and issue.published:
            raise HTTPException(403, "Số này đã công bố, bạn không có quyền sửa mục lục của số đã công bố")
        if issue and issue.publish_at:
            raise HTTPException(403, "Số này đã hẹn giờ công bố, cần quyền Công bố để sửa mục lục")


def delete_guard_entry(user: User, db: Session, obj: TocEntry) -> None:
    guard_entry(user, db, {}, obj)


def publish_guard(permission: str, what: str) -> dict:
    """Nội dung có cờ "Công bố": thiếu quyền công bố thì không bật được cờ, cũng không sửa/xóa nội dung đang công bố."""
    def guard(user: User, db: Session, data: dict, obj) -> None:
        if user.can(permission):
            return
        if obj is not None and obj.published:
            raise HTTPException(403, f"{what} đã công bố, cần quyền Công bố để sửa hoặc xóa")
        if obj is not None and obj.publish_at:  # sửa bài đã hẹn giờ = quyết định nội dung sẽ tự lên trang
            raise HTTPException(403, f"{what} đã hẹn giờ công bố, cần quyền Công bố để sửa hoặc xóa")
        if data.get("published") or data.get("publish_at"):
            raise HTTPException(403, f"Bạn không có quyền công bố {what.lower()}")

    def delete_guard(user: User, db: Session, obj) -> None:
        guard(user, db, {}, obj)

    return {"guard": guard, "delete_guard": delete_guard}


def sanitize_fields(*fields: str):
    """prepare= hook: làm sạch các trường HTML của trình soạn thảo trước khi lưu (chống XSS lưu trữ)."""
    def prepare(data: dict, existing=None) -> None:
        for f in fields:
            if isinstance(data.get(f), str):
                data[f] = clean_html(data[f])
    return prepare


def check_link(data: dict, field: str, label: str) -> None:
    """Liên kết nhập tay (hiện ra thành href ở trang công khai) chỉ được là đường dẫn trong site ("/...") hoặc
    http(s)://, để không lưu được javascript:... (CSP còn 'unsafe-inline' nên không chặn kiểu này). Rỗng = None."""
    if field not in data:
        return
    link = (data.get(field) or "").strip()
    if link and not (link.startswith("/") and not link.startswith("//") or link.startswith(("http://", "https://"))):
        raise HTTPException(422, f"{label} phải bắt đầu bằng / hoặc http(s)://")
    data[field] = link or None


def prepare_activity(data: dict, existing: Activity | None) -> None:
    sanitize_fields("content")(data, existing)
    check_link(data, "url", "Liên kết nguồn")
    check_link(data, "attachment_url", "Tệp đính kèm")


def prepare_page(data: dict, existing: Page | None) -> None:
    sanitize_fields("content")(data, existing)
    check_link(data, "attachment_url", "Tệp đính kèm")


def prepare_post(data: dict, existing: Post | None) -> None:
    """Tiêu đề bắt buộc; bài mới chưa có ngày đăng thì lấy ngày hôm nay. Nội dung HTML được làm sạch."""
    sanitize_fields("body")(data, existing)
    prepare_schedule(data, existing)
    if existing is None or "title" in data:
        data["title"] = " ".join(str(data.get("title") or "").split())
        if not data["title"]:
            raise HTTPException(422, "Thiếu trường: title")
    if existing is None and not data.get("published_at"):
        data["published_at"] = date.today().isoformat()
    if "cover_url" in data:
        cover = (data.get("cover_url") or "").strip()
        if cover and not (cover.startswith("/") and not cover.startswith("//") or cover.startswith("https://")):
            raise HTTPException(422, "Ảnh bìa phải là đường dẫn /media/… hoặc liên kết https://")
        data["cover_url"] = cover or None


def move_theme(db: Session, old: str, new: str) -> int:
    """Chuyên mục của một số đặc san lưu bằng TÊN (Issue.theme, không có khóa ngoại), nên khi đổi tên hoặc gộp
    chuyên mục phải đổi theo, nếu không số đó biến mất khỏi khối "Chuyên mục" ở trang chủ. Không tự commit."""
    return db.query(Issue).filter(func.trim(Issue.theme) == old.strip()).update(
        {Issue.theme: new}, synchronize_session="fetch")


def guard_field(user: User, db: Session, data: dict, obj: Field | None) -> None:
    """Đổi tên chuyên mục: đổi luôn chuyên mục của các số đặc san, lưu cùng một lần (lỗi thì hoàn tác cả hai)."""
    if obj is None or "name" not in data:
        return
    name = str(data["name"] or "").strip()
    if name and name != obj.name:
        move_theme(db, obj.name, name)


SPOT_REFS = {"issue_id": Issue, "activity_id": Activity, "page_id": Page, "post_id": Post}


def guard_spotlight(user: User, db: Session, data: dict, existing: Spotlight | None) -> None:
    """Mỗi dòng Tiêu điểm trỏ tới đúng một nội dung (số đặc san, hoạt động, trang nội dung hoặc bài viết) và nội dung đó phải tồn tại."""
    refs: dict[str, int | None] = {}
    for k in SPOT_REFS:
        v = data[k] if k in data else (getattr(existing, k) if existing else None)
        try:
            refs[k] = int(v) if v not in (None, "") else None
        except (TypeError, ValueError):
            raise HTTPException(422, "Nội dung được chọn không hợp lệ")
    chosen = [k for k, v in refs.items() if v is not None]
    if existing is None:  # mục mới luôn lên đầu danh sách (trang chủ lấy 10 mục đầu, tức 10 mục thêm gần nhất)
        data["sort_order"] = (db.scalar(select(func.min(Spotlight.sort_order))) or 0) - 1 if db.scalar(select(func.count(Spotlight.id))) else 0
    if len(chosen) != 1:
        raise HTTPException(422, "Hãy chọn đúng một nội dung: số đặc san, hoạt động, trang nội dung hoặc bài viết")
    if not db.get(SPOT_REFS[chosen[0]], refs[chosen[0]]):
        raise HTTPException(422, "Nội dung được chọn không còn tồn tại")
    data.update(refs)
    for k in ("title", "excerpt"):
        if k in data:
            data[k] = " ".join(str(data[k] or "").split())
    if "image_url" in data:
        data["image_url"] = (data["image_url"] or "").strip() or None


def guard_author(user: User, db: Session, data: dict, existing: Author | None) -> None:
    """Hồ sơ tác giả: làm sạch nội dung, và một tên (hoặc cách ghi khác) chỉ thuộc về một hồ sơ."""
    sanitize_fields("bio")(data, existing)
    check_link(data, "link", "Trang cá nhân")
    check_link(data, "photo_url", "Ảnh")
    if existing is None or "name" in data:
        data["name"] = " ".join(str(data.get("name") or "").split())
        if not authors.key(data["name"]):
            raise HTTPException(422, "Thiếu tên tác giả")
    if "aliases" in data:
        lines = [" ".join(x.split()) for x in str(data["aliases"] or "").splitlines()]
        data["aliases"] = "\n".join(dict.fromkeys(x for x in lines if authors.key(x))) or None
    probe = Author(name=data.get("name", existing.name if existing else ""), aliases=data.get("aliases", existing.aliases if existing else None))
    mine = authors.own_keys(probe)
    for other in db.scalars(select(Author)):
        if existing is not None and other.id == existing.id:
            continue
        if mine & authors.own_keys(other):
            raise HTTPException(409, f"Tên này đã thuộc hồ sơ “{other.name}”. Hai người trùng tên thì ghi tên khác nhau ở mục lục trước.")


@router.get("/authors/suggestions", dependencies=[Depends(require("authors.manage"))])
def author_suggestions(db: Session = Depends(get_db)):
    """Tên đang ghi ở bài công khai mà chưa có hồ sơ, nhiều bài trước. Biên tập viên chọn tên nào là người thật."""
    have, found = authors.index(db, published_only=False), {}
    for x in [*authors.entries(db), *authors.posts(db)]:
        for n in authors.split_names(x.author):
            k = authors.key(n)
            if k in have or k in authors.GENERIC:
                continue
            it = found.setdefault(k, {"name": authors.bare(n), "count": 0, "sample": x.title})
            it["count"] += 1
    return sorted(found.values(), key=lambda i: (-i["count"], i["name"]))


def prepare_banner(data: dict, existing: Banner | None) -> None:
    """Vị trí phải nằm trong BANNER_POSITIONS; liên kết (nếu có) là đường dẫn trong site hoặc http(s)."""
    if existing is None:
        data.setdefault("position", "top")
    pos = data.get("position")
    if pos is not None and pos not in BANNER_POSITIONS:
        raise HTTPException(422, "Vị trí banner không hợp lệ")
    check_link(data, "link", "Liên kết")
    if "image_url" in data and not (data.get("image_url") or "").strip():
        raise HTTPException(422, "Vui lòng chọn ảnh banner")


# Danh sách chỉ đọc được mở cho cả những quyền cần nó làm ô chọn (ví dụ Tiêu điểm cần danh sách số, hoạt động, bài viết).
router.include_router(crud(Issue, "/issues", [Issue.number.desc()], slug_from="label", prepare=prepare_issue,
                           after=after_issue, read=("issues.manage", "toc.edit", "submissions.decide", "spotlights.manage"),
                           write=("issues.manage",), remove=("issues.delete",),
                           versions=("title", "theme", "summary", "cover_url", "pdf_url"),
                           **publish_guard("issues.publish", "Số đặc san")))
router.include_router(crud(TocEntry, "/toc-entries", [TocEntry.issue_id.desc(), TocEntry.sort_order, TocEntry.id], slug_from="title",
                           read=("toc.edit",), write=("toc.edit",), remove=("issues.delete",),
                           guard=guard_entry, delete_guard=delete_guard_entry,
                           versions=("title", "author", "page_label", "field_id", "lead", "body", "hero_excerpt")))
router.include_router(crud(Post, "/posts", [Post.published_at.desc().nullslast(), Post.id.desc()], slug_from="title",
                           prepare=prepare_post, read=("posts.manage", "spotlights.manage"), write=("posts.manage",),
                           remove=("posts.delete",), versions=("title", "author", "cover_url", "body"), **publish_guard("posts.publish", "Bài viết")))
router.include_router(crud(Field, "/fields", [Field.sort_order, Field.id], guard=guard_field,
                           read=("fields.manage", "issues.manage", "toc.edit", "submissions.view"), write=("fields.manage",)))
router.include_router(crud(Activity, "/activities", [Activity.event_date.desc().nullslast()], prepare=prepare_activity,
                           read=("activities.manage", "spotlights.manage"), write=("activities.manage",),
                           versions=("title", "kind", "event_date", "url", "content", "attachment_url")))
router.include_router(crud(ActivityType, "/activity-types", [ActivityType.sort_order, ActivityType.id],
                           read=("activities.manage",), write=("activities.manage",)))
router.include_router(crud(Setting, "/settings", [Setting.key], read=("appearance.manage",), write=("appearance.manage",)))
router.include_router(crud(Page, "/pages", [Page.sort_order, Page.id], slug_from="title", prepare=prepare_page,
                           read=("pages.manage", "spotlights.manage", "appearance.manage"), write=("pages.manage",),
                           versions=("title", "content", "attachment_url")))
router.include_router(crud(Spotlight, "/spotlights", [Spotlight.sort_order, Spotlight.id], guard=guard_spotlight,
                           read=("spotlights.manage",), write=("spotlights.manage",)))
router.include_router(crud(Author, "/authors", [Author.name, Author.id], slug_from="name", guard=guard_author,
                           read=("authors.manage",), write=("authors.manage",),
                           versions=("name", "aliases", "degree", "workplace", "photo_url", "bio", "link")))
router.include_router(crud(Banner, "/banners", [Banner.position, Banner.sort_order, Banner.id], prepare=prepare_banner,
                           read=("appearance.manage",), write=("appearance.manage",)))


@router.get("/subscribers", dependencies=[Depends(require("subscribers.manage"))])
def subscribers(db: Session = Depends(get_db)):
    # không trả token (link xác nhận/hủy đăng ký riêng của từng người)
    return [{"id": s.id, "email": s.email, "confirmed": bool(s.confirmed), "created_at": s.created_at.isoformat() if s.created_at else None}
            for s in db.scalars(select(Subscriber).order_by(Subscriber.id.desc()))]


@router.delete("/subscribers/{sid}", status_code=204, dependencies=[Depends(require("subscribers.manage"))])
def delete_subscriber(sid: int, request: Request, db: Session = Depends(get_db)):
    s = db.get(Subscriber, sid)
    if s:
        audit.note(request, s.email)
        db.delete(s)
        db.commit()


class MergeIn(BaseModel):
    target_id: int


@router.post("/fields/{field_id}/merge", dependencies=[Depends(require("fields.manage"))])
def merge_field(field_id: int, body: MergeIn, request: Request, db: Session = Depends(get_db)):
    """Gộp chuyên mục vào chuyên mục khác: chuyển mọi dòng mục lục và số đặc san sang chuyên mục đích rồi xóa chuyên mục nguồn."""
    src, dst = db.get(Field, field_id), db.get(Field, body.target_id)
    if not src or not dst:
        raise HTTPException(404, "Không tìm thấy chuyên mục")
    if src.id == dst.id:
        raise HTTPException(422, "Chọn một chuyên mục khác để gộp")
    moved = db.query(TocEntry).filter(TocEntry.field_id == src.id).update({TocEntry.field_id: dst.id})
    issues = move_theme(db, src.name, dst.name)
    audit.note(request, f"{src.name} → {dst.name} ({moved} dòng mục lục, {issues} số đặc san)")
    db.delete(src)
    db.commit()
    return {"moved": moved}


# ---------- xem trước số chưa công bố ----------
@router.post("/issues/{issue_id}/preview-link", dependencies=[Depends(require("issues.manage", "toc.edit"))])
def preview_link(issue_id: int, db: Session = Depends(get_db)):
    """Liên kết xem trước số (kể cả chưa công bố) như người đọc thấy; mở qua /xem-truoc của frontend, hết hạn sau 2 giờ."""
    issue = db.get(Issue, issue_id)
    if not issue:
        raise HTTPException(404, "Không tìm thấy số đặc san")
    token = make_preview_token(issue.id)
    return {"url": f"/xem-truoc?token={token}&slug={issue.slug}", "published": issue.published}
