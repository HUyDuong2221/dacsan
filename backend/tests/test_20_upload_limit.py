"""Giới hạn số lần tải tệp lên theo tài khoản (UPLOAD_LIMIT lần / 15 phút), chung cho kho media và "Tạo nội dung từ PDF"."""
import pytest
from helpers import A, _login

from app.config import settings
from app.security import upload_limiter

PNG = ("anh.png", b"\x89PNG\r\n\x1a\n", "image/png")


@pytest.fixture
def small_limit(monkeypatch):
    upload_limiter.reset()
    monkeypatch.setattr(upload_limiter, "limit", 3)
    yield
    upload_limiter.reset()


def test_default_limit():
    assert settings.upload_limit == 30 and upload_limiter.limit == 30 and upload_limiter.window == 900


def test_upload_limit_per_account(client, auth, small_limit):
    for _ in range(3):
        assert client.post(f"{A}/upload", headers=auth, files={"file": PNG}).status_code == 200
    r = client.post(f"{A}/upload", headers=auth, files={"file": PNG})
    assert r.status_code == 429 and "15 phút" in r.json()["detail"]
    # cùng bộ đếm với "Tạo nội dung từ PDF", bị chặn trước khi nhận tệp
    r = client.post(f"{A}/pdf-articles/upload", headers=auth, files={"file": ("bai.pdf", b"%PDF-1.4", "application/pdf")})
    assert r.status_code == 429
    # tài khoản khác vẫn tải lên bình thường
    r = client.post(f"{A}/users", headers=auth, json={"email": "kho@t.vn", "password": "Anh-bai-2024", "role": "editor"})
    assert r.status_code == 201, r.text
    _, h = _login(client, "kho@t.vn", "Anh-bai-2024")
    assert client.post(f"{A}/upload", headers=h, files={"file": PNG}).status_code == 200
