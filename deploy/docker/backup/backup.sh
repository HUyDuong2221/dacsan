#!/bin/sh
# Sao lưu định kỳ Đặc san: DB (pg_dump -Fc) + media + private
#   -> /backups/dacsan-YYYYmmdd-HHMMSS.tar.gz (gồm db.dump, counts.txt = số bản ghi từng bảng, media/, private/)
# "backup.sh once": sao lưu một lần rồi thoát, mã thoát khác 0 khi lỗi (dùng trong scripts/sao-luu-ra-ngoai.sh).
# Chạy mỗi tuần một lần vào ngày BACKUP_DAY (1 = thứ Hai … 7 = Chủ nhật) lúc BACKUP_AT (giờ theo TZ).
# Máy tắt đúng giờ hẹn thì chạy bù khi bật lại; chạy lỗi thì thử lại sau 1 giờ.
# Mỗi bản sao lưu được kiểm tra ngay sau khi tạo: nạp thử db.dump vào một database tạm (rồi xóa) và đọc lại toàn bộ
# tệp nén. Không qua kiểm tra thì coi là sao lưu lỗi: tệp bị xóa, không dọn bản cũ.
# Sau mỗi lần sao lưu thành công, xóa các bản sao lưu cũ hơn BACKUP_KEEP_DAYS ngày (mặc định 60).
# Trang quản trị (Hệ thống > Sao lưu) ghi tệp /backups/.request để yêu cầu sao lưu ngay.
# Trạng thái lần chạy gần nhất: /backups/status.json. Hướng dẫn khôi phục: docs/SAO-LUU.md
# Khôi phục từ trang quản trị: backend ghi /backups/.restore (dòng 1 = mã yêu cầu là epoch giây, dòng 2 = tên bản
# sao lưu); trạng thái ghi ở /backups/restore-status.json (xem backend/app/services/restore.py).
set -u
OUT=/backups
DAY=${BACKUP_DAY:-7}
AT=${BACKUP_AT:-02:00}
KEEP_DAYS=${BACKUP_KEEP_DAYS:-60}
RETRY_SECONDS=3600
LOCK_WAIT=${BACKUP_LOCK_WAIT:-600}
QUEUE_SECONDS=600
DB=${POSTGRES_DB:-dacsan}
DB_NEW="${DB}_restore"   # database tạm để nạp bản sao lưu
DB_OLD="${DB}_old"       # database đang chạy, đổi tên ra trong lúc chuyển
DB_VERIFY="${DB}_verify" # database tạm để nạp thử mỗi bản sao lưu vừa tạo
export PGPASSWORD="${POSTGRES_PASSWORD:-}"
export PGHOST="${PGHOST:-db}"
export PGUSER="${POSTGRES_USER:-dacsan}"
export PGOPTIONS='--client-min-messages=warning'   # thông báo lỗi không lẫn các dòng NOTICE
mkdir -p "$OUT"

# Giá trị cấu hình sai thì dùng mặc định
case "$DAY" in [1-7]) ;; *) echo "[backup] BACKUP_DAY='$DAY' không hợp lệ, dùng 7"; DAY=7 ;; esac
case "$AT" in [01][0-9]:[0-5][0-9]|2[0-3]:[0-5][0-9]) ;; *) echo "[backup] BACKUP_AT='$AT' không hợp lệ, dùng 02:00"; AT=02:00 ;; esac
case "$KEEP_DAYS" in ''|0*|*[!0-9]*) echo "[backup] BACKUP_KEEP_DAYS='$KEEP_DAYS' không hợp lệ, dùng 60"; KEEP_DAYS=60 ;; esac
AT_NUM=$(printf '%s' "$AT" | tr -d ':')

status() { # ok(true|false) file size message
  msg=$(printf '%s' "$4" | tr -d '"\\' | tr '\n\r\t' '   ' | cut -c1-400)
  printf '{"time":"%s","ok":%s,"file":"%s","size":%s,"message":"%s"}\n' \
    "$(date +%Y-%m-%dT%H:%M:%S%z)" "$1" "$2" "$3" "$msg" > "$OUT/.status.tmp" && mv "$OUT/.status.tmp" "$OUT/status.json"
}

