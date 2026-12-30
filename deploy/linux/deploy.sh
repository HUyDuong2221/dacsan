#!/usr/bin/env bash
# Triển khai Đặc san KH&PT lên máy Linux KHÔNG dùng Docker (systemd).
#
# Cần cài sẵn (cho toàn hệ thống, không dùng nvm/pyenv trong thư mục cá nhân):
#   - Python 3.10–3.13 kèm venv      (Ubuntu: apt install python3 python3-venv)
#   - Node.js 20.9+ và npm              (https://nodejs.org hoặc NodeSource)
#   - PostgreSQL 13 trở lên          (Ubuntu: apt install postgresql postgresql-contrib)
#
# Tạo database một lần (mật khẩu phải trùng POSTGRES_PASSWORD trong deploy/linux/.env):
#   sudo -u postgres psql -c "CREATE USER dacsan WITH PASSWORD 'mat-khau-db';"
#   sudo -u postgres psql -c "CREATE DATABASE dacsan OWNER dacsan;"
#
# Chạy:      sudo bash deploy/linux/deploy.sh      (lần đầu tạo deploy/linux/.env rồi dừng để bạn sửa)
# Cập nhật:  git pull && sudo bash deploy/linux/deploy.sh
# Xem log:   journalctl -u dacsan-backend -f      /   journalctl -u dacsan-web -f
#
# Chưa có khi không dùng Docker: sao lưu/khôi phục trong trang quản trị (tự tắt). Cài sao lưu định kỳ bằng:
#   sudo bash deploy/linux/backup.sh install
# Quét mã độc chỉ bật khi tự cài clamd và đặt CLAMAV_HOST=127.0.0.1.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(dirname "$(dirname "$SCRIPT_DIR")")"
ENV_FILE="$SCRIPT_DIR/.env"
RUN_USER=dacsan

die() { echo "LỖI: $*" >&2; exit 1; }
step() { echo; echo "==> $*"; }

[ "$(id -u)" -eq 0 ] || die "Hãy chạy bằng sudo."

# ---------- cấu hình ----------
if [ ! -f "$ENV_FILE" ]; then
  secret="$(head -c 32 /dev/urandom | od -An -tx1 | tr -d ' \n')"
  umask 077
  cat > "$ENV_FILE" <<EOF
# Cấu hình triển khai không dùng Docker. Sửa các giá trị "doi-..." rồi chạy lại script.
POSTGRES_HOST=127.0.0.1
POSTGRES_PORT=5432
POSTGRES_USER=dacsan
POSTGRES_PASSWORD=doi-mat-khau-db
POSTGRES_DB=dacsan

JWT_SECRET=$secret
ADMIN_EMAIL=admin@example.com
ADMIN_PASSWORD=doi-mat-khau-admin
SEED_DEMO=false
ALLOW_REGISTER=false
# Phiên đăng nhập quản trị hết hạn sau chừng này phút không thao tác (mặc định 60)
SESSION_IDLE_MINUTES=60
# Số lần tải tệp lên tối đa của mỗi tài khoản trong 15 phút (mặc định 30). Mỗi ảnh chèn vào bài, kể cả ảnh trong tệp
# Word nhập vào, tính là một lần: tăng lên nếu biên tập viên hay đưa bài nhiều ảnh.
UPLOAD_LIMIT=30
# Tài khoản có quyền nhạy cảm (quản lý người dùng, vai trò, sao lưu, email) phải bật xác thực hai lớp mới dùng được
# trang quản trị. false = không bắt buộc (không khuyến nghị).
REQUIRE_2FA=true

WEB_PORT=3000
BACKEND_PORT=8000
# Địa chỉ website công khai, dùng tạo link trong email
# Để trống = http://localhost:<WEB_PORT>. Có tên miền thì bỏ dấu # và điền, vd. https://dacsan.example.vn
# SITE_URL=
# 1 nếu có nginx/Caddy phía trước ghi X-Forwarded-For; 0 nếu người dùng vào thẳng cổng web
FORWARDED_HOPS=0

# Email. Để trống SMTP_HOST thì thư chỉ lưu ở admin › Hộp thư đi, không gửi.
SMTP_HOST=
SMTP_PORT=587
SMTP_USER=
SMTP_PASSWORD=
SMTP_FROM=
SMTP_SECURITY=starttls
BACKUP_ALERT_EMAILS=
ASSISTANT_ENABLED=false
SEO_INDEXING=false
SEARCH_RATE_LIMIT=60
CHAT_RATE_LIMIT=30
SUBMISSION_NOTIFY_EMAILS=

CLAMAV_HOST=
CLAMAV_FAIL_OPEN=false

# Sao lưu định kỳ (backup script): ngày 1 = thứ Hai … 7 = Chủ nhật, 0 = hằng ngày
BACKUP_DIR=/var/backups/dacsan
BACKUP_DAY=7
BACKUP_AT=02:00
BACKUP_KEEP_DAYS=60

