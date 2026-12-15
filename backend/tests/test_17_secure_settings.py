"""Backend từ chối khởi động khi còn bí mật mặc định (trừ khi ALLOW_INSECURE_SECRETS=true ở máy dev)."""
import pytest

from app.config import Settings, enforce_secure_settings, insecure_settings

GOOD = dict(jwt_secret="a" * 16 + "Zq8vR2mK9xT4wB7n", admin_email="qt@x.vn", admin_password="Mat-khau-that-2026",
            database_url="postgresql+psycopg://dacsan:Rk29fhQ8sLm2@db:5432/dacsan")


def _s(**kw):
    return Settings(_env_file=None, **{**GOOD, **kw})


def test_good_settings_pass():
    assert insecure_settings(_s()) == []
    enforce_secure_settings(_s())


@pytest.mark.parametrize("kw, word", [
    (dict(jwt_secret="change-me-in-production"), "JWT_SECRET"),
    (dict(jwt_secret="doi-chuoi-ngau-nhien-dai-it-nhat-32-ky-tu"), "JWT_SECRET"),
    (dict(jwt_secret="ngan-qua"), "JWT_SECRET"),
    (dict(admin_password="admin12345"), "ADMIN_PASSWORD"),
    (dict(admin_password="doi-mat-khau-admin"), "ADMIN_PASSWORD"),
    (dict(admin_password="1234567"), "ADMIN_PASSWORD"),
    (dict(admin_password="qt@x.vn"), "ADMIN_PASSWORD"),
    (dict(database_url="postgresql+psycopg://dacsan:dacsan@db:5432/dacsan"), "POSTGRES_PASSWORD"),
    (dict(database_url="postgresql+psycopg://dacsan:doi-mat-khau-db@db:5432/dacsan"), "POSTGRES_PASSWORD"),
])
def test_defaults_are_refused(kw, word):
    s = _s(**kw)
    assert any(word in p for p in insecure_settings(s))
    with pytest.raises(RuntimeError, match=word):
        enforce_secure_settings(s)


def test_sqlite_has_no_db_password_check():
    assert insecure_settings(_s(database_url="sqlite:///x.db")) == []


def test_dev_override_only_warns():
    enforce_secure_settings(_s(jwt_secret="change-me-in-production", allow_insecure_secrets=True))


def test_message_does_not_leak_values():
    s = _s(jwt_secret="ngan-qua", admin_password="admin")
    assert all("ngan-qua" not in p and "admin" not in p.lower().replace("admin_password", "") for p in insecure_settings(s))
