"""Xác thực hai lớp (2FA) theo chuẩn TOTP (RFC 6238: HMAC-SHA1, bước 30 giây, 6 chữ số), dùng được với
Google Authenticator, Microsoft Authenticator, Authy...

- Khóa bí mật lưu mã hóa Fernet (khóa dẫn xuất từ JWT_SECRET, như mật khẩu SMTP). Đổi JWT_SECRET thì khóa cũ không
  giải mã được nữa: người dùng phải được tắt 2FA (quản trị viên, hoặc lệnh bên dưới) rồi bật lại.
- Mã dự phòng chỉ lưu sha256, mỗi mã dùng một lần.
- Chống dùng lại mã: lưu bước thời gian của mã TOTP đã dùng gần nhất (User.totp_last_step), mã cũ hơn bị từ chối.

Tắt 2FA khi không còn ai đăng nhập được (chạy trong container backend):
    python -m app.services.totp reset <email>
"""
import base64
import hashlib
import hmac
import io
import json
import secrets
import struct
import sys
import time
from urllib.parse import quote

from cryptography.fernet import Fernet, InvalidToken

from ..config import settings

ISSUER = "Đặc san KH&PT"
STEP = 30
DIGITS = 6
WINDOW = 1  # chấp nhận lệch ±1 bước (đồng hồ điện thoại lệch tới ~30 giây)
BACKUP_COUNT = 10


def _fernet() -> Fernet:
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(f"totp:{settings.jwt_secret}".encode()).digest()))


def new_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")


def encrypt(secret: str) -> str:
    return _fernet().encrypt(secret.encode()).decode()


def decrypt(enc: str | None) -> str | None:
    if not enc:
        return None
    try:
        return _fernet().decrypt(enc.encode()).decode()
    except InvalidToken:
        return None


def _code(secret: str, step: int) -> str:
    key = base64.b32decode(secret + "=" * (-len(secret) % 8), casefold=True)
    digest = hmac.new(key, struct.pack(">Q", step), hashlib.sha1).digest()
    off = digest[-1] & 0x0F
    n = struct.unpack(">I", digest[off:off + 4])[0] & 0x7FFFFFFF
    return str(n % 10 ** DIGITS).zfill(DIGITS)


def match_step(secret: str, code: str, after: int | None = None, now: float | None = None) -> int | None:
    """Bước thời gian khớp với mã (để lưu chống dùng lại), hoặc None. Bỏ qua các bước <= after."""
    code = "".join(code.split())
    if not (code.isdigit() and len(code) == DIGITS):
        return None
    cur = int((now if now is not None else time.time()) // STEP)
    for step in range(cur - WINDOW, cur + WINDOW + 1):
        if after is not None and step <= after:
            continue
        if hmac.compare_digest(_code(secret, step), code):
            return step
    return None


def otpauth_uri(secret: str, email: str) -> str:
    label = quote(f"{ISSUER}:{email}")
    return f"otpauth://totp/{label}?secret={secret}&issuer={quote(ISSUER)}&algorithm=SHA1&digits={DIGITS}&period={STEP}"


def qr_svg(uri: str) -> str:
    import segno

    buf = io.BytesIO()
    segno.make(uri, error="m").save(buf, kind="svg", scale=5, border=2, xmldecl=False)
    return buf.getvalue().decode()


def _hash_backup(code: str) -> str:
    return hashlib.sha256("".join(code.split()).replace("-", "").lower().encode()).hexdigest()


def new_backup_codes() -> tuple[list[str], str]:
    """(mã hiển thị một lần cho người dùng, JSON danh sách băm để lưu)."""
    alphabet = "abcdefghjkmnpqrstuvwxyz23456789"  # bỏ ký tự dễ nhầm (0/o, 1/l/i)
    codes = ["".join(secrets.choice(alphabet) for _ in range(8)) for _ in range(BACKUP_COUNT)]
    shown = [f"{c[:4]}-{c[4:]}" for c in codes]
    return shown, json.dumps([_hash_backup(c) for c in codes])


def use_backup(stored: str | None, code: str) -> str | None:
    """Mã dự phòng hợp lệ: trả JSON danh sách băm còn lại (đã bỏ mã vừa dùng). Sai: None."""
    try:
        hashes = json.loads(stored or "[]")
    except ValueError:
        return None
    h = _hash_backup(code)
    for i, x in enumerate(hashes):
        if hmac.compare_digest(x, h):
            return json.dumps(hashes[:i] + hashes[i + 1:])
    return None


def backup_left(stored: str | None) -> int:
    try:
        return len(json.loads(stored or "[]"))
    except ValueError:
        return 0


def disable(user) -> None:
    user.totp_enabled = False
    user.totp_secret = None
    user.totp_backup = None
    user.totp_last_step = None


def verify(user, code: str) -> bool:
    """Kiểm mã TOTP hoặc mã dự phòng của người dùng đã bật 2FA; cập nhật trạng thái (chưa commit)."""
    code = (code or "").strip()
    secret = decrypt(user.totp_secret)
    if secret:
        step = match_step(secret, code, after=user.totp_last_step)
        if step is not None:
            user.totp_last_step = step
            return True
    left = use_backup(user.totp_backup, code)
    if left is not None:
        user.totp_backup = left
        return True
    return False


if __name__ == "__main__":  # python -m app.services.totp reset <email>
    if len(sys.argv) != 3 or sys.argv[1] != "reset":
        sys.exit("Cách dùng: python -m app.services.totp reset <email>")
    from sqlalchemy import select

    from ..db import SessionLocal
    from ..models import User

    with SessionLocal() as db:
        u = db.scalars(select(User).where(User.email == sys.argv[2].strip().lower())).first()
        if not u:
            sys.exit("Không tìm thấy tài khoản")
        disable(u)
        db.commit()
        print(f"Đã tắt xác thực hai lớp cho {u.email}")