# Nơi cài chương trình và nơi lưu ảnh, PDF, bản thảo
APP_DIR=/opt/dacsan
DATA_DIR=/var/lib/dacsan
EOF
  echo "Đã tạo $ENV_FILE. Hãy sửa file này rồi chạy lại script."
  exit 0
fi

# Đọc KEY=VALUE theo nguyên văn (không "source" để mật khẩu có ký tự đặc biệt không bị shell diễn giải)
declare -A CFG
while IFS= read -r line || [ -n "$line" ]; do
  line="${line%$'\r'}"
  [[ "$line" =~ ^[[:space:]]*([A-Z_]+)=(.*)$ ]] && CFG[${BASH_REMATCH[1]}]="${BASH_REMATCH[2]}"
done < "$ENV_FILE"
cfg() { local v="${CFG[$1]:-}"; echo "${v:-${2:-}}"; }

for k in POSTGRES_PASSWORD JWT_SECRET ADMIN_EMAIL ADMIN_PASSWORD; do
  [ -n "$(cfg $k)" ] || die "Thiếu $k trong $ENV_FILE"
  [[ "$(cfg $k)" != doi-* ]] || die "Hãy đổi giá trị $k trong $ENV_FILE"
done

APP_DIR="$(cfg APP_DIR /opt/dacsan)"
DATA_DIR="$(cfg DATA_DIR /var/lib/dacsan)"
WEB_PORT="$(cfg WEB_PORT 3000)"
BACKEND_PORT="$(cfg BACKEND_PORT 8000)"
API_URL="http://127.0.0.1:$BACKEND_PORT"
[[ "$APP_DIR" == /*/* ]] || die "APP_DIR phải là đường dẫn tuyệt đối, ví dụ /opt/dacsan"
[[ "$DATA_DIR" == /*/* ]] || die "DATA_DIR phải là đường dẫn tuyệt đối, ví dụ /var/lib/dacsan"

