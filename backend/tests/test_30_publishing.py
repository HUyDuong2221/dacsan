"""Quy trình xuất bản: hẹn giờ công bố, lịch sử phiên bản, thư phản biện, quyết định kèm thư, bản sửa, Việc cần làm."""
from datetime import date, datetime, timedelta, timezone

import pytest

from app.db import SessionLocal
from app.models import EmailOutbox, Review
from app.security import reset_fails, submit_limiter
from app.services import scheduler
from helpers import A, DOCX, P, _due, _login, _new_submission
from test_10_email import FakeSMTP, _smtp_on

SOON = timedelta(hours=2)


def _later(delta=SOON):
    return (datetime.now(timezone.utc) + delta).isoformat()


def _mails(kind, to=None):
    with SessionLocal() as db:
        q = db.query(EmailOutbox).filter(EmailOutbox.kind == kind)
        return [(m.to_email, m.subject, m.body_text) for m in (q.filter(EmailOutbox.to_email == to) if to else q)]


@pytest.fixture()
def editor(client, auth):
    """Vai trò chỉ soạn, không được công bố."""
    perms = ["posts.manage", "issues.manage"]
    code = client.post(f"{A}/roles", headers=auth, json={"name": "Chỉ soạn T30", "permissions": perms}).json()
    client.post(f"{A}/users", headers=auth, json={"email": "soan30@t.vn", "password": "Mat-khau-30", "role": code["code"]})
    _, h = _login(client, "soan30@t.vn", "Mat-khau-30")
    yield h
    uid = next(u["id"] for u in client.get(f"{A}/users", headers=auth).json() if u["email"] == "soan30@t.vn")
    client.delete(f"{A}/users/{uid}", headers=auth)
    client.delete(f"{A}/roles/{code['id']}", headers=auth)


def test_schedule_post(client, auth, editor):
    url = f"{A}/posts"
    assert client.post(url, headers=auth, json={"title": "Hẹn quá khứ", "publish_at": _later(-SOON)}).status_code == 422
    assert client.post(url, headers=auth, json={"title": "Hẹn sai", "publish_at": "mai"}).status_code == 422
    post = client.post(url, headers=auth, json={"title": "Bài hẹn giờ T30", "publish_at": _later()}).json()
    pid = post["id"]
    assert post["publish_at"] and not post["published"]
    assert client.get(f"{P}/posts/{post['slug']}").status_code == 404
    # lưu lại form với giờ hẹn cũ thì không sao
    assert client.put(f"{url}/{pid}", headers=auth, json={"title": "Bài hẹn giờ T30", "publish_at": post["publish_at"]}).status_code == 200
    # người không có quyền công bố: không hẹn giờ được, không sửa/xóa được bài đã hẹn
    assert client.post(url, headers=editor, json={"title": "Lách quyền", "publish_at": _later()}).status_code == 403
    assert client.put(f"{url}/{pid}", headers=editor, json={"title": "Lách quyền"}).status_code == 403

    assert scheduler.publish_due() == 0  # chưa đến giờ
    assert scheduler.publish_due(datetime.now(timezone.utc) + SOON * 2) == 1
    assert client.get(f"{P}/posts/{post['slug']}").status_code == 200
    row = next(x for x in client.get(url, headers=auth).json() if x["id"] == pid)
    assert row["published"] and row["publish_at"] is None
    logs = client.get(f"{A}/audit-logs", headers=auth, params={"entity": "posts", "limit": 20}).json()["items"]
    assert any(x["action"] == "auto_publish" and "Bài hẹn giờ T30" in x["summary"] for x in logs)
    client.delete(f"{url}/{pid}", headers=auth)


