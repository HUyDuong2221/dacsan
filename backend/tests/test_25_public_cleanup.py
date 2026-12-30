"""T2: công tắc trợ lý, ẩn thông tin mẫu ở chân trang, ẩn mục trống, đổi tên chuyên mục."""
from sqlalchemy import select

from app.config import settings
from app.db import SessionLocal
from app.models import Field, Issue, Setting, TocEntry
from helpers import A, P


def test_assistant_off_rejects_direct_calls(client, monkeypatch):
    monkeypatch.setattr(settings, "assistant_enabled", False)
    assert client.get(f"{P}/features").json()["assistant"] is False
    r = client.post(f"{P}/chat", json={"question": "chuyển đổi số"})
    assert r.status_code == 404 and "tạm tắt" in r.json()["detail"]
    assert client.get(f"{P}/search", params={"q": "chuyển đổi số"}).status_code == 200  # trang tìm kiếm không đổi

    monkeypatch.setattr(settings, "assistant_enabled", True)
    assert client.get(f"{P}/features").json()["assistant"] is True
    assert client.post(f"{P}/chat", json={"question": "chuyển đổi số"}).status_code == 200


def test_assistant_is_off_by_default():
    assert type(settings).model_fields["assistant_enabled"].default is False


def test_site_never_returns_placeholders(client):
    sample = {
        "contact": "[Số nhà, đường], phường [...], thành phố Đà Nẵng\nĐiện thoại: 0236 [......]\nSố 1 đường Thật\nEmail: [email]@dusta.org.vn",
        "license": "Giấy phép xuất bản số [.../GP-...] do [cơ quan cấp] cấp ngày [..../..../....]",
        "phone": "0236 [......]",
    }
    with SessionLocal() as db:
        assert not db.scalars(select(Setting).where(Setting.key.in_(sample))).first()  # seed mới không còn chữ mẫu
        db.add_all(Setting(key=k, value=v) for k, v in sample.items())
        db.commit()
    try:
        site = client.get(f"{P}/site").json()
        assert site["contact"] == "Số 1 đường Thật"
        assert site["license"] == "" and site["phone"] == ""
    finally:
        with SessionLocal() as db:
            for s in db.scalars(select(Setting).where(Setting.key.in_(sample))):
                db.delete(s)
            db.commit()


def test_research_flag_follows_published_articles(client):
    with SessionLocal() as db:
        marked = db.scalars(select(TocEntry).where(TocEntry.is_research.is_(True))).all()
        ids = [a.id for a in marked]
        for a in marked:
            a.is_research = False
        db.commit()
    try:
        assert client.get(f"{P}/features").json()["research"] is False
        assert client.get(f"{P}/research").status_code == 200  # URL vẫn hoạt động
    finally:
        with SessionLocal() as db:
            for i in ids:
                db.get(TocEntry, i).is_research = True
            db.commit()
    assert client.get(f"{P}/features").json()["research"] is bool(ids)


def test_renaming_a_field_moves_its_issues(client, auth):
    """Cách sửa "bềnh vững": đổi tên chuyên mục trong quản trị, các số đặc san đổi theo cùng lúc."""
    fid = client.post(f"{A}/fields", headers=auth, json={"name": "Phát triển bềnh vững", "sort_order": 99}).json()["id"]
    with SessionLocal() as db:
        issue = db.scalars(select(Issue)).first()
        iid, theme = issue.id, issue.theme
        issue.theme = "Phát triển bềnh vững"
        db.commit()
    try:
        assert client.put(f"{A}/fields/{fid}", headers=auth, json={"name": "Phát triển bền vững"}).status_code == 200
        with SessionLocal() as db:
            assert db.get(Issue, iid).theme == "Phát triển bền vững"
    finally:
        with SessionLocal() as db:
            db.get(Issue, iid).theme = theme
            db.delete(db.get(Field, fid))
            db.commit()