# Xóa bản sao lưu quá hạn (tính theo ngày trong tên tệp). Chỉ gọi sau khi vừa tạo xong một bản mới,
# nên sao lưu lỗi kéo dài cũng không làm mất các bản cũ.
prune() {
  cutoff=$(date -d "@$(($(date +%s) - KEEP_DAYS * 86400))" +%Y%m%d)
  for f in "$OUT"/dacsan-[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]-[0-9][0-9][0-9][0-9][0-9][0-9].tar.gz; do
    [ -f "$f" ] || continue
    day=${f##*/dacsan-}
    day=${day%%-*}
    if [ "$day" -lt "$cutoff" ]; then
      rm -f "$f"
      echo "[backup] xóa bản quá $KEEP_DAYS ngày: ${f##*/}"
    fi
  done
}

# Số bản ghi từng bảng, mỗi dòng "bảng số", để đối chiếu sau khi khôi phục.
count_rows() { # database
  tables=$(psql -d "$1" -v ON_ERROR_STOP=1 -qtA -c "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' AND table_type = 'BASE TABLE' ORDER BY 1") || return 1
  for t in $tables; do
    n=$(psql -d "$1" -v ON_ERROR_STOP=1 -qtA -c "SELECT count(*) FROM \"$t\"") || return 1
    echo "$t $n"
  done
}

# Nạp thử bản dump vào database tạm rồi xóa đi: bản sao lưu phải khôi phục được, không chỉ "tạo được tệp".
verify_dump() { # file counts_out
  dropdb --if-exists --force "$DB_VERIFY" && createdb -T template0 "$DB_VERIFY" &&
    pg_restore -d "$DB_VERIFY" --no-owner --exit-on-error "$1" &&
    [ "$(psql -d "$DB_VERIFY" -qtA -c "SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public'")" -gt 0 ] &&
    count_rows "$DB_VERIFY" > "$2"
  ok=$?
  dropdb --if-exists --force "$DB_VERIFY" || echo "[backup] chưa xóa được database $DB_VERIFY"
  return $ok
}

# Đọc lại toàn bộ tệp nén (gzip kiểm tra CRC) và xác nhận có đủ db.dump, media/, private/.
verify_archive() { # file list
  tar -tzf "$1" > "$2" && grep -qx 'db.dump' "$2" && grep -qx 'media/' "$2" && grep -qx 'private/' "$2"
}

run() { # [noprune]. Trong lúc có tệp .running, website hiện trang "đang bảo trì".
  # khóa: "backup.sh once" gọi từ ngoài không được chạy chồng lên lượt đang chạy (chung database nạp thử)
  waited=0
  until mkdir "$OUT/.lock" 2>/dev/null; do
    [ "$waited" -ge "$LOCK_WAIT" ] && { echo "[backup] đang có lượt sao lưu khác, bỏ qua"; return 1; }
    sleep 5; waited=$((waited + 5))
  done
  date +%s > "$OUT/.running"
  make_backup "$@"
  rc=$?
  rm -f "$OUT/.running"
  rmdir "$OUT/.lock"
  return $rc
}

make_backup() { # [noprune]: không dọn bản cũ (khi khôi phục, bản đang khôi phục có thể đã quá hạn)
  ts=$(date +%Y%m%d-%H%M%S)
  name="dacsan-$ts.tar.gz"
  work="$OUT/.work-$ts"
  mkdir -p "$work"
  echo "[backup] bắt đầu $name"
  if ! pg_dump -d "$DB" -Fc -f "$work/db.dump" 2>"$work/err"; then
    status false "" 0 "pg_dump lỗi: $(cat "$work/err")"
    rm -rf "$work"
    return 1
  fi
  if ! verify_dump "$work/db.dump" "$work/counts.txt" 2>"$work/err"; then
    status false "" 0 "Bản sao lưu cơ sở dữ liệu không nạp lại được: $(cat "$work/err")"
    rm -rf "$work"
    return 1
  fi
  if ! tar -czf "$OUT/.$name" -C "$work" db.dump counts.txt -C /data media private 2>"$work/err"; then
    status false "" 0 "Nén tệp lỗi: $(cat "$work/err")"
    rm -rf "$work" "$OUT/.$name"
    return 1
  fi
  if ! verify_archive "$OUT/.$name" "$work/list" 2>"$work/err"; then
    status false "" 0 "Tệp sao lưu vừa tạo đọc lại bị lỗi: $(cat "$work/err")"
    rm -rf "$work" "$OUT/.$name"
    return 1
  fi
  if ! mv "$OUT/.$name" "$OUT/$name"; then   # tên cuối chỉ xuất hiện khi tệp đã hoàn chỉnh
    status false "" 0 "Không đổi được tên tệp sao lưu"
    rm -rf "$work" "$OUT/.$name"
    return 1
  fi
  rm -rf "$work"
  size=$(wc -c < "$OUT/$name" | tr -d ' ')
  [ "${1:-}" = noprune ] || prune
  LAST_NAME=$name
  status true "$name" "$size" "Sao lưu thành công, đã nạp thử cơ sở dữ liệu và đọc lại tệp nén"
  echo "[backup] xong $name ($size byte)"
}

# Ngày (YYYY-MM-DD) của kỳ sao lưu gần nhất đã tới giờ
last_slot() {
  now=$(date +%s)
  back=$((($(date -d "@$now" +%u) - DAY + 7) % 7))
  if [ "$back" -eq 0 ] && [ "$(date -d "@$now" +%H%M)" -lt "$AT_NUM" ]; then back=7; fi
  date -d "@$((now - back * 86400))" +%F
}

# ---------- Khôi phục ----------

rstatus() { # state(running|swapping|swapped|failed) message
  msg=$(printf '%s' "$2" | tr -d '"\\' | tr '\n\r\t' '   ' | cut -c1-400)
  printf '{"id":"%s","state":"%s","file":"%s","safety":"%s","message":"%s","epoch":%s}\n' \
    "$R_ID" "$1" "$R_FILE" "$R_SAFETY" "$msg" "$(date +%s)" > "$OUT/.restore-status.tmp" &&
    mv "$OUT/.restore-status.tmp" "$OUT/restore-status.json"
  echo "[restore] $1: $msg"
}

rfield() { sed -n "s/.*\"$1\":\"\([^\"]*\)\".*/\1/p" "$OUT/restore-status.json" 2>/dev/null; }

sql() { psql -d postgres -v ON_ERROR_STOP=1 -qtA "$@"; }
allow_connections() { sql -c "ALTER DATABASE \"$DB\" WITH ALLOW_CONNECTIONS $1"; }
db_exists() { [ "$(sql -c "SELECT 1 FROM pg_database WHERE datname = '$1'")" = 1 ]; }

# Đổi database tạm thành database chính. Hai lệnh đổi tên nằm trong một giao dịch: hoặc đổi cả hai, hoặc không đổi gì.
swap_db() {
  allow_connections false || return 1
  sql -c "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '$DB' AND pid <> pg_backend_pid()" >/dev/null
  if printf 'BEGIN;\nALTER DATABASE "%s" RENAME TO "%s";\nALTER DATABASE "%s" RENAME TO "%s";\nCOMMIT;\n' \
    "$DB" "$DB_OLD" "$DB_NEW" "$DB" | sql; then
    return 0
  fi
  allow_connections true
  return 1
}

rfail() { # message: dừng lần khôi phục, database đang chạy giữ nguyên
  dropdb --if-exists --force "$DB_NEW" >/dev/null 2>&1
  rm -rf "$OUT/.restore-work" "$OUT/.restore-err"
  rstatus failed "$1"
  return 1
}

restore() { # dùng R_ID, R_FILE
  rdir="$OUT/.restore-work"
  rerr="$OUT/.restore-err"
  case "$R_FILE" in
    dacsan-[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]-[0-9][0-9][0-9][0-9][0-9][0-9].tar.gz) ;;
    *) R_FILE=""; rfail "Tên bản sao lưu không hợp lệ"; return 1 ;;
  esac
  rstatus running "Kiểm tra và giải nén bản sao lưu"
  [ -f "$OUT/$R_FILE" ] || { rfail "Không tìm thấy bản sao lưu"; return 1; }
  rm -rf "$rdir"; mkdir -p "$rdir"
  tar -xzf "$OUT/$R_FILE" -C "$rdir" 2>"$rerr" || { rfail "Giải nén lỗi (tệp hỏng hoặc hết dung lượng): $(cat "$rerr")"; return 1; }
  { [ -f "$rdir/db.dump" ] && [ -d "$rdir/media" ] && [ -d "$rdir/private" ]; } || { rfail "Bản sao lưu thiếu dữ liệu"; return 1; }

  rstatus running "Sao lưu hiện trạng trước khi khôi phục"
  run noprune || { rfail "Không sao lưu được hiện trạng nên đã dừng, chưa thay đổi gì"; return 1; }
  R_SAFETY=$LAST_NAME

  rstatus running "Nạp cơ sở dữ liệu vào bản tạm"
  { dropdb --if-exists --force "$DB_NEW" && dropdb --if-exists --force "$DB_OLD" &&
    createdb -T template0 "$DB_NEW" &&
    pg_restore -d "$DB_NEW" --no-owner --exit-on-error "$rdir/db.dump"; } 2>"$rerr" ||
    { rfail "Nạp cơ sở dữ liệu lỗi, dữ liệu đang chạy giữ nguyên: $(cat "$rerr")"; return 1; }

  # Chép tệp TRƯỚC khi đổi database: lỗi ở đây thì database vẫn nguyên. Chỉ thêm/ghi đè, không xóa tệp mới hơn.
  # Sau đó trả quyền sở hữu về chủ của thư mục gốc volume: backend chạy bằng user thường phải ghi được vào các tệp và
  # thư mục vừa chép, kể cả khi bản sao lưu được tạo lúc backend còn chạy bằng root.
  rstatus running "Chép ảnh, PDF và bản thảo"
  { mo=$(stat -c %u:%g /data/media) && po=$(stat -c %u:%g /data/private) &&
    cp -a "$rdir/media/." /data/media/ && cp -a "$rdir/private/." /data/private/ &&
    chown -R "$mo" /data/media && chown -R "$po" /data/private; } 2>"$rerr" ||
    { rfail "Chép tệp lỗi, cơ sở dữ liệu giữ nguyên: $(cat "$rerr")"; return 1; }

  rstatus swapping "Chuyển sang dữ liệu đã khôi phục"
  swap_db 2>"$rerr" || { rfail "Không đổi được database, dữ liệu đang chạy giữ nguyên: $(cat "$rerr")"; return 1; }
  rstatus swapped "Đang cập nhật cấu trúc dữ liệu"
  dropdb --if-exists --force "$DB_OLD" || echo "[restore] chưa xóa được database $DB_OLD"
  rm -rf "$rdir" "$rerr"
}

