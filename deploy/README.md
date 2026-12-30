# Triển khai Đặc san KH&PT

Mọi thứ liên quan đến triển khai nằm trong thư mục này.

```
deploy/
├── docker/                      Triển khai bằng Docker
│   ├── docker-compose.yml           máy lập trình (project dacsan-dev, sửa code là chạy ngay)
│   ├── docker-compose.server.yml    server thử nghiệm (project dacsan, build sẵn image)
│   ├── docker-compose.production.yml  production (project dacsan-prod, HTTPS tự động)
│   ├── .env.example                 mẫu cấu hình máy lập trình
│   ├── .env.server.example          mẫu cấu hình server thử nghiệm
│   ├── .env.production.example      mẫu cấu hình production
│   ├── backend/  frontend/          Dockerfile
│   └── backup/                      container sao lưu
├── linux/                       Không dùng Docker, Linux
│   ├── deploy.sh                    cài đặt / cập nhật (systemd)
│   └── backup.sh                    sao lưu định kỳ
└── windows/                     Không dùng Docker, Windows
    ├── deploy.ps1                   cài đặt / cập nhật (Task Scheduler)
    └── backup.ps1                   sao lưu định kỳ
```

## Chọn cách nào

| | Docker | Không dùng Docker |
|---|---|---|
| Cần cài sẵn | Docker | Python 3.10–3.13, Node.js 20.9+, PostgreSQL 13+ |
| Sao lưu | Tự chạy, xem và khôi phục trong trang quản trị | Cài bằng script `backup`, khôi phục bằng tay |
| Quét mã độc | Có sẵn container ClamAV | Tự cài `clamd`, đặt `CLAMAV_HOST=127.0.0.1` |

**Khuyên dùng Docker.** Mỗi máy chỉ chọn một cách; hai cách không dùng chung dữ liệu.

## 1. Docker

Các lệnh dưới chạy **trong thư mục `deploy/docker`** (tệp `.env` cũng đặt ở đây).

### Máy lập trình

```bash
cd deploy/docker
cp .env.example .env              # chỉ lần đầu
docker compose up -d --build
docker compose exec backend python -m pytest -q
```

### Server thử nghiệm

```bash
cd deploy/docker
cp .env.server.example .env       # chỉ lần đầu, sửa hết mật khẩu và secret
docker compose -f docker-compose.server.yml up -d --build
```

Cập nhật code mới: `git pull` rồi chạy lại lệnh `up` ở trên.

### Production

Cần trước: tên miền đã trỏ DNS về máy, tường lửa mở cổng 80 và 443 (chưa có chương trình nào khác dùng), khoảng 4GB RAM.

```bash
cd deploy/docker
cp -n .env.production.example .env       # chỉ lần đầu; điền DOMAIN, SITE_URL, mật khẩu, secret
docker compose -f docker-compose.production.yml up -d --build
docker compose -f docker-compose.production.yml ps          # các service phải ở trạng thái running/healthy
docker compose -f docker-compose.production.yml logs proxy  # xem việc xin chứng chỉ HTTPS
```

Khác bản thử nghiệm: có HTTPS tự động, không mở cổng web/backend/database ra ngoài, không có dữ liệu mẫu, log tự xoay vòng.

Nhật ký truy cập (mỗi request một dòng JSON, có IP thật) nằm trong volume `caddy_logs`, giữ 90 ngày. Cookie và token trong URL
đã được che. Cấu hình ở `docker/caddy/Caddyfile`. Xem 50 dòng cuối:

```bash
docker compose -f docker-compose.production.yml exec proxy tail -n 50 /var/log/caddy/access.log
```

- Máy đã có nginx/Caddy riêng giữ cổng 80/443: dùng `docker-compose.server.yml` phía sau nó.
- Máy đang chạy dữ liệu thật bằng `docker-compose.server.yml`: đổi sang tệp production sẽ ra website trống vì khác project. Sao lưu rồi khôi phục sang.
- Các lệnh trong tài liệu sao lưu: thay tên tệp compose bằng `docker-compose.production.yml`, tiền tố volume `dacsan_` bằng `dacsan-prod_`.