# ---------- kiểm tra phần mềm ----------
step "Kiểm tra phần mềm"
for c in python3 node npm systemctl curl; do command -v "$c" >/dev/null || die "Chưa cài $c"; done
python3 -c 'import sys; sys.exit(0 if (3,10) <= sys.version_info[:2] <= (3,13) else 1)' || die "Cần Python 3.10–3.13"
node -e 'const [a,b]=process.versions.node.split(".").map(Number); process.exit(a>20||(a===20&&b>=9)?0:1)' || die "Cần Node.js 20.9 trở lên (khuyên dùng 22)"
NODE_BIN="$(readlink -f "$(command -v node)")"
[[ "$NODE_BIN" != /home/* && "$NODE_BIN" != /root/* ]] || die "Node.js đang nằm trong thư mục cá nhân ($NODE_BIN). Hãy cài cho toàn hệ thống."

# ---------- build frontend (bản đang chạy không bị ảnh hưởng) ----------
step "Build frontend"
(
  cd "$ROOT/frontend"
  npm ci
  rm -rf .next
  API_INTERNAL_URL="$API_URL" NEXT_TELEMETRY_DISABLED=1 npm run build   # địa chỉ backend được ghi cứng lúc build
)

# ---------- cài đặt ----------
step "Dừng dịch vụ cũ (nếu có)"
systemctl stop dacsan-web dacsan-backend 2>/dev/null || true

step "Tạo người dùng và thư mục"
id "$RUN_USER" >/dev/null 2>&1 || useradd --system --no-create-home --shell /usr/sbin/nologin "$RUN_USER"
mkdir -p "$APP_DIR/backend" "$DATA_DIR/media" "$DATA_DIR/private"
chown -R "$RUN_USER:$RUN_USER" "$DATA_DIR"
chmod 750 "$DATA_DIR/private"

step "Cài backend"
rm -rf "$APP_DIR/backend/app"
cp -r "$ROOT/backend/app" "$ROOT/backend/alembic.ini" "$ROOT/backend/requirements.txt" "$APP_DIR/backend/"
find "$APP_DIR/backend" -name __pycache__ -type d -prune -exec rm -rf {} +
[ -x "$APP_DIR/venv/bin/python" ] || python3 -m venv "$APP_DIR/venv"
"$APP_DIR/venv/bin/python" -m pip install --quiet --upgrade pip
"$APP_DIR/venv/bin/python" -m pip install --quiet -r "$APP_DIR/backend/requirements.txt"

step "Cài frontend"
rm -rf "$APP_DIR/web"
cp -r "$ROOT/frontend/.next/standalone" "$APP_DIR/web"
mkdir -p "$APP_DIR/web/.next"
cp -r "$ROOT/frontend/.next/static" "$APP_DIR/web/.next/static"
cp -r "$ROOT/frontend/public" "$APP_DIR/web/public"
mkdir -p "$APP_DIR/web/.next/cache"
chmod -R a+rX "$APP_DIR"
chown -R "$RUN_USER:$RUN_USER" "$APP_DIR/web/.next"

# ---------- biến môi trường (chỉ root đọc được) ----------
step "Ghi cấu hình dịch vụ"
mkdir -p /etc/dacsan
put() {  # ghi KEY="VALUE" đúng cú pháp EnvironmentFile của systemd
  local v="${2//\\/\\\\}"; v="${v//\"/\\\"}"
  printf '%s="%s"\n' "$1" "$v" >> "$3"
}
enc() { python3 -c 'import sys,urllib.parse; print(urllib.parse.quote(sys.argv[1], safe=""))' "$1"; }
DB_URL="postgresql+psycopg://$(enc "$(cfg POSTGRES_USER dacsan)"):$(enc "$(cfg POSTGRES_PASSWORD)")@$(cfg POSTGRES_HOST 127.0.0.1):$(cfg POSTGRES_PORT 5432)/$(cfg POSTGRES_DB dacsan)"

BE=/etc/dacsan/backend.env
install -m 600 /dev/null "$BE"
put DATABASE_URL "$DB_URL" "$BE"
for k in JWT_SECRET ADMIN_EMAIL ADMIN_PASSWORD SMTP_HOST SMTP_USER SMTP_PASSWORD SMTP_FROM CLAMAV_HOST; do put "$k" "$(cfg $k)" "$BE"; done
put SEED_DEMO "$(cfg SEED_DEMO false)" "$BE"
put ALLOW_REGISTER "$(cfg ALLOW_REGISTER false)" "$BE"
put SESSION_IDLE_MINUTES "$(cfg SESSION_IDLE_MINUTES 60)" "$BE"
put UPLOAD_LIMIT "$(cfg UPLOAD_LIMIT 30)" "$BE"
put REQUIRE_2FA "$(cfg REQUIRE_2FA true)" "$BE"
put FORWARDED_HOPS "$(cfg FORWARDED_HOPS 0)" "$BE"
put SMTP_PORT "$(cfg SMTP_PORT 587)" "$BE"
put SMTP_SECURITY "$(cfg SMTP_SECURITY starttls)" "$BE"
put BACKUP_ALERT_EMAILS "$(cfg BACKUP_ALERT_EMAILS)" "$BE"
put ASSISTANT_ENABLED "$(cfg ASSISTANT_ENABLED false)" "$BE"
put SEARCH_RATE_LIMIT "$(cfg SEARCH_RATE_LIMIT 60)" "$BE"
put CHAT_RATE_LIMIT "$(cfg CHAT_RATE_LIMIT 30)" "$BE"
put SEO_INDEXING "$(cfg SEO_INDEXING false)" "$BE"
put SUBMISSION_NOTIFY_EMAILS "$(cfg SUBMISSION_NOTIFY_EMAILS)" "$BE"
put CLAMAV_FAIL_OPEN "$(cfg CLAMAV_FAIL_OPEN false)" "$BE"
put SITE_URL "$(cfg SITE_URL "http://localhost:$WEB_PORT")" "$BE"
put MEDIA_DIR "$DATA_DIR/media" "$BE"
put PRIVATE_DIR "$DATA_DIR/private" "$BE"
# thư mục này cố ý không tạo: trang quản trị sẽ ẩn chức năng sao lưu (vốn cần container Docker)
put BACKUP_DIR "$DATA_DIR/backups-khong-dung" "$BE"

cat > /etc/systemd/system/dacsan-backend.service <<EOF
[Unit]
Description=Dac san KHPT - backend (FastAPI)
After=network.target postgresql.service

[Service]
User=$RUN_USER
WorkingDirectory=$APP_DIR/backend
EnvironmentFile=$BE
Environment=PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
# chỉ nghe trên localhost; giữ 1 tiến trình (bộ đếm giới hạn nằm trong bộ nhớ)
ExecStart="$APP_DIR/venv/bin/python" -m uvicorn app.main:app --host 127.0.0.1 --port $BACKEND_PORT
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

cat > /etc/systemd/system/dacsan-web.service <<EOF
[Unit]
Description=Dac san KHPT - web (Next.js)
After=network.target dacsan-backend.service

[Service]
User=$RUN_USER
WorkingDirectory=$APP_DIR/web
Environment=NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 HOSTNAME=0.0.0.0 PORT=$WEB_PORT API_INTERNAL_URL=$API_URL
ExecStart="$NODE_BIN" "$APP_DIR/web/server.js"
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

step "Khởi động dịch vụ"
systemctl daemon-reload
systemctl enable --quiet dacsan-backend dacsan-web
systemctl restart dacsan-backend dacsan-web

wait_for() {
  for _ in $(seq 1 60); do curl -fsS -o /dev/null "$1" 2>/dev/null && return 0; sleep 2; done
  return 1
}
wait_for "$API_URL/api/health" || die "Backend không khởi động được. Xem: journalctl -u dacsan-backend -n 50"
wait_for "http://127.0.0.1:$WEB_PORT/" || die "Web không khởi động được. Xem: journalctl -u dacsan-web -n 50"

echo
echo "Xong. Website: http://<địa-chỉ-máy>:$WEB_PORT   Quản trị: /admin"
echo "Nginx/Caddy phía trước: chuyển tiếp tới 127.0.0.1:$WEB_PORT, cho phép tải lên 50MB, rồi đặt FORWARDED_HOPS=1."