take_restore_request() {
  R_ID=$(sed -n 1p "$OUT/.restore" | tr -d '\r')
  R_FILE=$(sed -n 2p "$OUT/.restore" | tr -d '\r"\\')
  R_SAFETY=""
  case "$R_ID" in ''|*[!0-9]*) rm -f "$OUT/.restore"; return ;; esac
  if [ $(($(date +%s) - R_ID)) -gt "$QUEUE_SECONDS" ]; then
    rstatus failed "Yêu cầu đã quá hạn, hãy bấm Khôi phục lại"
    rm -f "$OUT/.restore"
    return
  fi
  rstatus running "Bắt đầu khôi phục"   # ghi trạng thái trước khi xóa yêu cầu để backend không mất dấu
  rm -f "$OUT/.restore"
  restore || true
}

# Container bị dừng giữa lúc khôi phục: xác định đã đổi database chưa rồi chốt trạng thái.
recover_restore() {
  state=$(rfield state)
  case "$state" in running|swapping) ;; *) return ;; esac
  until pg_isready -q -d postgres; do sleep 2; done
  R_ID=$(rfield id); R_FILE=$(rfield file); R_SAFETY=$(rfield safety)
  if [ "$state" = swapping ] && ! db_exists "$DB_NEW"; then
    rstatus swapped "Đang cập nhật cấu trúc dữ liệu"
  else
    allow_connections true
    rfail "Khôi phục bị gián đoạn, dữ liệu đang chạy giữ nguyên. Hãy thử lại."
  fi
}

