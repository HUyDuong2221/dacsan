#!/usr/bin/env bash
# Sao lưu định kỳ cho bản KHÔNG dùng Docker (Linux, systemd timer).
# Mỗi bản: dacsan-YYYYmmdd-HHMMSS.tar.gz gồm db.dump (pg_dump -Fc), media/, private/ (cùng định dạng bản Docker).
#
# Cài lịch (sau khi đã chạy deploy/linux/deploy.sh):  sudo bash deploy/linux/backup.sh install
# Sao lưu ngay:                                sudo systemctl start dacsan-backup
# Xem lịch / log:                              systemctl list-timers dacsan-backup.timer
#                                              journalctl -u dacsan-backup -n 50
# Gỡ lịch:                                     sudo systemctl disable --now dacsan-backup.timer
#
# Tùy chỉnh trong deploy/linux/.env rồi chạy lại "install":
#   BACKUP_DIR=/var/backups/dacsan   BACKUP_DAY=7 (1 = thứ Hai … 7 = Chủ nhật; 0 = hằng ngày)
#   BACKUP_AT=02:00                  BACKUP_KEEP_DAYS=60
#
# Bản sao lưu nằm CÙNG máy và chứa toàn bộ dữ liệu: hãy định kỳ chép sang nơi khác, giữ kín.
#
# KHÔI PHỤC (ghi đè dữ liệu đang chạy, làm cẩn thận):
#   sudo systemctl stop dacsan-web dacsan-backend
#   mkdir /root/khoi-phuc && sudo tar -xzf <bản sao lưu> -C /root/khoi-phuc
#   sudo -u postgres psql -c "ALTER DATABASE dacsan RENAME TO dacsan_cu;"
#   sudo -u postgres createdb -O dacsan dacsan
#   sudo cat /root/khoi-phuc/db.dump | sudo -u postgres pg_restore --no-owner --role=dacsan -d dacsan
#   sudo cp -a /root/khoi-phuc/media/. /var/lib/dacsan/media/
#   sudo cp -a /root/khoi-phuc/private/. /var/lib/dacsan/private/
#   sudo chown -R dacsan:dacsan /var/lib/dacsan
#   sudo systemctl start dacsan-backend dacsan-web
#   Kiểm tra website ổn rồi mới xóa database dacsan_cu và thư mục /root/khoi-phuc.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INSTALL_DIR=/usr/local/lib/dacsan-backup
# bản đã cài đọc backup.env nằm cạnh nó; chạy từ mã nguồn thì đọc deploy/linux/.env
ENV_FILE="$SCRIPT_DIR/backup.env"
[ -f "$ENV_FILE" ] || ENV_FILE="$SCRIPT_DIR/.env"

die() { echo "LỖI: $*" >&2; exit 1; }
[ -r "$ENV_FILE" ] || die "Không đọc được $ENV_FILE (hãy chạy deploy/linux/deploy.sh trước, và dùng sudo)"

declare -A CFG
while IFS= read -r line || [ -n "$line" ]; do
  line="${line%$'\r'}"
  [[ "$line" =~ ^[[:space:]]*([A-Z_]+)=(.*)$ ]] && CFG[${BASH_REMATCH[1]}]="${BASH_REMATCH[2]}"
done < "$ENV_FILE"
cfg() { local v="${CFG[$1]:-}"; echo "${v:-${2:-}}"; }