def test_naive_time_is_vietnam_time(client, auth):
    d = (datetime.now(timezone.utc) + timedelta(days=2)).replace(hour=1, minute=0, second=0, microsecond=0)
    local = (d + timedelta(hours=7)).strftime("%Y-%m-%dT%H:%M")
    post = client.post(f"{A}/posts", headers=auth, json={"title": "Giờ Việt Nam", "publish_at": local}).json()
    assert datetime.fromisoformat(post["publish_at"]) == d
    # công bố ngay thì bỏ lịch hẹn
    assert client.put(f"{A}/posts/{post['id']}", headers=auth, json={"published": True}).json()["publish_at"] is None
    client.delete(f"{A}/posts/{post['id']}", headers=auth)


def test_scheduled_issue_hides_toc_and_notifies_once(client, auth, editor, monkeypatch):
    _smtp_on(monkeypatch)
    email = "nhantin30@mail.vn"
    client.post(f"{P}/subscribe", json={"email": email})
    from app.models import Subscriber
    with SessionLocal() as db:
        s = db.query(Subscriber).filter_by(email=email).first()
        s.confirmed = True
        db.commit()
    issue = client.post(f"{A}/issues", headers=auth, json={"number": 930, "published_at": "2026-12-31", "theme": "T30", "publish_at": _later()}).json()
    assert client.get(f"{P}/issues/{issue['slug']}").status_code == 404 and issue["notified_at"] is None
    entry = {"issue_id": issue["id"], "title": "Bài trong số hẹn giờ"}
    assert client.post(f"{A}/toc-entries", headers=editor, json=entry).status_code == 403
    assert client.post(f"{A}/toc-entries", headers=auth, json=entry).status_code == 201
    later = datetime.now(timezone.utc) + SOON * 2
    assert scheduler.publish_due(later) == 1 and scheduler.publish_due(later) == 0
    assert client.get(f"{P}/issues/{issue['slug']}").status_code == 200
    assert len([m for m in FakeSMTP.sent if m["To"] == email and "đã phát hành" in m["Subject"]]) == 1
    client.delete(f"{A}/issues/{issue['id']}", headers=auth)
    with SessionLocal() as db:
        db.query(Subscriber).filter_by(email=email).delete()
        db.commit()


def test_versions(client, auth):
    url = f"{A}/posts"
    pid = client.post(url, headers=auth, json={"title": "Bản 1", "body": "<p>một</p>"}).json()["id"]
    client.put(f"{url}/{pid}", headers=auth, json={"title": "Bản 2", "body": "<p>hai</p>"})
    client.put(f"{url}/{pid}", headers=auth, json={"title": "Bản 2", "body": "<p>hai</p>"})  # không đổi gì
    client.put(f"{url}/{pid}", headers=auth, json={"published": True})  # chỉ bật công bố
    vs = client.get(f"{url}/{pid}/versions", headers=auth).json()
    assert [v["title"] for v in vs] == ["Bản 1"] and vs[0]["replaced_by"]
    v = client.get(f"{url}/{pid}/versions/{vs[0]['id']}", headers=auth).json()
    assert v["data"]["body"] == "<p>một</p>"
    other = client.post(url, headers=auth, json={"title": "Bài khác"}).json()["id"]
    assert client.get(f"{url}/{other}/versions/{vs[0]['id']}", headers=auth).status_code == 404
    assert client.get(f"{url}/{pid}/versions").status_code == 401
    for i in range(35):
        client.put(f"{url}/{pid}", headers=auth, json={"title": f"Lần {i}"})
    assert len(client.get(f"{url}/{pid}/versions", headers=auth).json()) == 30
    for x in (pid, other):
        client.delete(f"{url}/{x}", headers=auth)
    assert client.get(f"{url}/{pid}/versions", headers=auth).json() == []


