#!/usr/bin/env bash
# Khôi phục THỬ một bản sao lưu vào database tạm, đối chiếu số bản ghi, mở thử một PDF và một bản thảo, rồi xóa.
# Không kết nối tới database nào đang chạy: script tự tạo container PostgreSQL mới, không có mạng.
#
#   bash scripts/khoi-phuc-thu.sh <dacsan-....tar.gz> [--dich dacsan-thu-ten] [--giu]
#
#   --dich   tên container/volume tạm. Chỉ nhận tên bắt đầu bằng "dacsan-thu-" và chưa tồn tại: trỏ vào database
#            thật (hay bất kỳ thứ gì đã có) thì script từ chối.
#   --giu    giữ lại container tạm và thư mục giải nén để xem (tự xóa sau, chúng chứa dữ liệu cá nhân)
#
# Khôi phục THẬT: xem docs/KHOI-PHUC.md. Mã thoát: 0 đạt, 1 không khớp hoặc lỗi, 3 đích bị từ chối.
set -euo pipefail
umask 077
repo=$(cd "$(dirname "$0")/.." && pwd)

archive="" dich="dacsan-thu-$(date +%s)" giu=0
while [ $# -gt 0 ]; do
  case "$1" in
    --dich) dich=${2:?thiếu tên sau --dich}; shift 2 ;;
    --giu) giu=1; shift ;;
    *) archive=$1; shift ;;
  esac
done

refuse() { echo "TỪ CHỐI: $*" >&2; exit 3; }
[[ "$dich" =~ ^dacsan-thu-[a-zA-Z0-9_-]+$ ]] || refuse "đích \"$dich\" không phải database thử (tên phải bắt đầu bằng dacsan-thu-)"
if docker container inspect "$dich" >/dev/null 2>&1 || docker volume inspect "$dich" >/dev/null 2>&1; then
  refuse "\"$dich\" đã tồn tại, script chỉ khôi phục vào đích mới tạo"
fi
[ -f "$archive" ] || { echo "Không tìm thấy bản sao lưu: $archive" >&2; exit 1; }

start=$(date +%s)
work=$(mktemp -d)
cleanup() {
  if [ $giu = 1 ]; then echo "Giữ lại: container $dich, thư mục $work"; return; fi
  docker rm -f "$dich" >/dev/null 2>&1 || true
  docker volume rm "$dich" >/dev/null 2>&1 || true
  rm -rf "$work"
}
trap cleanup EXIT

echo "1. Giải nén $(basename "$archive")"
tar -xzf "$archive" -C "$work"
[ -f "$work/db.dump" ] && [ -d "$work/media" ] && [ -d "$work/private" ] || { echo "Bản sao lưu thiếu dữ liệu" >&2; exit 1; }

echo "2. Tạo database tạm $dich"
docker volume create "$dich" >/dev/null
docker run -d --name "$dich" --network none -e POSTGRES_HOST_AUTH_METHOD=trust -v "$dich:/var/lib/postgresql/data" postgres:16-alpine >/dev/null
# chờ qua TCP: máy chủ tạm lúc khởi tạo chỉ nghe socket, hỏi qua socket sẽ báo sẵn sàng quá sớm
for _ in $(seq 60); do docker exec "$dich" pg_isready -q -h 127.0.0.1 -U postgres && break; sleep 1; done
docker exec "$dich" createdb -U postgres dacsan

echo "3. Nạp cơ sở dữ liệu"
docker cp "$work/db.dump" "$dich:/tmp/db.dump"
docker exec "$dich" pg_restore -U postgres -d dacsan --no-owner --exit-on-error /tmp/db.dump

echo "4. Đối chiếu số bản ghi"
sql() { docker exec "$dich" psql -U postgres -d dacsan -v ON_ERROR_STOP=1 -qtA -c "$1"; }
: > "$work/counts.restored"
for t in $(sql "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' AND table_type = 'BASE TABLE' ORDER BY 1"); do
  echo "$t $(sql "SELECT count(*) FROM \"$t\"")" >> "$work/counts.restored"
done
ok=1
if [ -f "$work/counts.txt" ]; then
  if diff <(tr -d '\r' < "$work/counts.txt") "$work/counts.restored"; then
    echo "   khớp $(wc -l < "$work/counts.restored") bảng"
  else
    echo "   KHÔNG KHỚP (trên: lúc sao lưu, dưới: sau khôi phục)"; ok=0
  fi
else
  echo "   bản sao lưu không có counts.txt (tạo bởi phiên bản cũ): chỉ liệt kê, chưa đối chiếu được"
fi
grep -E '^(issues|toc_entries|submissions|users|pages|activities) ' "$work/counts.restored" | sed 's/^/   /'

echo "5. Mở thử tệp"
docker image inspect dacsan-thu-be >/dev/null 2>&1 ||
  docker build -q -t dacsan-thu-be -f "$repo/deploy/docker/backend/Dockerfile" "$repo/backend" >/dev/null
docker run --rm -i --network none --entrypoint python -v "$work/media:/m:ro" -v "$work/private:/p:ro" dacsan-thu-be - <<'PY' || ok=0
import os, sys, zipfile
import fitz

def files(root):
    return sorted(os.path.join(d, f) for d, _, fs in os.walk(root) for f in fs)

def mo(path):
    ext = os.path.splitext(path)[1].lower()
    if ext == ".pdf":
        with fitz.open(path) as doc:
            assert len(doc) > 0
            doc[0].get_text()
            return f"{len(doc)} trang"
    if ext in (".docx", ".odt"):
        with zipfile.ZipFile(path) as z:
            assert z.testzip() is None
            return f"{len(z.namelist())} phần"
    with open(path, "rb") as f:
        assert f.read(8) == bytes.fromhex("d0cf11e0a1b11ae1")  # tệp Word .doc
    return "tệp .doc"

bad = False
pdfs = [p for p in files("/m") if p.lower().endswith(".pdf")]
thao = [p for p in files("/p") if os.path.splitext(p)[1].lower() in (".pdf", ".docx", ".odt", ".doc") and "pdf-articles" not in p]
print(f"   media: {len(files('/m'))} tệp ({len(pdfs)} PDF); bản thảo: {len(thao)} tệp")
for ten, ds in (("PDF", pdfs), ("bản thảo", thao)):
    if not ds:
        print(f"   CHƯA KIỂM: không có {ten} nào trong bản sao lưu")
        continue
    # dừng ở tệp đầu tiên mở được; tệp đã hỏng từ lúc tải lên chỉ được cảnh báo, không mở được tệp nào mới là lỗi
    for p in ds:
        try:
            print(f"   mở được {ten}: {os.path.basename(p)} ({mo(p)})")
            break
        except Exception as e:
            print(f"   CẢNH BÁO: không mở được {ten} {os.path.basename(p)} ({os.path.getsize(p)} byte): {e}")
    else:
        print(f"   KHÔNG mở được {ten} nào")
        bad = True
sys.exit(1 if bad else 0)
PY

echo "Thời gian khôi phục: $(( $(date +%s) - start )) giây"
[ $ok = 1 ] && echo "ĐẠT" || { echo "KHÔNG ĐẠT"; exit 1; }
