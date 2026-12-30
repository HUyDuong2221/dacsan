#!/usr/bin/env bash
# Chép bản sao lưu mới nhất RA NGOÀI máy chủ. Chạy trên máy chủ (Docker), đặt cron hằng ngày:
#   0 6 * * *  DICH=saoluu@may-khac:/srv/dacsan /duong/dan/scripts/sao-luu-ra-ngoai.sh
#
#   bash scripts/sao-luu-ra-ngoai.sh          chép bản mới nhất đã có
#   bash scripts/sao-luu-ra-ngoai.sh --moi    tạo bản mới rồi chép (website bảo trì trong lúc sao lưu)
#
# Biến môi trường:
#   DICH        (bắt buộc) thư mục (ổ đĩa ngoài, ổ mạng đã gắn) hoặc user@may:/thu-muc (dùng ssh, scp có khóa sẵn)
#   COMPOSE     lệnh compose, mặc định: docker compose -f deploy/docker/docker-compose.server.yml
#   MAX_NGAY    bản mới nhất cũ hơn số ngày này thì coi là lỗi (mặc định 8)
#   ALERT_CMD   lệnh cảnh báo khi lỗi, nhận nội dung lỗi làm tham số, ví dụ một script gửi tin nhắn
#   LOG         tệp log (mặc định ~/dacsan-sao-luu.log)
#
# Bản sao lưu chứa bản thảo và thông tin cá nhân: tệp ở đích được đặt quyền 600; thư mục đích chỉ người quản trị đọc.
# Mã thoát khác 0 khi lỗi.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."

COMPOSE=${COMPOSE:-docker compose -f deploy/docker/docker-compose.server.yml}
MAX_NGAY=${MAX_NGAY:-8}
LOG=${LOG:-$HOME/dacsan-sao-luu.log}
work=""

log() { echo "$(date '+%F %T') $*" | tee -a "$LOG" >&2; }
fail() {
  log "LỖI: $*"
  [ -n "${ALERT_CMD:-}" ] && { $ALERT_CMD "Sao lưu Đặc san ra ngoài máy chủ bị lỗi: $*" || log "LỖI: lệnh cảnh báo cũng lỗi"; }
  exit 1
}
trap 'rc=$?; [ -n "$work" ] && rm -rf "$work"; exit $rc' EXIT
trap 'fail "lệnh thất bại ở dòng $LINENO"' ERR

[ -n "${DICH:-}" ] || fail "chưa đặt DICH (nơi chép bản sao lưu tới)"

if [ "${1:-}" = --moi ]; then
  $COMPOSE exec -T backup /usr/local/bin/backup.sh once >>"$LOG" 2>&1 || fail "không tạo được bản sao lưu mới (xem $LOG)"
fi

status=$($COMPOSE exec -T backup cat /backups/status.json) || fail "không đọc được trạng thái sao lưu"
case "$status" in *'"ok":true'*) ;; *) fail "lần sao lưu gần nhất bị lỗi: $status" ;; esac
name=$($COMPOSE exec -T backup sh -c 'cd /backups && ls -1 dacsan-*.tar.gz | sort | tail -n 1' | tr -d '\r')
[ -n "$name" ] || fail "chưa có bản sao lưu nào"
day=${name#dacsan-}; day=${day%%-*}
[ $(( ($(date +%s) - $(date -d "$day" +%s)) / 86400 )) -le "$MAX_NGAY" ] || fail "bản mới nhất ($name) cũ hơn $MAX_NGAY ngày"

sum=$($COMPOSE exec -T backup sha256sum "/backups/$name" | cut -d' ' -f1)
work=$(mktemp -d)
$COMPOSE cp "backup:/backups/$name" "$work/$name" >/dev/null 2>&1 || fail "không lấy được $name khỏi container"
[ "$(sha256sum "$work/$name" | cut -d' ' -f1)" = "$sum" ] || fail "$name bị sai lệch khi chép khỏi container"

case "$DICH" in
  *:*)  # máy khác qua ssh
    host=${DICH%%:*}; dir=${DICH#*:}
    ssh "$host" "umask 077; mkdir -p '$dir'"
    scp -q "$work/$name" "$host:$dir/.$name.part"
    remote=$(ssh "$host" "sha256sum '$dir/.$name.part'" | cut -d' ' -f1)
    [ "$remote" = "$sum" ] || fail "tệp ở máy đích sai lệch"
    ssh "$host" "chmod 600 '$dir/.$name.part' && mv '$dir/.$name.part' '$dir/$name'"
    ;;
  *)
    mkdir -p "$DICH"
    cp "$work/$name" "$DICH/.$name.part"
    [ "$(sha256sum "$DICH/.$name.part" | cut -d' ' -f1)" = "$sum" ] || fail "tệp ở đích sai lệch"
    chmod 600 "$DICH/.$name.part"
    mv "$DICH/.$name.part" "$DICH/$name"
    ;;
esac
log "Đã chép $name tới $DICH"
