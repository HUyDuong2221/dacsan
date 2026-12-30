"""Bộ câu kiểm thử trợ lý (T5). Câu 1–6 theo đặc tả; câu 7–10 chờ Ban biên tập chọn.

Trợ lý chỉ được bật trên máy chủ (ASSISTANT_ENABLED) khi đủ 10/10 câu đạt.
"""
import pytest

from app.config import settings
from app.db import SessionLocal
from app.models import Issue, TocEntry
from app.security import chat_limiter, reset_fails, search_limiter

from helpers import P, _form, DOCX

TARGET = "Chuyển đổi số để phát triển kinh tế địa phương"
NOISE = ["Vương Hữu Lễ - Dấu ấn một đời nghiên cứu ngôn ngữ", "Trụ sở báo Tiếng Dân: Vì sao từ Tourane phải chuyển ra Huế?"]
ROWS = [  # (số, tên bài, tác giả)
    (918, TARGET, "Nam Hoài"), (918, NOISE[0], "Minh Tứ"), (918, NOISE[1], "Võ Hà"),
    (918, "Một góc nhìn khác", "Nguyễn Hoài Nam"),
    (917, "Kinh nghiệm chuyển đổi số trong trường học", "Nam Hoài"),
    (913, "Chuyển đổi số trong ngành y tế", "Ngô Thị Kim Yến"),
    (903, "Chuyển đổi số - nhìn từ Đà Nẵng", "Nguyễn Quang Thanh"),
    (919, "Bí mật chuyển đổi số chưa công bố", "Nam Hoài"),
]


@pytest.fixture(scope="module", autouse=True)
def sample():
    with SessionLocal() as db:
        issues = {n: Issue(slug=f"tl-{n}", number=n, label=f"Số {n}", year=2030, theme="Thử", published=n != 919)
                  for n in sorted({r[0] for r in ROWS})}
        db.add_all(issues.values())
        db.flush()
        for i, (n, title, author) in enumerate(ROWS):
            db.add(TocEntry(slug=f"tl-bai-{i}", issue_id=issues[n].id, title=title, author=author, sort_order=i))
        db.commit()
    yield
    with SessionLocal() as db:
        for i in db.query(Issue).filter(Issue.number >= 900):
            db.delete(i)
        db.commit()


@pytest.fixture(autouse=True)
def fresh():
    reset_fails()
    yield
    reset_fails()


def ask(client, question, mode=""):
    return client.post(f"{P}/chat", json={"question": question, "mode": mode}).json()


def titles(rows):
    return [a["title"] for a in rows]


@pytest.mark.parametrize("q", ["chuyển đổi số", "chuyen doi so"])  # câu 1, 2
def test_keyword(client, q):
    r = ask(client, q)
    found = titles(r["articles"])
    assert TARGET in found[:3] and not set(found) & set(NOISE) and len(found) <= 5
    # cùng hàm và cùng thứ tự với trang Tìm kiếm, có liên kết sang đó
    s = client.get(f"{P}/search", params={"q": q}).json()
    assert titles(s["results"])[:5] == found and not set(titles(s["results"])) & set(NOISE)
    assert r["link"].startswith("/search?q=") and r["link_label"] == "Xem tất cả kết quả"


def test_author_flow(client):
    r = ask(client, "Tìm theo tác giả")  # câu 3
    assert r["expect"] == "author" and r["articles"] == [] and "tên tác giả" in r["answer"]
    r = ask(client, "Nam Hoài", "author")  # câu 4
    assert r["articles"] and {a["author"] for a in r["articles"]} == {"Nam Hoài"}
    assert r["link"] == "/search?author=Nam+Ho%C3%A0i"
    s = client.get(f"{P}/search", params={"author": "Nam Hoài"}).json()
    assert titles(s["results"]) == titles(r["articles"])
    r = ask(client, "Trần Không Có Thật", "author")  # câu 6: cho nhập lại
    assert r["articles"] == [] and r["expect"] == "author" and "Không tìm thấy" in r["answer"]
    assert ask(client, "tác giả Nam Hoài")["articles"]


def test_issue_number(client):  # câu 5 (số 17 của dữ liệu thử chính)
    r = ask(client, "Bài trong số 17")
    assert r["articles"] and len(r["articles"]) <= 5 and {a["issue"]["label"] for a in r["articles"]} == {"Số 17 (6-2026)"}
    assert r["link"] == "/search?issue=so-17-6-2026"
    for q in ("Bài trong số 919", "Bài trong số 555"):  # chưa công bố, không tồn tại
        r = ask(client, q)
        assert r["articles"] == [] and "không có hoặc chưa được công bố" in r["answer"]


def test_rules_and_no_result(client):
    assert ask(client, "Thể lệ gửi bài")["link"] == "/trang/the-le-gui-bai"
    r = ask(client, "vũ trụ song song lượng tử")
    assert r["articles"] == [] and "Không tìm thấy" in r["answer"]
    assert titles(ask(client, "Có bài nào về ngành y tế không?")["articles"]) == ["Chuyển đổi số trong ngành y tế"]


def test_never_shows_unpublished_or_submissions(client):
    client.post(f"{P}/submissions", data=_form(email="tl@mail.vn", title="Đề tài mật trong hồ sơ gửi"), files={"file": DOCX})
    for q in ("Đề tài mật trong hồ sơ gửi", "Bí mật chuyển đổi số chưa công bố"):
        assert ask(client, q)["articles"] == [] or "mật" not in str(ask(client, q)["articles"]).lower()
        assert "mật" not in str(client.get(f"{P}/search", params={"q": q}).json()["results"]).lower()
    assert "chưa công bố" not in str(ask(client, "Nam Hoài", "author")["articles"])


def test_rate_limits_come_from_settings():
    assert search_limiter.limit == settings.search_rate_limit and chat_limiter.limit == settings.chat_rate_limit
