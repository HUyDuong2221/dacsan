"""T3: một hồ sơ cho một lần gửi, kiểm tra nội dung tệp, lưu trước gửi sau, thư cho tác giả và ban biên tập."""
from sqlalchemy import delete, func, select

from app.config import settings
from app.db import SessionLocal
from app.models import EmailOutbox, Submission
from app.routers import submissions
from app.security import reset_fails
from helpers import A, DOCX, P, _form


def _post(client, data=None, file=DOCX):
    reset_fails()
    return client.post(f"{P}/submissions", data=data or _form(), files={"file": file})


def _count(title):
    with SessionLocal() as db:
        return db.scalar(select(func.count()).select_from(Submission).where(Submission.title == title))


def _cleanup(client, auth, *titles):
    for x in client.get(f"{A}/submissions", headers=auth).json():
        if x["title"] in titles:
            client.delete(f"{A}/submissions/{x['id']}", headers=auth)
    with SessionLocal() as db:
        db.execute(delete(EmailOutbox).where(EmailOutbox.kind.in_(["submission_received", "submission_new"])))
        db.commit()
    reset_fails()


def test_sending_twice_keeps_one_record(client, auth):
    title = "Bài gửi hai lần liên tiếp"
    data = _form(title=title, email="hailan@mail.vn")
    try:
        first, second = _post(client, data), _post(client, data)
        assert first.status_code == second.status_code == 201
        assert first.json()["code"] == second.json()["code"] and _count(title) == 1
        # tệp khác là bản sửa: hồ sơ mới
        other = _post(client, data, ("ban-sua.docx", DOCX[1] + b"sua", DOCX[2]))
        assert other.json()["code"] != first.json()["code"] and _count(title) == 2
        with SessionLocal() as db:
            n = db.scalar(select(func.count()).select_from(EmailOutbox).where(
                EmailOutbox.to_email == "hailan@mail.vn", EmailOutbox.kind == "submission_received"))
        assert n == 2  # lần gửi trùng không gửi thêm thư
    finally:
        _cleanup(client, auth, title)


def test_file_content_must_match_extension(client, auth):
    title = "Bài có tệp giả đuôi"
    for name, content in [("a.pdf", b"MZ\x90 chuong trinh"), ("a.docx", b"khong phai zip"), ("a.odt", b"<html>"), ("a.doc", b"PK\x03\x04")]:
        r = _post(client, _form(title=title), (name, content, "application/octet-stream"))
        assert r.status_code == 415 and "không đúng định dạng" in r.json()["detail"], name
    assert _count(title) == 0
    reset_fails()


def test_oversized_file_has_vietnamese_message(client, auth, monkeypatch):
    monkeypatch.setattr(settings, "max_submission_mb", 1)
    r = _post(client, _form(title="Bài quá nặng"), ("to.pdf", b"%PDF-1.4" + b"0" * (1024 * 1024), "application/pdf"))
    assert r.status_code == 413 and "vượt quá 1MB" in r.json()["detail"] and _count("Bài quá nặng") == 0
    reset_fails()


def test_record_survives_when_mail_step_fails(client, auth, monkeypatch):
    title = "Bài gửi khi bước email hỏng"

    def boom(*a, **k):
        raise RuntimeError("hỏng")

    monkeypatch.setattr(submissions, "_queue_new_submission", boom)
    try:
        r = _post(client, _form(title=title))
        assert r.status_code == 201 and r.json()["emailed"] is False and _count(title) == 1
    finally:
        _cleanup(client, auth, title)


def test_mail_content_and_notify_address(client, auth, monkeypatch):
    title = "Đánh giá chất lượng nước http://quang-cao.example/x sông Hàn"
    monkeypatch.setattr(settings, "submission_notify_emails", "toasoan@example.com")
    try:
        code = _post(client, _form(title=title, email="tg@mail.vn")).json()["code"]
        with SessionLocal() as db:
            rows = db.scalars(select(EmailOutbox).where(EmailOutbox.kind.in_(["submission_received", "submission_new"]),
                                                        EmailOutbox.body_text.contains(code))).all()
        by = {r.kind: r for r in rows}
        author = by["submission_received"]
        assert "Đánh giá chất lượng nước" in author.body_text and "sông Hàn" in author.body_text
        assert "quang-cao" not in author.body_text + author.body_html  # liên kết người gửi chèn vào không được phát tán
        assert "/gui-bai/theo-doi" in author.body_text
        assert by["submission_new"].to_email == "toasoan@example.com" and len(rows) == 2
    finally:
        _cleanup(client, auth, title)


def test_confirmation_mail_is_capped_per_address(client, auth):
    titles = [f"Bài số {i} cùng một hộp thư" for i in range(5)]
    try:
        for t in titles:
            assert _post(client, _form(title=t, email="nhieu@mail.vn")).status_code == 201
        with SessionLocal() as db:
            n = db.scalar(select(func.count()).select_from(EmailOutbox).where(
                EmailOutbox.to_email == "nhieu@mail.vn", EmailOutbox.kind == "submission_received"))
        assert n == submissions.CONFIRM_PER_DAY and all(_count(t) == 1 for t in titles)
    finally:
        _cleanup(client, auth, *titles)


def test_manuscript_is_not_public(client, auth):
    title = "Bài kiểm tra quyền tải bản thảo"
    try:
        _post(client, _form(title=title))
        sub = next(x for x in client.get(f"{A}/submissions", headers=auth).json() if x["title"] == title)
        with SessionLocal() as db:
            stored = db.get(Submission, sub["id"]).file_path
        client.cookies.clear()
        assert client.get(f"{A}/submissions/{sub['id']}/file").status_code == 401
        assert client.get(f"/media/{stored}").status_code == 404
    finally:
        _cleanup(client, auth, title)
