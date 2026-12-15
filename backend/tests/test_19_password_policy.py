"""Chính sách mật khẩu: ít nhất 8 ký tự, 3 trong 4 loại ký tự, không chứa tên tài khoản, không thuộc danh sách phổ biến.
Áp dụng ở mọi chỗ đặt mật khẩu; tài khoản có mật khẩu cũ chưa đạt vẫn đăng nhập được nhưng được nhắc đổi."""
import pytest
from helpers import A, _login

from app.db import SessionLocal
from app.models import User
from app.security import hash_password, make_reset_token, password_problem
from app.services.roles import role_by_code


@pytest.mark.parametrize("pw", ["Bien-tap1", "mat-khau-9", "MatKhau2026", "Mật khẩu số 9", "ĐẶC SAN 2026!", "a" * 20 + "B1"])
def test_good_passwords(pw):
    assert password_problem(pw, "nguoi.dung@t.vn") is None


@pytest.mark.parametrize("pw,why", [
    ("Ab1!", "ít nhất 8"),
    ("abcdefgh12", "3 trong 4"),       # chỉ chữ thường + số
    ("matkhau-dai", "3 trong 4"),      # chữ thường + ký tự đặc biệt
    ("ABCDEFGH", "3 trong 4"),
    ("P@ssw0rd", "phổ biến"),
    ("Admin@123", "phổ biến"),
    ("Hoang.Nam-2026", "tên tài khoản"),
    ("Ấ" * 30 + "a1", "quá dài"),       # 32 ký tự nhưng 92 byte (chữ "Ấ" chiếm 3 byte)
])
def test_bad_passwords(pw, why):
    assert why in (password_problem(pw, "hoang.nam@t.vn") or "")


def test_short_local_part_not_checked():
    assert password_problem("ann-Pass-1", "ann@t.vn") is None  # phần trước @ dưới 4 ký tự thì bỏ qua


def test_policy_on_every_password_endpoint(client, auth):
    weak = "matkhau-dai"
    r = client.post(f"{A}/users", headers=auth, json={"email": "cs1@t.vn", "password": weak, "role": "editor"})
    assert r.status_code == 422 and "3 trong 4" in r.json()["detail"]
    uid = client.post(f"{A}/users", headers=auth, json={"email": "cs1@t.vn", "password": "Chinh-sach1", "role": "editor"}).json()["id"]
    assert client.put(f"{A}/users/{uid}", headers=auth, json={"password": weak}).status_code == 422
    assert client.put(f"{A}/users/{uid}", headers=auth, json={"password": ""}).status_code == 200  # để trống = giữ nguyên

    _, h = _login(client, "cs1@t.vn", "Chinh-sach1")
    r = client.post(f"{A}/auth/change-password", headers=h, json={"old_password": "Chinh-sach1", "new_password": weak})
    assert r.status_code == 422
    with SessionLocal() as db:
        tok = make_reset_token(db.query(User).filter(User.email == "cs1@t.vn").one())
    assert client.post(f"{A}/auth/reset-password", json={"token": tok, "password": "P@ssw0rd"}).status_code == 422
    assert client.post(f"{A}/auth/reset-password", json={"token": tok, "password": "Chinh-sach2"}).status_code == 200

    r = client.post(f"{A}/auth/register", json={"email": "cs2@t.vn", "full_name": "Người Thử", "password": weak})
    assert r.status_code == 422


def test_weak_old_password_flagged_until_changed(client):
    with SessionLocal() as db:  # tài khoản tạo trước khi có chính sách, mật khẩu chỉ có chữ thường + ký tự đặc biệt
        db.add(User(email="cu@t.vn", password_hash=hash_password("mat-khau-cu"), role=role_by_code(db, "editor")))
        db.commit()
    r, h = _login(client, "cu@t.vn", "mat-khau-cu")
    assert r.status_code == 200
    assert client.get(f"{A}/auth/me", headers=h).json()["weak_password"] is True
    r = client.post(f"{A}/auth/change-password", headers=h, json={"old_password": "mat-khau-cu", "new_password": "Mat-khau-moi1"})
    assert r.status_code == 200
    assert client.get(f"{A}/auth/me", headers=h).json()["weak_password"] is False
    _, h2 = _login(client, "cu@t.vn", "Mat-khau-moi1")
    assert client.get(f"{A}/auth/me", headers=h2).json()["weak_password"] is False
