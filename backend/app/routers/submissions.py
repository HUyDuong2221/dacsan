"""Gửi bài cho Đặc san: biểu mẫu công khai + tra cứu tiến độ + xử lý của ban biên tập.

Vòng đời: gửi bài → xét duyệt → phản biện (routers/reviews.py) → quyết định → đưa vào mục lục. "Yêu cầu sửa": tác giả nộp
bản sửa ở trang tra cứu (POST /submissions/revision), bản cũ giữ ở submission_files, bài quay lại Đang xét duyệt.

Bản thảo lưu ở private_dir (không nằm trong /media nên không truy cập công khai),
chỉ người có quyền xem bài gửi tải được qua API có đăng nhập.
"""
import filecmp
import logging
import os
import re
import secrets
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from ..services import audit, mailer, scanner
from ..config import settings
from ..db import get_db
from ..models import (EMAIL_STATUSES, SUBMISSION_STATUSES, SUBMISSION_TRANSITIONS, EmailOutbox, Field, Issue,
                      Submission, SubmissionFile, SubmissionHistory, TocEntry, User)
from ..security import client_ip, require, submit_limiter, track_limiter
from ..services.util import slugify

public_router = APIRouter()
admin_router = APIRouter(prefix="/submissions", dependencies=[Depends(require("submissions.view"))])
DECIDE = Depends(require("submissions.decide"))

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
ALLOWED_EXT = {".doc", ".docx", ".pdf", ".odt"}
# vài byte đầu mỗi loại tệp: đổi đuôi một tệp khác thành .pdf/.docx không qua được
SIGNATURES = {".pdf": b"%PDF", ".docx": b"PK", ".odt": b"PK", ".doc": bytes.fromhex("d0cf11e0a1b11ae1")}
DUPLICATE_WINDOW = timedelta(minutes=10)  # cùng người, cùng nội dung, cùng tệp trong khoảng này = gửi lại
CONFIRM_PER_DAY = 3  # số thư xác nhận tối đa tới một địa chỉ mỗi ngày (địa chỉ do người gửi tự nhập)
LINK_RE = re.compile(r"(?i)\b(?:https?://|www\.)\S+")
log = logging.getLogger(__name__)


def _dt(v):
    return v.isoformat() if v else None


def add_history(s: Submission, to_status: str, note: str, user: User | None = None) -> None:
    """Ghi một dòng lịch sử rồi đặt trạng thái mới. to_status == s.status dùng cho sự kiện không đổi trạng thái
    (phân công, nhắc hạn, phản biện viên nộp đánh giá)."""
    s.history.append(SubmissionHistory(
        from_status=s.status, to_status=to_status, note=note, changed_by=user.id if user else None))
    s.status = to_status


# ---------- công khai ----------
async def _store_manuscript(file: UploadFile, request: Request) -> tuple[str, str]:
    """Kiểm tra và lưu bản thảo vào private_dir. Trả (tên tệp lưu, đường dẫn)."""
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in ALLOWED_EXT:
        raise HTTPException(415, "Bản thảo phải là tệp Word (.doc, .docx), PDF hoặc .odt")

    os.makedirs(settings.private_dir, exist_ok=True)
    stored = f"{secrets.token_hex(12)}{ext}"
    path = os.path.join(settings.private_dir, stored)
    limit, size = settings.max_submission_mb * 1024 * 1024, 0
    with open(path, "wb") as f:
        while chunk := await file.read(1024 * 1024):
            size += len(chunk)
            if size > limit:
                f.close()
                os.remove(path)
                raise HTTPException(413, f"Bản thảo vượt quá {settings.max_submission_mb}MB")
            f.write(chunk)
    if size == 0:
        os.remove(path)
        raise HTTPException(422, "Tệp bản thảo trống")
    with open(path, "rb") as f:
        head = f.read(8)
    if not head.startswith(SIGNATURES[ext]):
        os.remove(path)
        raise HTTPException(415, f"Nội dung tệp không đúng định dạng {ext}. Hãy mở bằng Word hoặc trình đọc PDF rồi lưu lại.")
    scanner.check_file(path, request, file.filename or stored, entity="submissions_public")
    return stored, path


