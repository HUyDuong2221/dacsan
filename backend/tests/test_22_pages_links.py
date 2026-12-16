"""Tệp đính kèm của trang nội dung, kiểm tra liên kết nhập tay, lọc năm khi tìm kiếm, nhãn nhật ký thao tác."""
import re

from app.main import app
from app.services.audit import ACTION_LABELS, ENTITY_LABELS, SKIP_SUFFIXES, classify

from helpers import A, P


def test_page_attachment(client, auth):
    pg = client.post(f"{A}/pages", headers=auth, json={
        "title": "Thể lệ thử", "content": "<p>Nội dung</p>", "attachment_url": " /media/the-le.pdf ", "published": True}).json()
    try:
        d = client.get(f"{P}/pages/{pg['slug']}").json()
        assert d["attachment_url"] == "/media/the-le.pdf"
        # gỡ tệp: chuỗi rỗng lưu thành null
        assert client.put(f"{A}/pages/{pg['id']}", headers=auth, json={"attachment_url": ""}).status_code == 200
        assert client.get(f"{P}/pages/{pg['slug']}").json()["attachment_url"] is None
        assert client.put(f"{A}/pages/{pg['id']}", headers=auth,
                          json={"attachment_url": "https://vb.example.vn/the-le.docx"}).status_code == 200
    finally:
        client.delete(f"{A}/pages/{pg['id']}", headers=auth)


def test_manual_links_reject_script_urls(client, auth):
    """Liên kết nhập tay hiện ra thành href ở trang công khai: chỉ nhận "/..." hoặc http(s)://."""
    for bad in ("javascript:alert(1)", " JavaScript:alert(1)", "data:text/html,x", "//evil.example"):
        r = client.post(f"{A}/pages", headers=auth, json={"title": "Trang xấu", "attachment_url": bad})
        assert r.status_code == 422, bad
        for field in ("url", "attachment_url"):
            r = client.post(f"{A}/activities", headers=auth, json={"title": "Hoạt động xấu", field: bad})
            assert r.status_code == 422, (field, bad)
    act = client.post(f"{A}/activities", headers=auth, json={
        "title": "Hoạt động có nguồn", "url": "http://nguon.example.vn/tin", "attachment_url": "/media/tl.docx"}).json()
    try:
        assert act["url"] == "http://nguon.example.vn/tin" and act["attachment_url"] == "/media/tl.docx"
        assert client.put(f"{A}/activities/{act['id']}", headers=auth, json={"url": ""}).json()["url"] is None
    finally:
        client.delete(f"{A}/activities/{act['id']}", headers=auth)


def test_search_year_out_of_range(client):
    assert client.get(f"{P}/search", params={"year": "99999999999999999999"}).status_code == 422
    assert client.get(f"{P}/search", params={"year": 0}).status_code == 422
    assert client.get(f"{P}/search", params={"year": 2026}).status_code == 200


def test_every_admin_write_has_audit_labels():
    """Mỗi thao tác ghi dưới /api/v1/admin phải có nhãn tiếng Việt trong nhật ký (thêm route mới thì thêm nhãn)."""
    missing = []
    for route in app.routes:
        path = getattr(route, "path", "")
        if not path.startswith(A + "/") or path.endswith(SKIP_SUFFIXES):
            continue
        for method in getattr(route, "methods", set()) & {"POST", "PUT", "PATCH", "DELETE"}:
            real = re.sub(r"\{\w*id\}", "7", path)
            real = re.sub(r"\{\w+\}", "x", real)
            action, entity, _ = classify(method, real, 200)
            if entity not in ENTITY_LABELS or action not in ACTION_LABELS:
                missing.append(f"{method} {path} -> {entity}/{action}")
    assert not missing, missing
