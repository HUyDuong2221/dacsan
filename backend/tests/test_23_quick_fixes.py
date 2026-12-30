"""Trợ lý tra cứu, giới hạn tần suất, email khi có bài gửi, dữ liệu sitemap, tổng số bài."""
from app.security import reset_fails
from app.services import chat_search
from helpers import A, DOCX, P, _form


class _E:
    field = None
    sort_order = 0

    def __init__(self, id, title, author=""):
        self.id, self.title, self.author = id, title, author
        self.issue = type("I", (), {"number": 1})


def _titles(entries, question):
    ask = chat_search.parse(question)
    return [e.title for e in chat_search.rank(entries, ask["words"], ask["accented"])]


def test_chat_matches_whole_words_with_tones():
    rows = [_E(1, "Chuyển đổi số để phát triển kinh tế"), _E(2, "Vương Hữu Lễ - Dấu ấn một đời nghiên cứu"),
            _E(3, "Ứng phó biến đổi khí hậu", "Trần Thị Hòa"), _E(4, "Sản xuất nông nghiệp")]
    assert _titles(rows, "chuyển đổi số") == [rows[0].title]
    assert _titles(rows, "chuyen doi so") == [rows[0].title]
    assert _titles(rows, "Có bài nào về biến đổi khí hậu?") == [rows[2].title]
    assert _titles(rows, "Trần Thị Hoà") == [rows[2].title]  # hai cách đặt dấu
    assert _titles(rows, "sản xuất") == [rows[3].title]
    assert _titles(rows, "vũ trụ") == []


def test_chat_issue_number_is_not_digital_transformation():
    assert chat_search.parse("Bài trong số 17")["number"] == 17
    assert chat_search.parse("chuyển đổi số 4.0")["number"] is None


def test_chat_endpoint(client):
    reset_fails()
    ask = lambda q: client.post(f"{P}/chat", json={"question": q}).json()
    newest = client.get(f"{P}/issues").json()["issues"][0]
    r = ask(f"Bài trong số {newest['number']}")
    assert r["link"] == f"/issues/{newest['slug']}" and {a["issue"]["slug"] for a in r["articles"]} <= {newest["slug"]}
    r = ask("Tìm theo tác giả")
    assert r["articles"] == [] and r["link"] == "/search"
    assert ask("Bài trong số 999")["articles"] == []
    reset_fails()


def test_rate_limits(client):
    reset_fails()
    codes = [client.post(f"{P}/chat", json={"question": "khoa học"}).status_code for _ in range(31)]
    assert codes == [200] * 30 + [429]
    codes = [client.get(f"{P}/search", params={"q": "khoa"}).status_code for _ in range(61)]
    assert codes == [200] * 60 + [429]
    reset_fails()


def test_submission_queues_emails_without_author_text(client, auth):
    reset_fails()
    title = "Tiêu đề không được lặp lại trong thư gửi tác giả"
    r = client.post(f"{P}/submissions", data=_form(email="moi@mail.vn", title=title), files={"file": DOCX}).json()
    assert r["emailed"] is False  # test không cấu hình SMTP
    mails = client.get(f"{A}/outbox", headers=auth, params={"q": "moi@mail.vn"}).json()["items"]
    assert [m["kind"] for m in mails] == ["submission_received"]
    body = client.get(f"{A}/outbox/{mails[0]['id']}", headers=auth).json()
    assert r["code"] in str(body) and title not in str(body)
    assert client.get(f"{A}/outbox", headers=auth, params={"kind": "submission_new"}).json()["total"] >= 1
    sid = next(x["id"] for x in client.get(f"{A}/submissions", headers=auth).json() if x["code"] == r["code"])
    assert client.delete(f"{A}/submissions/{sid}", headers=auth).status_code == 204
    reset_fails()


def test_sitemap_and_totals(client):
    d = client.get(f"{P}/sitemap").json()
    paths = {u["path"] for u in d["urls"]}
    newest = client.get(f"{P}/issues").json()["issues"][0]
    assert d["site_url"] and "/" in paths and f"/issues/{newest['slug']}" in paths
    assert client.get(f"{P}/issues").json()["article_total"] == client.get(f"{P}/home").json()["stats"]["article_count"]