def test_review_mails(client, auth, monkeypatch):
    _smtp_on(monkeypatch)
    sub = _new_submission(client, auth, "Bài thử thư phản biện T30")
    base = f"{A}/submissions/{sub['id']}/reviews"
    body = {"reviewer_name": "TS. Thư", "reviewer_email": "thu30@uni.vn", "due_date": _due(10)}
    rv = client.post(base, headers=auth, json=body).json()
    assert rv["email_status"] == "pending"
    sent = [m.get_body(("plain",)).get_content() for m in FakeSMTP.sent if m["To"] == "thu30@uni.vn"]
    assert f"/phan-bien/{rv['token']}" in sent[0]
    (_, _, text), = _mails("review_invite", "thu30@uni.vn")
    assert "/phan-bien/***" in text and rv["token"] not in text  # gửi xong thì không giữ liên kết trong DB
    assert sub["name"] not in text and sub["email"] not in text and sub["code"] not in text  # phản biện kín
    client.post(f"{base}/{rv['id']}/remind", headers=auth)
    (_, _, text), = _mails("review_reminder", "thu30@uni.vn")
    assert "/phan-bien/" not in text and sub["name"] not in text
    # gửi lại thư mời: liên kết mới, liên kết cũ hết hiệu lực
    new = client.post(f"{base}/{rv['id']}/link", headers=auth, json={"send_email": True}).json()
    assert any(new["token"] in m.get_body(("plain",)).get_content() for m in FakeSMTP.sent if m["To"] == "thu30@uni.vn")
    with SessionLocal() as db:
        assert not db.query(EmailOutbox).filter(EmailOutbox.body_html.contains(new["token"])).count()
    assert client.get(f"{P}/reviews/{rv['token']}").status_code == 404
    # hủy lời mời
    assert client.post(f"{base}/{rv['id']}/cancel", headers=auth).json()["status"] == "cancelled"
    assert client.get(f"{P}/reviews/{new['token']}").status_code == 404
    assert client.get(f"{P}/reviews/{new['token']}/file").status_code == 404
    assert client.post(f"{base}/{rv['id']}/cancel", headers=auth).status_code == 409
    # không gửi thư khi người dùng bỏ chọn
    client.post(base, headers=auth, json={**body, "reviewer_email": "khongthu30@uni.vn", "send_email": False})
    assert not _mails("review_invite", "khongthu30@uni.vn")
    client.delete(f"{A}/submissions/{sub['id']}", headers=auth)


def test_auto_remind(client, auth, monkeypatch):
    sub = _new_submission(client, auth, "Bài thử tự nhắc hạn T30")
    base = f"{A}/submissions/{sub['id']}/reviews"
    rid = client.post(base, headers=auth, json={"reviewer_name": "TS. Nhắc", "reviewer_email": "nhac30@uni.vn", "due_date": _due(10)}).json()["id"]
    today = datetime.now(scheduler.VN)
    noon, night = today.replace(hour=12), today.replace(hour=2)

    def run(now=noon):
        monkeypatch.setattr(scheduler, "_last_remind", None)
        return scheduler.remind_due(now)

    def edit(**kw):
        with SessionLocal() as db:
            r = db.get(Review, rid)
            for k, v in kw.items():
                setattr(r, k, v)
            db.commit()

    now = datetime.now(timezone.utc)
    edit(due_date=date.today() + timedelta(days=2), invited_at=now - timedelta(days=12))
    assert run() == 0  # chưa cấu hình SMTP
    _smtp_on(monkeypatch)
    assert run(night) == 0
    assert run() == 1 and run() == 0  # sắp đến hạn: đúng một lần
    edit(due_date=date.today() - timedelta(days=1), last_reminded_at=now - timedelta(days=3))
    assert run() == 1 and run() == 0  # quá hạn: thêm đúng một lần
    assert client.get(base, headers=auth).json()[0]["reminder_count"] == 2
    client.delete(f"{A}/submissions/{sub['id']}", headers=auth)


