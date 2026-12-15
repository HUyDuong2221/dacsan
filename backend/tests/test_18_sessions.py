"""Phiên đăng nhập phía máy chủ (bảng user_sessions): đăng xuất thu hồi token, hết hạn khi không hoạt động,
đổi/đặt lại mật khẩu và khóa tài khoản thì thu hồi phiên ở thiết bị khác."""
from datetime import datetime, timedelta, timezone

import jwt
from helpers import A, _login

from app.config import settings
from app.db import SessionLocal
from app.models import User, UserSession
from app.security import make_reset_token


def _user(client, auth, email, pw="phien-pass-1"):
    r = client.post(f"{A}/users", headers=auth, json={"email": email, "password": pw, "role": "editor"})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _sid(h):
    return jwt.decode(h["Authorization"][7:], settings.jwt_secret, algorithms=["HS256"])["sid"]


def _me(client, h):
    return client.get(f"{A}/auth/me", headers=h).status_code


def test_logout_revokes_token(client, auth):
    _user(client, auth, "ss1@t.vn")
    _, h = _login(client, "ss1@t.vn", "phien-pass-1")
    assert _me(client, h) == 200
    assert client.post(f"{A}/auth/logout", headers=h).status_code == 200
    assert _me(client, h) == 401  # token bị sao chép trước khi đăng xuất cũng không dùng được nữa


def test_token_without_session_rejected(client, auth):
    uid = _user(client, auth, "ss2@t.vn")
    now = datetime.now(timezone.utc)
    old = jwt.encode({"sub": str(uid), "iat": now, "exp": now + timedelta(hours=1)}, settings.jwt_secret, "HS256")
    assert _me(client, {"Authorization": f"Bearer {old}"}) == 401


def test_idle_timeout_and_touch(client, auth):
    _user(client, auth, "ss3@t.vn")
    _, h = _login(client, "ss3@t.vn", "phien-pass-1")
    sid = _sid(h)
    with SessionLocal() as db:  # 5 phút không hoạt động: vẫn còn phiên, last_seen được cập nhật
        db.get(UserSession, sid).last_seen = datetime.now(timezone.utc) - timedelta(minutes=5)
        db.commit()
    assert _me(client, h) == 200
    with SessionLocal() as db:
        seen = db.get(UserSession, sid).last_seen.replace(tzinfo=timezone.utc)
        assert datetime.now(timezone.utc) - seen < timedelta(minutes=1)
        db.get(UserSession, sid).last_seen = datetime.now(timezone.utc) - timedelta(minutes=settings.session_idle_minutes + 1)
        db.commit()
    r = client.get(f"{A}/auth/me", headers=h)
    assert r.status_code == 401 and "không thao tác" in r.json()["detail"]
    with SessionLocal() as db:
        assert db.get(UserSession, sid) is None


def test_change_password_ends_other_sessions(client, auth):
    _user(client, auth, "ss4@t.vn")
    _, h1 = _login(client, "ss4@t.vn", "phien-pass-1")
    _, h2 = _login(client, "ss4@t.vn", "phien-pass-1")
    r = client.post(f"{A}/auth/change-password", headers=h1, json={"old_password": "phien-pass-1", "new_password": "phien-pass-2"})
    assert r.status_code == 200
    assert _me(client, h1) == 200 and _me(client, h2) == 401


def test_reset_password_ends_all_sessions(client, auth):
    _user(client, auth, "ss5@t.vn")
    _, h = _login(client, "ss5@t.vn", "phien-pass-1")
    with SessionLocal() as db:
        tok = make_reset_token(db.query(User).filter(User.email == "ss5@t.vn").one())
    assert client.post(f"{A}/auth/reset-password", json={"token": tok, "password": "phien-pass-3"}).status_code == 200
    assert _me(client, h) == 401


def test_admin_password_or_lock_ends_sessions(client, auth):
    uid = _user(client, auth, "ss6@t.vn")
    _, h = _login(client, "ss6@t.vn", "phien-pass-1")
    assert client.put(f"{A}/users/{uid}", headers=auth, json={"full_name": "Đổi tên"}).status_code == 200
    assert _me(client, h) == 200  # sửa thông tin khác thì không đăng xuất
    assert client.put(f"{A}/users/{uid}", headers=auth, json={"password": "phien-pass-4"}).status_code == 200
    assert _me(client, h) == 401
    _, h = _login(client, "ss6@t.vn", "phien-pass-4")
    assert client.put(f"{A}/users/{uid}", headers=auth, json={"is_active": False}).status_code == 200
    client.put(f"{A}/users/{uid}", headers=auth, json={"is_active": True})
    assert _me(client, h) == 401  # mở khóa lại cũng không hồi sinh phiên cũ


def test_list_sessions_and_logout_others(client, auth):
    _user(client, auth, "ss7@t.vn")
    _, h1 = _login(client, "ss7@t.vn", "phien-pass-1")
    _, h2 = _login(client, "ss7@t.vn", "phien-pass-1")
    rows = client.get(f"{A}/auth/sessions", headers=h1).json()
    assert len(rows) == 2 and [r["current"] for r in rows] == [True, False]  # phiên đang dùng đứng đầu
    assert all("id" not in r for r in rows)
    assert client.post(f"{A}/auth/logout-others", headers=h1).json() == {"ended": 1}
    assert _me(client, h1) == 200 and _me(client, h2) == 401
    assert len(client.get(f"{A}/auth/sessions", headers=h1).json()) == 1
    logs = client.get(f"{A}/audit-logs", headers=auth, params={"q": "ss7@t.vn"}).json()
    items = logs["items"] if isinstance(logs, dict) else logs
    assert any(x.get("action") == "logout_others" for x in items)


def test_me_reports_idle_minutes(client, auth):
    assert client.get(f"{A}/auth/me", headers=auth).json()["idle_minutes"] == settings.session_idle_minutes
