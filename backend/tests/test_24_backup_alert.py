"""Cảnh báo qua email khi sao lưu lỗi hoặc quá hạn (T1)."""
import json
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select

from app.config import settings
from app.db import SessionLocal
from app.models import EmailOutbox
from app.services import backup_alert


def _status(tmp_path, ok, when=None, message="pg_dump lỗi"):
    when = when or datetime.now(timezone.utc)
    (tmp_path / "status.json").write_text(json.dumps(
        {"time": when.strftime("%Y-%m-%dT%H:%M:%S%z"), "ok": ok, "file": "", "size": 0, "message": message}), encoding="utf-8")


def _setup(monkeypatch, tmp_path, to="quantri@example.com"):
    monkeypatch.setattr(settings, "backup_dir", str(tmp_path))
    monkeypatch.setattr(settings, "backup_alert_emails", to)
    with SessionLocal() as db:
        db.execute(delete(EmailOutbox).where(EmailOutbox.kind == "backup_alert"))
        db.commit()


def _mails():
    with SessionLocal() as db:
        return db.scalars(select(EmailOutbox).where(EmailOutbox.kind == "backup_alert")).all()


def test_backup_failure_is_mailed_once(client, monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path, "a@example.com, b@example.com")
    _status(tmp_path, ok=False)
    backup_alert.check()
    backup_alert.check()  # cùng một lần lỗi: không gửi lại
    mails = _mails()
    assert sorted(m.to_email for m in mails) == ["a@example.com", "b@example.com"]
    assert "pg_dump lỗi" in mails[0].body_text


def test_stale_backup_is_mailed(client, monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    _status(tmp_path, ok=True, when=datetime.now(timezone.utc) - timedelta(days=9), message="ok")
    backup_alert.check()
    assert len(_mails()) == 1


def test_no_alert_when_fine_or_not_configured(client, monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    _status(tmp_path, ok=True, message="ok")
    backup_alert.check()
    assert not _mails()
    _setup(monkeypatch, tmp_path, to="")
    _status(tmp_path, ok=False)
    backup_alert.check()
    assert not _mails()
