"""Hồ sơ tác giả, bài liên quan, nguồn tin RSS, sitemap."""
import pytest

from app.config import settings
from app.services import authors
from helpers import A, P, _login


def test_split_and_key():
    assert authors.split_names("TS. Nguyễn Văn An, ThS. Trần B; Lê C và Phạm D & E F") == [
        "TS. Nguyễn Văn An", "ThS. Trần B", "Lê C", "Phạm D", "E F"]
    assert authors.split_names("Nguyễn A, ThS.") == ["Nguyễn A"] and authors.split_names("") == []
    assert authors.split_names("Đại học KHXH&NV") == ["Đại học KHXH&NV"]
    assert authors.key("PGS.TS. Hoà  Bình") == authors.key("Hòa Bình") == "hòa bình"
    assert authors.key("Lê Hùng") != authors.key("Lê Hưng")
    assert authors.bare("BS.CKII. Trịnh Mỹ Yến") == "Trịnh Mỹ Yến"
    assert authors.bare("Tsan Kim Lý") == "Tsan Kim Lý"  # chỉ bỏ học vị đứng riêng


@pytest.fixture()
def data(client, auth):
    """Hai số riêng của bài kiểm thử này, một số chưa công bố."""
    ids = []
    for n, pub in ((901, True), (902, False)):
        ids.append(client.post(f"{A}/issues", headers=auth, json={
            "number": n, "published_at": "2020-01-01", "theme": "T31", "published": pub}).json()["id"])

    def entry(issue, title, author):
        return client.post(f"{A}/toc-entries", headers=auth, json={
            "issue_id": ids[issue], "title": title, "author": author, "page_label": "tr. 5"}).json()
    rows = [entry(0, "Ứng dụng vệ tinh viễn thám ven biển", "TS. Tạ Thử Danh, Đồng Tác Giả"),
            entry(0, "Bản đồ vệ tinh viễn thám rừng Sơn Trà", "Người Khác T31"),
            entry(0, "Chuyện không liên quan gì cả", "Tạ Thử Danh"),
            entry(1, "Vệ tinh viễn thám chưa công bố", "Tạ Thử Danh")]
    yield rows
    for a in client.get(f"{A}/authors", headers=auth).json():
        client.delete(f"{A}/authors/{a['id']}", headers=auth)
    for i in ids:
        client.delete(f"{A}/issues/{i}", headers=auth)


def test_profile(client, auth, data):
    sug = {x["name"]: x["count"] for x in client.get(f"{A}/authors/suggestions", headers=auth).json()}
    assert sug["Tạ Thử Danh"] == 2 and sug["Đồng Tác Giả"] == 1
    assert client.get(f"{P}/authors").json() == [] and client.get(f"{P}/features").json()["authors"] is False
    r = client.post(f"{A}/authors", headers=auth, json={
        "name": " Tạ  Thử Danh ", "aliases": "Thử Danh\n\nThử Danh", "degree": "TS.", "bio": "<p>Tiểu sử</p><script>x</script>"})
    assert r.status_code == 201, r.text
    a = r.json()
    assert (a["name"], a["aliases"], a["slug"], a["published"]) == ("Tạ Thử Danh", "Thử Danh", "ta-thu-danh", False)
    assert "script" not in a["bio"]
    # chưa hiển thị: không có trang, tên trong bài chưa có liên kết, nhưng không gợi ý tạo nữa
    assert client.get(f"{P}/authors/{a['slug']}").status_code == 404
    assert client.get(f"{P}/articles/{data[0]['slug']}").json()["authors"][0]["slug"] is None
    assert "Tạ Thử Danh" not in {x["name"] for x in client.get(f"{A}/authors/suggestions", headers=auth).json()}

    client.put(f"{A}/authors/{a['id']}", headers=auth, json={"published": True})
    d = client.get(f"{P}/authors/{a['slug']}").json()
    assert {x["title"] for x in d["articles"]} == {data[0]["title"], data[2]["title"]}  # không lộ số chưa công bố
    assert [(x["name"], x["count"]) for x in client.get(f"{P}/authors").json()] == [("Tạ Thử Danh", 2)]
    assert client.get(f"{P}/articles/{data[0]['slug']}").json()["authors"] == [
        {"name": "TS. Tạ Thử Danh", "bare": "Tạ Thử Danh", "slug": "ta-thu-danh"}, {"name": "Đồng Tác Giả", "bare": "Đồng Tác Giả", "slug": None}]
    assert client.get(f"{P}/search", params={"q": "tạ thử danh"}).json()["authors"][0]["slug"] == "ta-thu-danh"
    # một tên chỉ thuộc một hồ sơ; liên kết javascript: bị chặn
    assert client.post(f"{A}/authors", headers=auth, json={"name": "ThS. Thử Danh"}).status_code == 409
    assert client.post(f"{A}/authors", headers=auth, json={"name": "X Y", "link": "javascript:alert(1)"}).status_code == 422
    assert client.post(f"{A}/authors", headers=auth, json={"name": "TS."}).status_code == 422


def test_permission(client, auth, data):
    assert client.get(f"{A}/authors/suggestions").status_code == 401
    client.post(f"{A}/users", headers=auth, json={"email": "ctv31@t.vn", "password": "Mat-khau-31", "role": "contributor"})
    _, h = _login(client, "ctv31@t.vn", "Mat-khau-31")
    assert client.get(f"{A}/authors/suggestions", headers=h).status_code == 403
    assert client.post(f"{A}/authors", headers=h, json={"name": "Lách Quyền"}).status_code == 403
    uid = next(u["id"] for u in client.get(f"{A}/users", headers=auth).json() if u["email"] == "ctv31@t.vn")
    client.delete(f"{A}/users/{uid}", headers=auth)


def test_related(client, data):
    d = client.get(f"{P}/articles/{data[0]['slug']}").json()
    assert d["related_by"] == "topic"
    assert {x["title"] for x in d["related"]} == {data[1]["title"], data[2]["title"]}  # cùng chủ đề, cùng tác giả
    assert client.get(f"{P}/articles/{data[1]['slug']}").json()["related"][0]["title"] == data[0]["title"]


def test_feed_and_sitemap(client, auth, data, monkeypatch):
    d = client.get(f"{P}/feed").json()
    assert 0 < len(d["items"]) <= 30 and [x["date"] for x in d["items"]] == sorted((x["date"] for x in d["items"]), reverse=True)
    assert not any("902" in x["title"] for x in d["items"])
    monkeypatch.setattr(settings, "seo_indexing", True)
    paths = {u["path"] for u in client.get(f"{P}/sitemap").json()["urls"]}
    assert "/tac-gia" not in paths
    client.post(f"{A}/authors", headers=auth, json={"name": "Tạ Thử Danh", "published": True})
    paths = {u["path"] for u in client.get(f"{P}/sitemap").json()["urls"]}
    assert {"/tac-gia", "/tac-gia/ta-thu-danh"} <= paths
