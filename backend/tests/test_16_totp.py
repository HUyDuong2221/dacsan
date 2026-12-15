"""Xác thực hai lớp TOTP: cài, đăng nhập cần mã, chống dùng lại mã, mã dự phòng, tắt, quản trị viên tắt hộ."""
import time

from helpers import A, _login

from app.db import SessionLocal
from app.models import User
from app.security import reset_fails
from app.services import totp

EMAIL, PW = "hailop@test.vn", "mat-khau-2fa"


def _code(secret, offset=0):
    return totp._code(secret, int(time.time() // totp.STEP) + offset)


def _last_step(email):
    with SessionLocal() as db:
        return db.query(User).filter(User.email == email).one().totp_last_step


def test_rfc6238_vector():
    # RFC 6238 phụ lục B (SHA1, khóa "12345678901234567890"), lấy 6 chữ số cuối
    import base64
    secret = base64.b32encode(b"12345678901234567890").decode()
    assert totp._code(secret, 59 // 30) == "287082"
    assert totp._code(secret, 1111111109 // 30) == "081804"


def test_totp_flow(client, auth):
    reset_fails()
    r = client.post(f"{A}/users", json={"email": EMAIL, "full_name": "Hai Lớp", "role": "editor", "password": PW}, headers=auth)
    assert r.status_code == 201, r.text
    uid = r.json()["id"]
    _, h = _login(client, EMAIL, PW)

    assert client.post(f"{A}/auth/totp-setup", json={"password": "sai"}, headers=h).status_code == 400
    d = client.post(f"{A}/auth/totp-setup", json={"password": PW}, headers=h).json()
    secret = d["secret"]
    assert d["uri"].startswith("otpauth://totp/") and "<svg" in d["qr_svg"]
    # chưa bật: đăng nhập vẫn chỉ cần mật khẩu
    assert _login(client, EMAIL, PW)[0].status_code == 200

    assert client.post(f"{A}/auth/totp-enable", json={"code": "000000" if _code(secret) != "000000" else "111111"},
                       headers=h).status_code == 400
    r = client.post(f"{A}/auth/totp-enable", json={"code": _code(secret)}, headers=h)
    assert r.status_code == 200
    backup = r.json()["backup_codes"]
    assert len(backup) == 10
    assert client.get(f"{A}/auth/me", headers=h).json()["totp_enabled"] is True

    # chỉ mật khẩu: 401 kèm mfa_required, không có cookie phiên
    r, _ = _login(client, EMAIL, PW)
    assert r.status_code == 401 and r.json()["detail"]["mfa_required"] is True and "set-cookie" not in r.headers
    # mã của bước đã dùng khi bật: bị từ chối (chống dùng lại); mã bước kế tiếp: được, và chỉ một lần
    used = _last_step(EMAIL)
    reset_fails()
    assert client.post(f"{A}/auth/login", json={"email": EMAIL, "password": PW, "otp": totp._code(secret, used)}).status_code == 401
    nxt = totp._code(secret, used + 1)
    assert client.post(f"{A}/auth/login", json={"email": EMAIL, "password": PW, "otp": nxt}).status_code == 200
    assert client.post(f"{A}/auth/login", json={"email": EMAIL, "password": PW, "otp": nxt}).status_code == 401

    # mã dự phòng: dùng được một lần
    reset_fails()
    assert client.post(f"{A}/auth/login", json={"email": EMAIL, "password": PW, "otp": backup[0]}).status_code == 200
    assert client.post(f"{A}/auth/login", json={"email": EMAIL, "password": PW, "otp": backup[0]}).status_code == 401
    assert client.get(f"{A}/auth/me", headers=h).json()["totp_backup_left"] == 9
    assert next(u for u in client.get(f"{A}/users", headers=auth).json() if u["id"] == uid)["totp_enabled"] is True

    # quản trị viên tắt hộ
    reset_fails()
    assert client.post(f"{A}/users/{uid}/totp-reset", headers=auth).status_code == 200
    assert _login(client, EMAIL, PW)[0].status_code == 200
    assert client.post(f"{A}/users/{uid}/totp-reset", headers=auth).status_code == 409


def test_totp_self_disable(client):
    reset_fails()
    _, h = _login(client, EMAIL, PW)
    secret = client.post(f"{A}/auth/totp-setup", json={"password": PW}, headers=h).json()["secret"]
    backup = client.post(f"{A}/auth/totp-enable", json={"code": _code(secret)}, headers=h).json()["backup_codes"]
    assert client.post(f"{A}/auth/totp-disable", json={"password": PW, "code": "123"}, headers=h).status_code == 400
    assert client.post(f"{A}/auth/totp-disable", json={"password": PW, "code": backup[1]}, headers=h).status_code == 200
    reset_fails()
    assert _login(client, EMAIL, PW)[0].status_code == 200
