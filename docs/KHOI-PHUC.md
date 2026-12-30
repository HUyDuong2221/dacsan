# Khôi phục dữ liệu

Người đọc: người quản trị máy chủ. Lệnh chạy từ thư mục gốc dự án, trên bản triển khai `docker-compose.server.yml`
(project `dacsan`). Bản production: thay tên tệp compose bằng `docker-compose.production.yml` và tiền tố volume `dacsan_`
bằng `dacsan-prod_`. Chi tiết cách sao lưu: [SAO-LUU.md](SAO-LUU.md).

## 1. Khôi phục thử (nên làm mỗi quý)

Không đụng tới website đang chạy:

```bash
bash scripts/khoi-phuc-thu.sh duong/dan/dacsan-YYYYmmdd-HHMMSS.tar.gz
```

Script tạo một PostgreSQL tạm không có mạng, nạp bản sao lưu, so số bản ghi từng bảng với `counts.txt` trong bản sao lưu,
mở thử một PDF và một bản thảo, in thời gian, rồi xóa hết. Mã thoát 0 là đạt. Script **từ chối** mọi đích không phải
database mới tạo có tên `dacsan-thu-...`.

## 2. Khôi phục thật

> Khôi phục thật ghi đè **toàn bộ** website về thời điểm của bản sao lưu. Bài gửi nhận sau thời điểm đó sẽ mất khỏi
> website. Kiểm tra đang đứng trên đúng máy và đúng project trước khi chạy.

**Cách nên dùng:** trang quản trị › Hệ thống › Sao lưu và bảo mật tệp › **Khôi phục** (xem SAO-LUU.md mục 3.1). Cách này
tự sao lưu hiện trạng trước, và nạp vào database tạm rồi mới đổi.

**Khi không vào được trang quản trị**, hoặc chuyển máy chủ:

```bash
C="docker compose -f deploy/docker/docker-compose.server.yml"
FILE=dacsan-YYYYmmdd-HHMMSS.tar.gz          # tệp cần khôi phục, đang ở thư mục hiện tại

# 0. Giữ hiện trạng: tạo bản sao lưu mới và chép ra ngoài (bỏ qua nếu database đã hỏng hẳn)
DICH="$HOME/truoc-khoi-phuc" COMPOSE="$C" bash scripts/sao-luu-ra-ngoai.sh --moi

# 1. Khôi phục thử tệp sẽ dùng, phải ĐẠT
bash scripts/khoi-phuc-thu.sh "$FILE"

# 2. Giải nén
mkdir -m 700 restore && tar -xzf "$FILE" -C restore

# 3. Dừng các service ghi dữ liệu (db vẫn chạy)
$C stop backend frontend backup

# 4. Nạp cơ sở dữ liệu (xóa và tạo lại các bảng có trong bản sao lưu)
$C exec -T db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner --exit-on-error' < restore/db.dump

# 5. Chép ảnh, PDF, bản thảo
docker run --rm -v dacsan_media:/data/media -v dacsan_private:/data/private -v "$PWD/restore":/restore alpine \
  sh -c "cp -a /restore/media/. /data/media/ && cp -a /restore/private/. /data/private/"

# 6. Chạy lại (backend tự chạy migration và nhận lại quyền tệp)
$C up -d

# 7. Kiểm tra trang chủ, một PDF, trang quản trị; rồi xóa thư mục giải nén
rm -rf restore
```

## 3. Giữ hồ sơ gửi bài mới trước khi khôi phục

Nếu phải quay về bản cũ sau khi đã nhận thêm bài gửi, xuất danh sách bài gửi mới hơn bản sao lưu trước khi làm bước 4:

```bash
$C exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "\copy (SELECT * FROM submissions WHERE created_at > '\''2026-12-30 00:00'\'') TO STDOUT CSV HEADER"' > bai-gui-moi.csv
```

Tệp bản thảo mới vẫn còn trong volume `private` (khôi phục chỉ thêm và ghi đè, không xóa). Sau khôi phục, nhập lại thủ công.
`bai-gui-moi.csv` chứa thông tin cá nhân: xử lý xong thì xóa.

## 4. Quay về phiên bản mã trước

Trước khi triển khai, ghi lại commit đang chạy (`git rev-parse HEAD`). Quay về:

```bash
git checkout <commit-cũ> && docker compose -f deploy/docker/docker-compose.server.yml up -d --build
```

Nếu bản mới đã thêm migration thì mã cũ không khởi động được trên database mới: khôi phục bản sao lưu tạo ngay trước khi
triển khai (mục 2). Đợt 1 ghi rõ việc nào thêm migration trong [NHAT-KY.md](NHAT-KY.md).

## Kết quả diễn tập ngày 30/12/2026 (dữ liệu máy phát triển)

| Hạng mục | Kết quả |
|---|---|
| Bản sao lưu | 269 MB, tạo mất 13 giây |
| Số bản ghi | Khớp cả 24 bảng (18 số, 317 dòng mục lục, 2 bài gửi, 3 tài khoản) |
| Mở tệp | PDF 150 trang và bản thảo PDF 136 trang mở được. Một `.docx` 8 byte đã hỏng sẵn trong dữ liệu thử |
| Thời gian khôi phục | 7 giây |
| Giả lập lỗi | `once` và script chép ra ngoài đều trả mã 1, gọi lệnh cảnh báo |

Chưa diễn tập trên máy chủ thật và chưa thử đích qua ssh.