DATA_DIR="$(cfg DATA_DIR /var/lib/dacsan)"
BACKUP_DIR="$(cfg BACKUP_DIR /var/backups/dacsan)"
DAY="$(cfg BACKUP_DAY 7)"
AT="$(cfg BACKUP_AT 02:00)"
KEEP_DAYS="$(cfg BACKUP_KEEP_DAYS 60)"
[[ "$BACKUP_DIR" == /*/* ]] || die "BACKUP_DIR phải là đường dẫn tuyệt đối, ví dụ /var/backups/dacsan"
[[ "$BACKUP_DIR/" != "$DATA_DIR/"* ]] || die "BACKUP_DIR không được nằm trong DATA_DIR"
[[ "$DAY" =~ ^[0-7]$ ]] || die "BACKUP_DAY phải từ 0 đến 7"
[[ "$AT" =~ ^([01][0-9]|2[0-3]):[0-5][0-9]$ ]] || die "BACKUP_AT phải có dạng HH:MM"
[[ "$KEEP_DAYS" =~ ^[1-9][0-9]*$ ]] || die "BACKUP_KEEP_DAYS phải là số nguyên dương"

install_timer() {
  [ "$(id -u)" -eq 0 ] || die "Hãy chạy bằng sudo."
  command -v pg_dump >/dev/null || die "Không tìm thấy pg_dump (cài postgresql-client)"
  # chép sang thư mục chỉ root ghi được: lịch chạy bằng root không được trỏ vào mã nguồn người khác sửa được
  install -d -m 700 "$INSTALL_DIR"
  install -m 700 "${BASH_SOURCE[0]}" "$INSTALL_DIR/backup.sh"
  install -m 600 "$ENV_FILE" "$INSTALL_DIR/backup.env"

  local days=(Mon Tue Wed Thu Fri Sat Sun) calendar="*-*-* $AT:00"
  [ "$DAY" -eq 0 ] || calendar="${days[$((DAY - 1))]} *-*-* $AT:00"

  cat > /etc/systemd/system/dacsan-backup.service <<EOF
[Unit]
Description=Dac san KHPT - sao luu du lieu
After=postgresql.service

[Service]
Type=oneshot
ExecStart=/usr/bin/env bash $INSTALL_DIR/backup.sh run
EOF
  cat > /etc/systemd/system/dacsan-backup.timer <<EOF
[Unit]
Description=Dac san KHPT - lich sao luu

[Timer]
OnCalendar=$calendar
# máy tắt đúng giờ hẹn thì chạy bù khi bật lại
Persistent=true

[Install]
WantedBy=timers.target
EOF
  systemctl daemon-reload
  systemctl enable --quiet dacsan-backup.timer
  systemctl restart dacsan-backup.timer
  echo "Đã cài lịch sao lưu ($calendar), lưu vào $BACKUP_DIR. Chạy thử ngay..."
  systemctl start dacsan-backup.service || die "Sao lưu thử thất bại. Xem: journalctl -u dacsan-backup -n 50"
  ls -lh "$BACKUP_DIR"
}

run_backup() {
  umask 077
  command -v pg_dump >/dev/null || die "Không tìm thấy pg_dump"
  [ -d "$DATA_DIR/media" ] && [ -d "$DATA_DIR/private" ] || die "Không thấy media/ và private/ trong $DATA_DIR"
  mkdir -p "$BACKUP_DIR"
  local ts name
  ts="$(date +%Y%m%d-%H%M%S)"
  name="dacsan-$ts.tar.gz"
  WORK="$BACKUP_DIR/.work-$ts"
  PARTIAL="$BACKUP_DIR/.$name"
  mkdir "$WORK"
  trap 'rm -rf "$WORK" "$PARTIAL"' EXIT

  # database trước, tệp sau: tệp mới tải lên trong lúc sao lưu chỉ bị thừa, không bị thiếu
  PGPASSWORD="$(cfg POSTGRES_PASSWORD)" pg_dump -h "$(cfg POSTGRES_HOST 127.0.0.1)" -p "$(cfg POSTGRES_PORT 5432)" \
    -U "$(cfg POSTGRES_USER dacsan)" -d "$(cfg POSTGRES_DB dacsan)" -Fc -f "$WORK/db.dump" || die "pg_dump thất bại"

  local rc=0
  tar -czf "$PARTIAL" -C "$WORK" db.dump -C "$DATA_DIR" media private || rc=$?
  # GNU tar trả 1 khi tệp thay đổi trong lúc đọc (vẫn dùng được); từ 2 trở lên là lỗi
  [ "$rc" -le 1 ] || die "Nén tệp thất bại (mã $rc)"
  tar -tzf "$PARTIAL" >/dev/null || die "Tệp nén bị hỏng"
  mv "$PARTIAL" "$BACKUP_DIR/$name"   # tên cuối chỉ xuất hiện khi tệp đã hoàn chỉnh
  echo "Sao lưu thành công: $BACKUP_DIR/$name ($(wc -c < "$BACKUP_DIR/$name" | tr -d ' ') byte)"

  # chỉ dọn bản cũ sau khi đã có bản mới: sao lưu lỗi kéo dài cũng không làm mất bản cũ
  find "$BACKUP_DIR" -maxdepth 1 -type f -name 'dacsan-????????-??????.tar.gz' -mtime +"$KEEP_DAYS" -print -delete
}

case "${1:-}" in
  install) install_timer ;;
  run) run_backup ;;
  *) die "Cách dùng: sudo bash deploy/linux/backup.sh install | run" ;;
esac
