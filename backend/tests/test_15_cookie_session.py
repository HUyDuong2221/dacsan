"""Phiên đăng nhập bằng cookie HttpOnly (chống đánh cắp token qua XSS) + chống CSRF."""
from helpers import A, _login

from app.security import SESSION_COOKIE

CSRF = {"X-Requested-With": "dacsan"}
PROFILE = {"full_name": "Quản trị", "phone": "", "position": ""}


def _browser(cookie_client):
    r, _ = _login(cookie_client, "admin@test.vn", "secret-pass")
    assert r.status_code == 200
    return r


def test_login_sets_httponly_cookie(cookie_client):
    set_cookie = _browser(cookie_client).headers["set-cookie"].lower()
    assert SESSION_COOKIE in set_cookie and "httponly" in set_cookie
    assert "samesite=strict" in set_cookie and "path=/api" in set_cookie


def test_cookie_authenticates_reads_without_header(cookie_client):
    _browser(cookie_client)
    assert cookie_client.get(f"{A}/auth/me").status_code == 200


def test_cookie_write_requires_csrf_header(cookie_client):
    _browser(cookie_client)
    assert cookie_client.put(f"{A}/auth/me", json=PROFILE).status_code == 403
    assert cookie_client.put(f"{A}/auth/me", json=PROFILE, headers=CSRF).status_code == 200


def test_bearer_write_needs_no_csrf_header(client, auth):
    assert client.put(f"{A}/auth/me", json=PROFILE, headers=auth).status_code == 200


def test_logout_clears_cookie(cookie_client):
    _browser(cookie_client)
    assert cookie_client.post(f"{A}/auth/logout", headers=CSRF).status_code == 200
    assert cookie_client.get(f"{A}/auth/me").status_code == 401