@public_router.post("/submissions", status_code=201)
async def submit(
    request: Request,
    bg: BackgroundTasks,
    name: str = Form(...),
    email: str = Form(...),
    title: str = Form(...),
    abstract: str = Form(...),
    consent: str = Form(""),
    organization: str = Form(""),
    phone: str = Form(""),
    field_name: str = Form(""),
    website: str = Form(""),  # ô bẫy cho bot: người thật không thấy và không điền
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    ip = client_ip(request)
    submit_limiter.check(ip)
    if website.strip():
        return {"code": secrets.token_hex(4).upper()}  # giả vờ thành công, không lưu gì
    name, email, title, abstract = name.strip(), email.strip().lower(), title.strip(), abstract.strip()
    if not 2 <= len(name) <= 200:
        raise HTTPException(422, "Vui lòng nhập họ tên")
    if not EMAIL_RE.match(email) or len(email) > 255:
        raise HTTPException(422, "Email không hợp lệ")
    if not 5 <= len(title) <= 600:
        raise HTTPException(422, "Tiêu đề bài viết cần từ 5 đến 600 ký tự")
    if not 30 <= len(abstract) <= 5000:
        raise HTTPException(422, "Tóm tắt cần từ 30 đến 5000 ký tự")
    if consent.strip().lower() not in {"true", "on", "1", "yes"}:
        raise HTTPException(422, "Bạn cần xác nhận cam kết bản quyền và chưa đăng ở nơi khác")
    stored, path = await _store_manuscript(file, request)

    # Gửi lại (bấm hai lần, mạng chập chờn): trả mã cũ, không tạo hồ sơ thứ hai. Từ đây tới commit không có await nên
    # hai request đồng thời trong cùng tiến trình không chen vào giữa được.
    old = _duplicate(db, email, title[:600], abstract, path)
    if old:
        os.remove(path)
        return {"code": old.code, "emailed": mailer.configured(db)}

    code = secrets.token_hex(4).upper()
    while db.scalars(select(Submission.id).where(Submission.code == code)).first():
        code = secrets.token_hex(4).upper()
    sub = Submission(
        code=code, name=name[:200], email=email, organization=organization.strip()[:300], phone=phone.strip()[:40],
        field_name=field_name.strip()[:200], title=title, abstract=abstract,
        file_path=stored, file_name=(file.filename or stored)[:300], status="new",
    )
    sub.history.append(SubmissionHistory(from_status=None, to_status="new", note="Tác giả gửi bài"))
    db.add(sub)
    db.commit()  # hồ sơ được lưu trước; phần thư hỏng thế nào cũng không làm mất bài
    submit_limiter.record(ip)
    try:
        ids = _queue_new_submission(db, sub)
        db.commit()
    except Exception:  # noqa: BLE001
        db.rollback()
        log.exception("Không tạo được thư cho bài gửi %s", code)
        return {"code": code, "emailed": False}
    bg.add_task(mailer.deliver, ids)
    return {"code": code, "emailed": mailer.configured(db)}


def _duplicate(db: Session, email: str, title: str, abstract: str, path: str) -> Submission | None:
    since = datetime.now(timezone.utc) - DUPLICATE_WINDOW
    if db.bind.dialect.name == "sqlite":  # SQLite lưu giờ UTC không kèm múi giờ
        since = since.replace(tzinfo=None)
    rows = db.scalars(select(Submission).where(Submission.email == email, Submission.title == title,
                                               Submission.abstract == abstract, Submission.created_at >= since))
    for s in rows:
        other = os.path.join(settings.private_dir, os.path.basename(s.file_path))
        if os.path.isfile(other) and filecmp.cmp(path, other, shallow=False):
            return s
    return None


def _queue_new_submission(db: Session, sub: Submission) -> list[int]:
    """Thư xác nhận cho tác giả và thư báo cho ban biên tập. Không thư nào đính kèm bản thảo.

    Địa chỉ nhận thư xác nhận do người gửi tự nhập, nên tên bài trong thư bị bỏ liên kết và cắt ngắn, không kèm họ tên,
    và mỗi địa chỉ chỉ nhận tối đa CONFIRM_PER_DAY thư một ngày: biểu mẫu không thành công cụ gửi thư rác."""
    ids: list[int] = []
    since = datetime.now(timezone.utc) - timedelta(days=1)
    if db.bind.dialect.name == "sqlite":
        since = since.replace(tzinfo=None)
    sent = db.scalar(select(func.count()).select_from(EmailOutbox).where(
        EmailOutbox.to_email == sub.email, EmailOutbox.kind == "submission_received", EmailOutbox.created_at >= since)) or 0
    if sent < CONFIRM_PER_DAY:
        title = " ".join(LINK_RE.sub("[liên kết]", sub.title).split())[:200]
        text, page = mailer.render(db, "Đã nhận bản thảo của bạn", [
            "Cảm ơn bạn đã gửi bài cho Đặc san. Ban biên tập sẽ xem xét và phản hồi qua email này.",
            f"Tên bài: {title}",
            f"Mã tra cứu: {sub.code}",
            "Nếu bạn không gửi bài nào, vui lòng bỏ qua thư này.",
        ], ("Tra cứu bài gửi", mailer.site_url("/gui-bai/theo-doi")))
        ids.append(mailer.queue(db, sub.email, f"Đã nhận bản thảo (mã {sub.code})", text, "submission_received", page).id)
    to = _editors(db)
    text, page = mailer.render(db, "Có bài gửi mới", [
        f"{sub.name} ({sub.email}) vừa gửi bài: {sub.title}", f"Mã tra cứu: {sub.code}",
    ], ("Mở bài gửi", mailer.site_url(f"/admin?muc=submissions&bai={sub.id}")))
    ids += [mailer.queue(db, a, f"Bài gửi mới: {sub.title[:150]}", text, "submission_new", page).id for a in to]
    return ids


def _editors(db: Session) -> list[str]:
    """Hộp thư nhận tin về bài gửi: SUBMISSION_NOTIFY_EMAILS, để trống thì mọi người xử lý được bài gửi."""
    to = [a.strip() for a in settings.submission_notify_emails.split(",") if a.strip()]
    return to or [u.email for u in db.scalars(select(User).where(User.is_active.is_(True), User.pending.is_(False)))
                  if u.can("submissions.decide")]


def _find_by_code(db: Session, ip: str, email: str, code: str) -> Submission:
    """Bài gửi theo email + mã tra cứu; sai thì tính vào giới hạn dò mã của địa chỉ IP."""
    track_limiter.check(ip)
    s = db.scalars(select(Submission).where(
        Submission.code == code.strip().upper(), Submission.email == email.strip().lower())).first()
    if not s:
        track_limiter.record(ip)
        raise HTTPException(404, "Không tìm thấy bài gửi với email và mã này")
    return s


@public_router.post("/submissions/revision")
async def submit_revision(request: Request, bg: BackgroundTasks, email: str = Form(...), code: str = Form(...),
                          note: str = Form(""), file: UploadFile = File(...), db: Session = Depends(get_db)):
    """Tác giả nộp bản sửa khi bài đang ở "Yêu cầu sửa": thay bản thảo hiện hành, giữ bản cũ, bài về Đang xét duyệt."""
    ip = client_ip(request)
    submit_limiter.check(ip)
    s = _find_by_code(db, ip, email, code)
    if s.status != "revision":
        raise HTTPException(409, "Bài này hiện không chờ bản sửa")
    note = note.strip()
    if len(note) > 2000:
        raise HTTPException(422, "Ghi chú tối đa 2000 ký tự")
    stored, path = await _store_manuscript(file, request)
    db.refresh(s)
    if s.status != "revision":  # bấm hai lần: lần trước đã nộp xong trong lúc tải tệp
        os.remove(path)
        raise HTTPException(409, "Bản sửa đã được nhận")
    s.old_files.append(SubmissionFile(file_path=s.file_path, file_name=s.file_name))
    s.file_path, s.file_name = stored, (file.filename or stored)[:300]
    add_history(s, "reviewing", f"Tác giả nộp bản sửa: {s.file_name}" + (f"\nGhi chú của tác giả: {note}" if note else ""))
    db.commit()
    submit_limiter.record(ip)
    try:
        text, page = mailer.render(db, "Tác giả đã nộp bản sửa", [
            f"{s.name} ({s.email}) vừa nộp bản sửa cho bài: {s.title}", f"Mã tra cứu: {s.code}",
        ], ("Mở bài gửi", mailer.site_url(f"/admin?muc=submissions&bai={s.id}")))
        ids = [mailer.queue(db, a, f"Bản sửa: {s.title[:150]}", text, "submission_revised", page).id for a in _editors(db)]
        db.commit()
        bg.add_task(mailer.deliver, ids)
    except Exception:  # noqa: BLE001 - thư hỏng không làm mất bản sửa đã lưu
        db.rollback()
        log.exception("Không tạo được thư báo bản sửa")
    return _track_dict(s)


class TrackIn(BaseModel):
    email: str
    code: str


def _track_dict(s: Submission) -> dict:
    return {
        "code": s.code, "title": s.title, "status": s.status, "status_label": SUBMISSION_STATUSES.get(s.status, s.status),
        "note": s.note_public, "can_revise": s.status == "revision", "max_mb": settings.max_submission_mb,
        "created_at": _dt(s.created_at), "updated_at": _dt(s.updated_at),
    }


@public_router.post("/submissions/track")
def track(body: TrackIn, request: Request, db: Session = Depends(get_db)):
    return _track_dict(_find_by_code(db, client_ip(request), body.email, body.code))


# ---------- ban biên tập ----------
OPEN_REVIEWS = ("invited", "accepted", "overdue")  # lượt phản biện chưa kết thúc


def review_summary(s: Submission) -> dict:
    """Đếm lượt phản biện. ready: đã có đánh giá, không còn ai đang phản biện, chờ ban biên tập quyết định."""
    waiting = [r for r in s.reviews if r.status in OPEN_REVIEWS]
    done = sum(r.status == "submitted" for r in s.reviews)
    return {"open": len(waiting), "submitted": done, "overdue": sum(r.due_date < date.today() for r in waiting),
            "ready": s.status == "in_review" and done > 0 and not waiting}


def sub_dict(s: Submission) -> dict:
    return {
        "id": s.id, "code": s.code, "name": s.name, "email": s.email, "organization": s.organization, "phone": s.phone,
        "field_name": s.field_name, "title": s.title, "abstract": s.abstract, "file_name": s.file_name,
        "status": s.status, "status_label": SUBMISSION_STATUSES.get(s.status, s.status),
        "next_statuses": [{"value": k, "label": SUBMISSION_STATUSES[k]} for k in SUBMISSION_TRANSITIONS.get(s.status, [])],
        "note_public": s.note_public, "note_internal": s.note_internal, "reviews": review_summary(s),
        "old_files": [{"id": f.id, "file_name": f.file_name, "replaced_at": _dt(f.replaced_at)} for f in s.old_files],
        "toc_entry": {
            "id": e.id, "slug": e.slug, "title": e.title, "page_label": e.page_label,
            "issue_id": e.issue_id, "issue_label": e.issue.label, "issue_published": e.issue.published,
        } if (e := s.toc_entry) else None,
        "created_at": _dt(s.created_at), "updated_at": _dt(s.updated_at),
    }


@admin_router.get("")
def list_submissions(status: str | None = None, db: Session = Depends(get_db)):
    q = select(Submission).options(selectinload(Submission.reviews), selectinload(Submission.old_files)).order_by(Submission.id.desc())
    if status:
        q = q.where(Submission.status == status)
    return [sub_dict(s) for s in db.scalars(q)]


@admin_router.get("/count")
def count_submissions(status: str = "new", db: Session = Depends(get_db)):
    """Số bài gửi theo trạng thái (mặc định: Mới nhận), cho số đếm cạnh mục "Bài gửi" trong menu quản trị."""
    return {"status": status, "count": db.scalar(select(func.count()).select_from(Submission).where(Submission.status == status)) or 0}


@admin_router.get("/{sid}")
def get_submission(sid: int, db: Session = Depends(get_db)):
    s = db.get(Submission, sid)
    if not s:
        raise HTTPException(404, "Không tìm thấy bài gửi")
    return sub_dict(s)


class SubUpdate(BaseModel):
    status: str | None = None
    note_public: str | None = None
    note_internal: str | None = None


@admin_router.put("/{sid}", dependencies=[DECIDE])
def update_submission(sid: int, body: SubUpdate, db: Session = Depends(get_db)):
    s = db.get(Submission, sid)
    if not s:
        raise HTTPException(404, "Không tìm thấy bài gửi")
    if body.status is not None and body.status != s.status:
        # mọi lần đổi trạng thái phải có ghi chú và vào lịch sử: dùng POST /submissions/{id}/decision
        raise HTTPException(422, "Đổi trạng thái bằng Quyết định biên tập (cần ghi chú)")
    if body.note_public is not None:
        s.note_public = body.note_public.strip() or None
    if body.note_internal is not None:
        s.note_internal = body.note_internal.strip() or None
    db.commit()
    return sub_dict(s)


class DecisionIn(BaseModel):
    status: str
    note: str  # nội bộ, vào lịch sử
    message: str = ""  # nội dung gửi tác giả; để trống = không gửi thư


@admin_router.post("/{sid}/decision")
def decide(sid: int, body: DecisionIn, request: Request, bg: BackgroundTasks, db: Session = Depends(get_db), user: User = DECIDE):
    """Quyết định biên tập: chuyển trạng thái theo SUBMISSION_TRANSITIONS, bắt buộc ghi chú, ghi lịch sử. Có message thì
    báo tác giả qua email và hiện ở trang tra cứu (kể cả khi chưa cấu hình SMTP)."""
    s = db.get(Submission, sid)
    if not s:
        raise HTTPException(404, "Không tìm thấy bài gửi")
    note = body.note.strip()
    if not note:
        raise HTTPException(422, "Vui lòng nhập ghi chú cho quyết định")
    if body.status not in SUBMISSION_STATUSES:
        raise HTTPException(422, "Trạng thái không hợp lệ")
    if body.status not in SUBMISSION_TRANSITIONS.get(s.status, []):
        frm, to = SUBMISSION_STATUSES.get(s.status, s.status), SUBMISSION_STATUSES[body.status]
        raise HTTPException(422, f"Không thể chuyển từ “{frm}” sang “{to}”")
    message = body.message.strip()
    if len(message) > 5000:
        raise HTTPException(422, "Nội dung gửi tác giả tối đa 5000 ký tự")
    add_history(s, body.status, note[:5000], user)
    label, row = SUBMISSION_STATUSES[body.status], None
    if message:
        s.note_public = message
        row = _queue_reply(db, s, f"Kết quả xử lý bài gửi (mã {s.code}): {label}", message)
    audit.note(request, f"{s.title[:200]} → {label}")
    db.commit()
    if row:
        bg.add_task(mailer.deliver, [row.id])
    return {**sub_dict(s), "email_status": row.status if row else None}


def _queue_reply(db: Session, s: Submission, subject: str, message: str) -> EmailOutbox:
    """Thư ban biên tập gửi tác giả."""
    link = ("Nộp bản sửa", mailer.site_url("/gui-bai/theo-doi")) if s.status == "revision" else (
        "Tra cứu bài gửi", mailer.site_url("/gui-bai/theo-doi"))
    text, page = mailer.render(db, "Thông báo về bài gửi", [
        f"Kính gửi {s.name},", message, f"Bài viết: {s.title}\nMã tra cứu: {s.code}",
    ], link)
    return mailer.queue(db, s.email, subject, text, "submission_reply", page,
                        meta={"submission_code": s.code, "message": message})


class EmailIn(BaseModel):
    subject: str
    message: str


def _mail_dict(r: EmailOutbox) -> dict:
    return {
        "id": r.id, "subject": r.subject, "message": (r.meta or {}).get("message", ""), "status": r.status,
        "status_label": EMAIL_STATUSES.get(r.status, r.status), "error": r.error,
        "created_at": _dt(r.created_at), "sent_at": _dt(r.sent_at),
    }


@admin_router.get("/{sid}/emails")
def list_emails(sid: int, db: Session = Depends(get_db)):
    """Các email đã gửi cho tác giả của bài này (mới nhất trước)."""
    s = db.get(Submission, sid)
    if not s:
        raise HTTPException(404, "Không tìm thấy bài gửi")
    rows = db.scalars(select(EmailOutbox).where(EmailOutbox.kind == "submission_reply", EmailOutbox.to_email == s.email)
                      .order_by(EmailOutbox.id.desc()))
    # so thêm mã bài: id bài đã xóa có thể được cấp lại
    return [_mail_dict(r) for r in rows if (r.meta or {}).get("submission_code") == s.code]


@admin_router.post("/{sid}/email", status_code=201)
def send_email(sid: int, body: EmailIn, request: Request, bg: BackgroundTasks, db: Session = Depends(get_db),
               user: User = DECIDE):
    """Gửi email thông báo cho tác giả. Chưa cấu hình SMTP thì thư chỉ lưu ở Hộp thư đi: trạng thái bài và phần
    tác giả thấy khi tra cứu không đổi."""
    s = db.get(Submission, sid)
    if not s:
        raise HTTPException(404, "Không tìm thấy bài gửi")
    subject, message = " ".join(body.subject.split()), body.message.strip()
    if not subject or len(subject) > 300:
        raise HTTPException(422, "Tiêu đề email cần từ 1 đến 300 ký tự")
    if not message or len(message) > 5000:
        raise HTTPException(422, "Nội dung email cần từ 1 đến 5000 ký tự")
    row = _queue_reply(db, s, subject, message)
    if mailer.configured(db):
        s.note_public = message
        add_history(s, "replied" if s.status == "new" else s.status, f"Gửi email cho tác giả: {subject}", user)
    audit.note(request, f"{s.email}: {subject}")
    db.commit()
    bg.add_task(mailer.deliver, [row.id])
    return {"email": _mail_dict(row), "submission": sub_dict(s)}


@admin_router.post("/{sid}/emails/{eid}/resend")
def resend_email(sid: int, eid: int, request: Request, bg: BackgroundTasks, db: Session = Depends(get_db),
                 user: User = DECIDE):
    """Gửi lại email chưa đi được (lỗi gửi, hoặc lúc đó chưa cấu hình SMTP)."""
    s = db.get(Submission, sid)
    if not s:
        raise HTTPException(404, "Không tìm thấy bài gửi")
    r = db.get(EmailOutbox, eid)
    if not r or r.kind != "submission_reply" or r.to_email != s.email or (r.meta or {}).get("submission_code") != s.code:
        raise HTTPException(404, "Không tìm thấy email của bài này")
    if r.status == "sent":
        raise HTTPException(409, "Email này đã được gửi")
    if not mailer.configured(db):
        raise HTTPException(409, "Máy chủ chưa cấu hình SMTP nên chưa gửi được")
    r.status, r.error = "pending", None
    if s.status == "new":  # lần gửi đầu chưa có SMTP nên chưa ghi nhận phản hồi
        s.note_public = (r.meta or {}).get("message") or s.note_public
        add_history(s, "replied", f"Gửi email cho tác giả: {r.subject}", user)
    audit.note(request, f"{s.email}: {r.subject}")
    db.commit()
    bg.add_task(mailer.deliver, [r.id])
    return {"email": _mail_dict(r), "submission": sub_dict(s)}


class TocEntryIn(BaseModel):
    issue_id: int
    field_id: int | None = None  # bỏ trống: tự khớp theo chuyên mục đề xuất của tác giả (nếu trùng tên)
    page_label: str = ""


@admin_router.post("/{sid}/toc-entry", status_code=201)
def add_to_toc(sid: int, body: TocEntryIn, db: Session = Depends(get_db), user: User = DECIDE):
    """Đưa bài Đã nhận đăng vào mục lục của một số CHƯA công bố: tạo sẵn dòng mục lục (tiêu đề, tác giả, chuyên mục),
    lưu liên kết và ghi lịch sử. Số trang, tóm tắt, toàn văn nhập tiếp ở mục lục của số."""
    s = db.get(Submission, sid)
    if not s:
        raise HTTPException(404, "Không tìm thấy bài gửi")
    if s.status != "accepted":
        raise HTTPException(409, "Chỉ đưa vào mục lục bài ở trạng thái “Đã nhận đăng”")
    if s.toc_entry:
        raise HTTPException(409, f"Bài đã có trong mục lục {s.toc_entry.issue.label}")
    issue = db.get(Issue, body.issue_id)
    if not issue:
        raise HTTPException(404, "Không tìm thấy số đặc san")
    if issue.published:
        raise HTTPException(409, "Chỉ đưa vào số chưa công bố; số đã công bố hãy thêm trực tiếp ở mục lục")
    if body.field_id is not None:
        field = db.get(Field, body.field_id)
        if not field:
            raise HTTPException(404, "Không tìm thấy chuyên mục")
    else:
        key = slugify(s.field_name) if s.field_name else ""
        field = next((f for f in db.scalars(select(Field)) if key and slugify(f.name) == key), None)
    base = (slugify(s.title) or "bai")[:280]  # chừa chỗ cho hậu tố -2, -3... trong giới hạn 300 ký tự
    slug, n = base, 2
    while db.scalars(select(TocEntry.id).where(TocEntry.slug == slug)).first():
        slug, n = f"{base}-{n}", n + 1
    order = (db.scalar(select(func.max(TocEntry.sort_order)).where(TocEntry.issue_id == issue.id)) or 0) + 1
    entry = TocEntry(slug=slug[:300], issue_id=issue.id, field_id=field.id if field else None, title=s.title[:600],
                     author=s.name[:300], page_label=body.page_label.strip()[:40], sort_order=order)
    db.add(entry)
    db.flush()
    s.toc_entry_id = entry.id
    add_history(s, s.status, f"Đưa vào mục lục {issue.label}" + (f", chuyên mục {field.name}" if field else ""), user)
    db.commit()
    db.refresh(s)
    return sub_dict(s)


@admin_router.get("/{sid}/history")
def get_history(sid: int, db: Session = Depends(get_db)):
    s = db.get(Submission, sid)
    if not s:
        raise HTTPException(404, "Không tìm thấy bài gửi")
    return [{
        "id": h.id, "from_status": h.from_status, "from_label": SUBMISSION_STATUSES.get(h.from_status or "", h.from_status),
        "to_status": h.to_status, "to_label": SUBMISSION_STATUSES.get(h.to_status, h.to_status), "note": h.note,
        "changed_by": h.changed_by, "changed_by_name": (h.user.full_name or h.user.email) if h.user else None,
        "changed_at": _dt(h.changed_at),
    } for h in s.history]


@admin_router.get("/{sid}/file")
def download_file(sid: int, old: int | None = None, db: Session = Depends(get_db)):
    """Tải bản thảo hiện hành; ?old=<id> là một bản cũ của chính bài này."""
    s = db.get(Submission, sid)
    f = s if s and old is None else next((x for x in s.old_files if x.id == old), None) if s else None
    path = os.path.join(settings.private_dir, os.path.basename(f.file_path)) if f else ""
    if not f or not os.path.isfile(path):
        raise HTTPException(404, "Không tìm thấy bản thảo")
    return FileResponse(path, filename=f.file_name)


@admin_router.delete("/{sid}", status_code=204, dependencies=[Depends(require("submissions.delete"))])
def delete_submission(sid: int, db: Session = Depends(get_db)):
    s = db.get(Submission, sid)
    if not s:
        raise HTTPException(404, "Không tìm thấy bài gửi")
    for f in [s, *s.old_files]:
        try:
            os.remove(os.path.join(settings.private_dir, os.path.basename(f.file_path)))
        except OSError:
            pass
    db.delete(s)
    db.commit()