def test_decision_mail_and_revision(client, auth):
    sub = _new_submission(client, auth, "Bài thử yêu cầu sửa T30")
    sid, key = sub["id"], {"email": sub["email"], "code": sub["code"]}
    dec = f"{A}/submissions/{sid}/decision"
    rev = f"{P}/submissions/revision"
    submit_limiter.reset()
    assert client.post(rev, data=key, files={"file": DOCX}).status_code == 409  # chưa được yêu cầu sửa
    n = len(_mails("submission_reply"))
    assert client.post(dec, headers=auth, json={"status": "reviewing", "note": "đủ hồ sơ"}).json()["email_status"] is None
    assert len(_mails("submission_reply")) == n
    r = client.post(dec, headers=auth, json={"status": "revision", "note": "nội bộ: yếu phần số liệu", "message": "Xin bổ sung bảng số liệu."}).json()
    assert r["email_status"] == "unconfigured"
    mail = _mails("submission_reply")[-1][2]
    assert "Xin bổ sung bảng số liệu." in mail and "yếu phần số liệu" not in mail
    t = client.post(f"{P}/submissions/track", json=key).json()
    assert t["can_revise"] and t["note"] == "Xin bổ sung bảng số liệu."

    assert client.post(rev, data={**key, "code": "SAI"}, files={"file": DOCX}).status_code == 404
    assert client.post(rev, data=key, files={"file": ("x.pdf", b"khong phai pdf", "application/pdf")}).status_code == 415
    ok = client.post(rev, data={**key, "note": "Đã thêm bảng 2"}, files={"file": ("ban-sua.docx", b"PK\x03\x04 ban sua", DOCX[2])})
    assert ok.status_code == 200 and ok.json()["status"] == "reviewing" and not ok.json()["can_revise"]
    assert client.post(rev, data=key, files={"file": DOCX}).status_code == 409  # bấm lần hai
    s = client.get(f"{A}/submissions/{sid}", headers=auth).json()
    assert s["file_name"] == "ban-sua.docx" and [f["file_name"] for f in s["old_files"]] == ["ban-thao.docx"]
    f = f"{A}/submissions/{sid}/file"
    assert client.get(f, headers=auth).content == b"PK\x03\x04 ban sua"
    assert client.get(f, headers=auth, params={"old": s["old_files"][0]["id"]}).content == DOCX[1]
    assert client.get(f, headers=auth, params={"old": 999999}).status_code == 404
    assert "Đã thêm bảng 2" in client.get(f"{A}/submissions/{sid}/history", headers=auth).json()[-1]["note"]
    assert any("Bản sửa" in m[1] for m in _mails("submission_revised"))
    client.delete(f"{A}/submissions/{sid}", headers=auth)
    submit_limiter.reset()


def test_dashboard(client, auth, editor):
    sub = _new_submission(client, auth, "Bài thử việc cần làm T30")
    rv = client.post(f"{A}/submissions/{sub['id']}/reviews", headers=auth,
                     json={"reviewer_name": "TS. Xong", "reviewer_email": "xong30@uni.vn", "due_date": _due()}).json()
    tasks = lambda: {t["key"]: t["count"] for t in client.get(f"{A}/dashboard", headers=auth).json()["tasks"]}  # noqa: E731
    before = tasks().get("sub_ready", 0)
    client.post(f"{P}/reviews/{rv['token']}/submit", json={"recommendation": "accept", "comments_author": "Bài viết tốt, nên đăng."})
    assert tasks()["sub_ready"] == before + 1
    pid = client.post(f"{A}/posts", headers=auth, json={"title": "Nháp T30"}).json()["id"]
    d = client.get(f"{A}/dashboard", headers=editor).json()
    assert d["pipeline"] is None and not d["tasks"]  # không có quyền xem bài gửi, người dùng, thư
    assert any(x["title"] == "Nháp T30" for x in d["drafts"])
    assert client.get(f"{A}/dashboard").status_code == 401
    client.delete(f"{A}/posts/{pid}", headers=auth)
    client.delete(f"{A}/submissions/{sub['id']}", headers=auth)
    reset_fails()
