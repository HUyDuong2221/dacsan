"""Bắt buộc xác thực hai lớp với tài khoản có quyền nhạy cảm (permissions.SENSITIVE), bật/tắt bằng REQUIRE_2FA.

conftest đặt REQUIRE_2FA=false cho admin dùng chung; các test ở đây bật lại bằng monkeypatch SAU khi admin đã tạo xong
tài khoản thử (lúc bật, chính admin dùng chung cũng bị chặn vì chưa bật 2FA)."""
import time

from helpers import A, _login

from app.config import settings
from app.services import totp

PW = "Hai-lop-2024"


def _user(client, auth, email, role):
    r = client.post(f"{A}/users", headers=auth, json={"email": email, "password": PW, "role": role})
    assert r.status_code == 201, r.text
    return _login(client, email, PW)[1]


def _code(secret):
    return totp._code(secret, int(time.time() // totp.STEP))


def test_admin_must_enable_2fa(client, auth, monkeypatch):
    h = _user(client, auth, "bat2fa@t.vn", "admin")
    monkeypatch.setattr(settings, "require_2fa", True)
    me = client.get(f"{A}/auth/me", headers=h).json()
    assert me["totp_required"] is True and me["totp_enabled"] is False
    # mọi chức năng bị chặn, kể cả khi gọi API bằng Bearer
    r = client.get(f"{A}/users", headers=h)
    assert r.status_code == 403 and r.json()["detail"]["totp_required"] is True
    assert client.get(f"{A}/issues", headers=h).status_code == 403
    # các thao tác tự phục vụ vẫn dùng được để cài 2FA
    assert client.get(f"{A}/auth/sessions", headers=h).status_code == 200
    secret = client.post(f"{A}/auth/totp-setup", headers=h, json={"password": PW}).json()["secret"]
    assert client.post(f"{A}/auth/totp-enable", headers=h, json={"code": _code(secret)}).status_code == 200
    assert client.get(f"{A}/users", headers=h).status_code == 200
    assert client.get(f"{A}/auth/me", headers=h).json()["totp_enabled"] is True
    # đã bắt buộc thì không tắt được
    r = client.post(f"{A}/auth/totp-disable", headers=h, json={"password": PW, "code": _code(secret)})
    assert r.status_code == 409 and "không tắt được" in r.json()["detail"]


def test_only_roles_with_sensitive_permission(client, auth, monkeypatch):
    r = client.post(f"{A}/roles", headers=auth, json={"name": "Quản lý tài khoản", "permissions": ["users.manage"]})
    assert r.status_code == 201, r.text
    h = _user(client, auth, "qltk@t.vn", r.json()["code"])
    he = _user(client, auth, "bientap2fa@t.vn", "editor")
    monkeypatch.setattr(settings, "require_2fa", True)
    # vai trò tự tạo có quyền nhạy cảm: bị bắt buộc như admin
    assert client.get(f"{A}/auth/me", headers=h).json()["totp_required"] is True
    assert client.get(f"{A}/users", headers=h).status_code == 403
    # biên tập viên (không có quyền nhạy cảm) không bị bắt buộc
    assert client.get(f"{A}/auth/me", headers=he).json()["totp_required"] is False
    assert client.get(f"{A}/issues", headers=he).status_code == 200


def test_switch_off(client, auth):
    h = _user(client, auth, "tat2fa@t.vn", "admin")
    assert settings.require_2fa is False
    assert client.get(f"{A}/auth/me", headers=h).json()["totp_required"] is False
    assert client.get(f"{A}/users", headers=h).status_code == 200
