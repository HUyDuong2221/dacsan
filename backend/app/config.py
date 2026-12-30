import logging

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://dacsan:dacsan@db:5432/dacsan"
    jwt_secret: str = "change-me-in-production"
    jwt_hours: int = 12  # thời hạn tối đa của một phiên đăng nhập, dù vẫn hoạt động
    # Phiên không có request nào trong chừng này phút thì hết hạn (trang quản trị tự giữ phiên khi người dùng còn thao tác).
    session_idle_minutes: int = 60
    # Tài khoản có quyền nhạy cảm (người dùng, vai trò, sao lưu, email; xem permissions.SENSITIVE) phải bật xác thực hai lớp
    # mới dùng được các chức năng quản trị. false = không bắt buộc (không khuyến nghị).
    require_2fa: bool = True
    admin_email: str = "admin@example.com"
    admin_password: str = "admin12345"
    media_dir: str = "/data/media"
    private_dir: str = "/data/private"  # bản thảo gửi về: KHÔNG công khai
    max_submission_mb: int = 20
    max_upload_mb: int = 50
    # Số lần tải tệp lên tối đa của mỗi tài khoản trong 15 phút (kho media + "Tạo nội dung từ PDF"). Mỗi ảnh chèn vào
    # trình soạn thảo hay ảnh trong tệp Word nhập vào tính là một lần.
    upload_limit: int = 30
    seed_demo: bool = True
    # Cho phép tự đăng ký tài khoản quản trị (POST /auth/register, chờ duyệt). false = endpoint trả 404.
    allow_register: bool = False
    # Số proxy tin cậy phía trước backend có ghi IP vào X-Forwarded-For (Next.js rewrite / nginx). 0 = bỏ qua header.
    forwarded_hops: int = 1
    # Email (SMTP). Để trống smtp_host thì thư chỉ lưu ở Hộp thư đi, không gửi.
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""  # địa chỉ gửi, ví dụ dacsan@lhh.danang.gov.vn
    smtp_security: str = "starttls"  # starttls | ssl | none
    # Địa chỉ website công khai, dùng tạo link trong email (đặt lại mật khẩu, hủy đăng ký...)
    site_url: str = "http://localhost:3000"
    # Sitemap và thẻ canonical: chỉ bật khi đã chốt tên miền chính thức (SITE_URL).
    seo_indexing: bool = False
    # Quét mã độc tệp tải lên bằng ClamAV (clamd). Để trống clamav_host thì không quét.
    clamav_host: str = ""
    clamav_port: int = 3310
    clamav_fail_open: bool = False  # máy quét lỗi/chưa sẵn sàng: false = từ chối tệp (an toàn), true = vẫn nhận
    # Sao lưu: thư mục chứa bản sao lưu do container backup tạo (volume backups)
    # Nhận thư báo có bài gửi mới, cách nhau bằng dấu phẩy. Để trống: gửi cho mọi tài khoản có quyền xử lý bài gửi.
    submission_notify_emails: str = ""
    # Trợ lý Đặc san (nút chat và API /public/chat). Mặc định tắt; bật khi bộ câu kiểm thử đã đạt.
    assistant_enabled: bool = False
    search_rate_limit: int = 60  # số lượt tìm kiếm mỗi phút cho một địa chỉ IP
    chat_rate_limit: int = 30  # số câu hỏi trợ lý mỗi 5 phút cho một địa chỉ IP
    backup_dir: str = "/backups"
    # Nhận email khi sao lưu lỗi hoặc quá hạn, cách nhau bằng dấu phẩy. Để trống: không gửi (xem services/backup_alert.py).
    backup_alert_emails: str = ""
    # Chỉ compose dev đặt true: cho phép khởi động với JWT_SECRET/ADMIN_PASSWORD/mật khẩu DB mặc định.
    # KHÔNG đặt trên server: backend từ chối khởi động khi còn giá trị mặc định (xem insecure_settings()).
    allow_insecure_secrets: bool = False


settings = Settings()

# Giá trị mặc định trong code, compose dev và các file .env*.example: dùng trên server là lộ bí mật.
DEFAULT_SECRETS = {"change-me-in-production", "doi-chuoi-ngau-nhien-dai-it-nhat-32-ky-tu", "secret", "changeme"}
DEFAULT_PASSWORDS = {"admin", "admin12345", "doi-mat-khau-admin", "password", "12345678", "dacsan", "doi-mat-khau-db",
                     "postgres"}
MIN_JWT_SECRET = 32


def _placeholder(value: str, known: set[str]) -> bool:
    v = value.strip().lower()
    return not v or v in known or v.startswith("doi-") or "change-me" in v


def insecure_settings(s: Settings = settings) -> list[str]:
    """Các cấu hình còn giá trị mặc định/yếu (rỗng = ổn). Chỉ nêu tên biến, không in giá trị bí mật."""
    problems = []
    if _placeholder(s.jwt_secret, DEFAULT_SECRETS):
        problems.append("JWT_SECRET đang là giá trị mặc định/mẫu")
    elif len(s.jwt_secret) < MIN_JWT_SECRET:
        problems.append(f"JWT_SECRET quá ngắn (cần ít nhất {MIN_JWT_SECRET} ký tự)")
    if _placeholder(s.admin_password, DEFAULT_PASSWORDS):
        problems.append("ADMIN_PASSWORD đang là giá trị mặc định/mẫu")
    elif len(s.admin_password) < 8:
        problems.append("ADMIN_PASSWORD quá ngắn (cần ít nhất 8 ký tự)")
    elif s.admin_password.strip().lower() == s.admin_email.strip().lower():
        problems.append("ADMIN_PASSWORD trùng ADMIN_EMAIL")
    if s.database_url.startswith("postgresql"):
        from sqlalchemy.engine import make_url

        if _placeholder(make_url(s.database_url).password or "", DEFAULT_PASSWORDS):
            problems.append("POSTGRES_PASSWORD (mật khẩu trong DATABASE_URL) đang là giá trị mặc định/mẫu")
    return problems


def enforce_secure_settings(s: Settings = settings) -> None:
    """Gọi lúc khởi động: còn bí mật mặc định thì dừng hẳn, trừ khi ALLOW_INSECURE_SECRETS=true (compose dev)."""
    problems = insecure_settings(s)
    if not problems:
        return
    msg = ("Cấu hình không an toàn:\n  - " + "\n  - ".join(problems) +
           "\nSửa các biến này trong .env (tạo chuỗi ngẫu nhiên: openssl rand -hex 32) rồi khởi động lại. "
           "Lưu ý: đổi JWT_SECRET sẽ đăng xuất mọi người, phải nhập lại mật khẩu SMTP và cài lại xác thực hai lớp.")
    if s.allow_insecure_secrets:
        logging.getLogger("dacsan").warning("%s\n(Bỏ qua vì ALLOW_INSECURE_SECRETS=true; chỉ dùng cho máy dev.)", msg)
        return
    raise RuntimeError(msg)