if [ "${1:-}" = once ]; then
  run
  exit $?
fi

rm -rf "$OUT"/.work-* "$OUT"/.dacsan-*.tar.gz "$OUT"/.restore-work "$OUT"/.running "$OUT"/.lock 2>/dev/null  # dọn lần chạy dở (container bị dừng giữa chừng)
# Docker khởi động lại cả máy không chờ db sẵn sàng: chờ tối đa 1 phút để lượt chạy bù không lỗi oan
i=0; while [ $i -lt 30 ] && ! pg_isready -q -d postgres; do sleep 2; i=$((i + 1)); done
recover_restore || true
echo "[backup] chạy mỗi tuần vào ngày $DAY trong tuần (1=thứ Hai … 7=Chủ nhật) lúc $AT (${TZ:-UTC}), giữ $KEEP_DAYS ngày"
retry_at=0
while true; do
  [ -f "$OUT/.restore" ] && take_restore_request
  if [ -f "$OUT/.request" ]; then
    date +%s > "$OUT/.running"   # đánh dấu đang chạy trước khi xóa yêu cầu: trang bảo trì không bị chớp tắt
    rm -f "$OUT/.request"
    run || true
  fi
  slot=$(last_slot)
  if [ "$(cat "$OUT/.last-slot" 2>/dev/null)" != "$slot" ] && [ "$(date +%s)" -ge "$retry_at" ]; then
    if run; then
      echo "$slot" > "$OUT/.last-slot"
    else
      retry_at=$(($(date +%s) + RETRY_SECONDS))
    fi
  fi
  sleep 5
done
