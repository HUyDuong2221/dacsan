"""Thẻ chia sẻ và công tắc sitemap/canonical (T6)."""
from app.config import settings
from app.db import SessionLocal
from app.models import Issue, TocEntry

from helpers import P


def test_article_without_author_or_page_has_no_stray_punctuation(client):
    with SessionLocal() as db:
        issue = Issue(slug="so-thu-chia-se", number=929, label="Số 929", year=2030, theme="Thử", published=True,
                      cover_url="/media/covers/bia.jpg")
        db.add(issue)
        db.flush()
        db.add(TocEntry(slug="chia-se-khong-tac-gia", issue_id=issue.id, title="Bài không tác giả", author="", page_label=""))
        db.add(TocEntry(slug="chia-se-co-tac-gia", issue_id=issue.id, title="Bài có tác giả", author="Lê A", page_label="tr. 7"))
        db.commit()
    try:
        d = client.get(f"{P}/articles/chia-se-khong-tac-gia").json()
        assert d["description"] == "Bài không tác giả. Đặc san Khoa học & Phát triển thành phố Đà Nẵng, Số 929."
        assert d["citation"] == "Bài không tác giả (2030). Đặc san Khoa học & Phát triển thành phố Đà Nẵng, số 929."
        assert d["cover_url"] == "/media/covers/bia.jpg"
        d = client.get(f"{P}/articles/chia-se-co-tac-gia").json()
        assert d["description"] == "Bài có tác giả – Lê A. Đặc san Khoa học & Phát triển thành phố Đà Nẵng, Số 929, tr. 7."
        assert d["citation"].startswith("Lê A (2030). Bài có tác giả. ")
    finally:
        with SessionLocal() as db:
            db.delete(db.query(Issue).filter(Issue.number == 929).one())
            db.commit()


def test_seo_switch(client, monkeypatch):
    assert client.get(f"{P}/seo").json()["indexing"] is True
    assert client.get(f"{P}/sitemap").json()["urls"]
    monkeypatch.setattr(settings, "seo_indexing", False)
    assert client.get(f"{P}/seo").json()["indexing"] is False
    assert client.get(f"{P}/sitemap").json()["urls"] == []