Chi tiết sao lưu, khôi phục, quét mã độc: [docs/SAO-LUU.md](../docs/SAO-LUU.md).

> **Cẩn thận với `docker compose down -v`**: cờ `-v` xóa vĩnh viễn database, ảnh, PDF, bản thảo và bản sao lưu.

### Máy đang chạy theo cấu trúc cũ

Trước đây `.env` và các tệp compose nằm ở thư mục gốc. Sau khi `git pull`, chuyển `.env` một lần **trước khi** chạy lệnh nào khác:

```bash
mv .env deploy/docker/.env        # chạy ở thư mục gốc dự án
```

Dữ liệu giữ nguyên vì tên project (`dacsan`, `dacsan-dev`) không đổi.

## 2. Không dùng Docker

Chuẩn bị: cài phần mềm cho toàn máy và tạo database `dacsan` (lệnh ghi ở đầu mỗi script deploy).

### Linux

```bash
sudo bash deploy/linux/deploy.sh           # lần đầu tạo deploy/linux/.env rồi dừng để bạn sửa
sudo bash deploy/linux/deploy.sh           # chạy lại sau khi sửa
sudo bash deploy/linux/backup.sh install   # cài lịch sao lưu
```

### Windows

PowerShell mở bằng "Run as administrator", đứng ở thư mục gốc dự án:

```powershell
powershell -ExecutionPolicy Bypass -File deploy\windows\deploy.ps1          # lần đầu tạo deploy\windows\.env
powershell -ExecutionPolicy Bypass -File deploy\windows\deploy.ps1          # chạy lại sau khi sửa .env
powershell -ExecutionPolicy Bypass -File deploy\windows\backup.ps1 install
```

Cập nhật code mới: `git pull` rồi chạy lại script deploy. Sửa `.env` phần sao lưu thì chạy lại `backup ... install`.

Cách xem log, gỡ lịch và khôi phục dữ liệu ghi ở đầu từng script.

## Lưu ý chung

- Tệp `.env` chứa mật khẩu: git đã bỏ qua, đừng gửi cho người khác.
- HTTPS và tên miền (trừ bản production Docker đã có sẵn): đặt nginx, Caddy hoặc IIS phía trước cổng web, cho phép tải lên 50MB, rồi đặt `FORWARDED_HOPS=1`.
- Muốn gửi email: nhập ở trang quản trị (Hộp thư đi › Cấu hình SMTP), hoặc điền `SMTP_*` trong `.env`. Địa chỉ trong link email chỉ lấy từ `SITE_URL` trong `.env` của máy đang chạy: đổi tên miền thì sửa `SITE_URL` rồi deploy lại. Mật khẩu nhập trên web được mã hóa theo `JWT_SECRET`: đổi `JWT_SECRET` thì phải nhập lại.
- Bản sao lưu nằm cùng máy với website: định kỳ chép sang nơi khác.
- Nhật ký truy cập cần giữ ít nhất 1 tháng (yêu cầu an toàn thông tin cấp độ 2). Bản production Docker giữ sẵn 90 ngày. nginx
  tự cài thường chỉ giữ 14 ngày (`rotate 14` trong `/etc/logrotate.d/nginx`), nên tăng lên, ví dụ `rotate 90`.
- Tài khoản có quyền nhạy cảm (mọi tài khoản Quản trị viên) phải bật xác thực hai lớp: lần đăng nhập đầu sau khi nâng cấp chỉ
  hiện màn hình cài đặt, cần ứng dụng xác thực trên điện thoại. Mất điện thoại và mã dự phòng: xem phần 2FA trong README gốc.
- Từ bản này, container backend chạy bằng user `app` (uid 10001), không chạy bằng root. Lần đầu khởi động sau khi nâng cấp,
  backend tự trao quyền các tệp cũ trong volume `media`, `private` và `backups` cho `app`.
