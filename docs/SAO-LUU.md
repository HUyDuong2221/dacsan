# Sao lưu, khôi phục và quét mã độc

Tài liệu cho người quản trị máy chủ. Các lệnh dưới đây dùng tệp `deploy/docker/docker-compose.server.yml` (project `dacsan`) và chạy từ thư mục gốc dự án. Bản không dùng Docker: xem [deploy/README.md](../deploy/README.md).
Trên máy lập trình thay bằng `docker compose -f deploy/docker/docker-compose.yml` (tệp `docker-compose.yml`, project `dacsan-dev`, volume có tiền tố `dacsan-dev_`).

## 1. Sao lưu tự động

Service `backup` (thư mục `deploy/docker/backup/`) chạy cùng các service khác:

- Mỗi tuần một lần, vào ngày `BACKUP_DAY` trong tuần (1 = thứ Hai … 7 = Chủ nhật, mặc định 7) lúc `BACKUP_AT` (mặc định 02:00,
  theo `TZ`, mặc định `Asia/Ho_Chi_Minh`), tạo một tệp
  `dacsan-YYYYmmdd-HHMMSS.tar.gz` trong volume `backups`, gồm:
  - `db.dump`: toàn bộ cơ sở dữ liệu (`pg_dump -Fc`);
  - `media/`: ảnh bìa, PDF, ảnh giao diện, tệp đính kèm;
  - `private/`: bản thảo tác giả gửi (không công khai).
- Máy tắt đúng giờ hẹn thì chạy bù khi service khởi động lại; chạy lỗi thì tự thử lại sau 1 giờ.
  Lần đầu triển khai (hoặc ngay sau khi nâng cấp, đổi `BACKUP_DAY`) service tạo luôn một bản.
- Mỗi bản vừa tạo được kiểm tra ngay: nạp thử `db.dump` vào một database tạm (`<tên db>_verify`, xóa ngay sau đó) và
  đọc lại toàn bộ tệp nén. Không qua kiểm tra thì lần sao lưu tính là lỗi: tệp bị xóa, trang quản trị báo lỗi, bản cũ không
  bị dọn. Bản đạt có trạng thái "Sao lưu thành công, đã nạp thử cơ sở dữ liệu và đọc lại tệp nén".
- Bản sao lưu cũ hơn `BACKUP_KEEP_DAYS` ngày (mặc định 60, khoảng 2 tháng) tự bị xóa. Việc xóa chỉ chạy sau một lần
  sao lưu thành công, nên sao lưu lỗi kéo dài không làm mất các bản đang có. Chỉ tệp sao lưu bị xóa; dữ liệu của website giữ nguyên.
- Trạng thái lần chạy gần nhất ghi ở `status.json`; trang quản trị **Hệ thống › Sao lưu và bảo mật tệp** hiển thị và cảnh báo nếu hơn 8 ngày chưa có bản mới.
- Nút **Sao lưu ngay** trong trang quản trị tạo một bản ngay (bắt đầu trong vài giây).
- **Trong lúc sao lưu hoặc khôi phục, website ở chế độ bảo trì**: mọi trang (kể cả trang quản trị) hiện thông báo
  "Website đang bảo trì" và tự hoạt động trở lại khi xong; thao tác ghi bị từ chối. Áp dụng cả với lần sao lưu theo
  lịch, nên chọn `BACKUP_DAY`/`BACKUP_AT` vào giờ vắng người đọc. Dữ liệu càng lớn, thời gian bảo trì càng lâu.
  Container `backup` không chạy thì yêu cầu chỉ giữ trang bảo trì tối đa 2 phút.

Dung lượng: mỗi bản chứa đủ media; giữ 60 ngày là khoảng 9 bản hằng tuần (cộng các bản bấm tay), nên tổng dung lượng ≈ 9 × (DB + media + private). Giảm `BACKUP_KEEP_DAYS` nếu ổ đĩa nhỏ.

Với lịch hằng tuần, sự cố có thể làm mất tới 7 ngày dữ liệu. Trước các thao tác lớn (nâng cấp, xóa hàng loạt) hãy bấm **Sao lưu ngay**.

Xem nhanh trên máy chủ:

```bash
docker compose -f deploy/docker/docker-compose.server.yml logs --tail 20 backup
docker compose -f deploy/docker/docker-compose.server.yml exec backup sh -c "cat /backups/status.json; ls -lh /backups"
```

## 2. Đưa bản sao lưu ra khỏi máy chủ (bắt buộc làm định kỳ)

Volume `backups` nằm **cùng máy** với dữ liệu: hỏng ổ đĩa hoặc mất máy chủ thì mất luôn bản sao lưu.
Lệnh `docker compose down -v` cũng **xóa cả volume `backups`** cùng DB và media.

- Cách đơn giản: trang quản trị › Sao lưu › **Tải về** (liên kết có hiệu lực 5 phút, mỗi lần tải được ghi nhật ký), lưu ở ổ đĩa/kho lưu trữ an toàn.
- Hoặc chép bằng lệnh trên máy chủ rồi chuyển đi (scp, rclone…):

```bash
docker run --rm -v dacsan_backups:/backups -v "$PWD":/out alpine sh -c "cp /backups/dacsan-*.tar.gz /out/"
```

Bản sao lưu chứa mật khẩu đã băm của người dùng và bản thảo không công khai: chỉ lưu ở nơi có kiểm soát truy cập.

### Tự động chép ra ngoài và cảnh báo

`scripts/sao-luu-ra-ngoai.sh` chép bản mới nhất tới ổ đĩa ngoài hoặc máy khác qua ssh, kiểm tra mã băm, đặt quyền 600.
Đặt cron hằng ngày trên máy chủ; cách cấu hình ghi ở đầu script. Lỗi (kể cả bản mới nhất quá 8 ngày) thì trả mã khác 0,
ghi log và chạy `ALERT_CMD`.

Đặt `BACKUP_ALERT_EMAILS` trong `.env` (cách nhau bằng dấu phẩy) để backend gửi email khi lần sao lưu gần nhất lỗi hoặc
đã quá 8 ngày không có lượt nào. Cần đã cấu hình SMTP.

## 3. Khôi phục

Diễn tập khôi phục và các lệnh từng bước: [KHOI-PHUC.md](KHOI-PHUC.md).

> ⚠️ Khôi phục đưa **toàn bộ website** về thời điểm của bản sao lưu. Không lấy lại riêng được một bài lỡ xóa.
> Bài viết, bài gửi, phản biện, đăng ký email, thống kê, nhật ký, tài khoản và mật khẩu đều quay về như cũ.
> Số đặc san công bố sau thời điểm đó, khi công bố lại có thể gửi email thông báo lần nữa.

### 3.1. Khôi phục từ trang quản trị

Quản trị viên vào **Hệ thống › Sao lưu và bảo mật tệp**, bấm **Khôi phục** ở bản cần dùng, nhập lại mật khẩu và gõ
`KHÔI PHỤC`. Container `backup` nhận yêu cầu trong vài giây rồi làm lần lượt:

1. Giải nén và kiểm tra bản sao lưu.
2. **Sao lưu hiện trạng** (lỗi thì dừng). Muốn quay lại như trước khi khôi phục thì khôi phục tiếp từ bản này.
3. Nạp cơ sở dữ liệu vào database tạm `<POSTGRES_DB>_restore`.
4. Chép `media/` và `private/` (thêm hoặc ghi đè; tệp mới hơn không có trong bản sao lưu được giữ lại).
5. Đổi database tạm thành database chính, xóa database cũ.
6. Backend chạy migration (bản sao lưu từ phiên bản cũ hơn được nâng cấp), ghi **Nhật ký hoạt động**.

Lỗi ở bước 1–5 thì database đang chạy giữ nguyên, trang Sao lưu hiện lý do. (Nếu lỗi giữa bước 4 và 5, một số tệp trùng
tên có thể đã bị thay bằng bản cũ; khôi phục từ bản ở bước 2 để lấy lại.)

Trong lúc chạy, website hiện trang bảo trì. Xong thì **mọi người phải đăng nhập lại**, bằng mật khẩu tại thời điểm của bản sao lưu.

Cần dung lượng trống trong volume `backups` cho bản sao lưu hiện trạng và bản giải nén, và trong volume database cho
database tạm. Không khôi phục bản sao lưu tạo bởi phiên bản code **mới hơn** phiên bản đang chạy.

Theo dõi và xử lý sự cố:

```bash
docker compose -f deploy/docker/docker-compose.server.yml logs --tail 40 backup backend
docker compose -f deploy/docker/docker-compose.server.yml exec backup sh -c "cat /backups/restore-status.json"
```

Container `backup` bị dừng giữa chừng thì khi chạy lại tự chốt trạng thái. Nếu website vẫn báo đang khôi phục dù không
còn gì chạy (tự mở khóa sau 2 giờ), xóa tệp trạng thái:
`docker compose -f deploy/docker/docker-compose.server.yml exec backup rm -f /backups/restore-status.json /backups/.running`.

Ai có tài khoản quản trị viên (hoặc vai trò được cấp chức năng *Sao lưu và khôi phục dữ liệu*) đều ghi đè được dữ liệu bằng nút này: giữ mật khẩu mạnh, chỉ cấp vai trò quản trị cho
người cần thiết.

### 3.2. Khôi phục bằng lệnh (khi không vào được trang quản trị, hoặc chuyển máy chủ)

> Kiểm tra kỹ đang chạy lệnh trên **máy nào** và **project nào** (`dacsan` trên server, `dacsan-dev` trên máy lập trình).
> Nên tạo thêm một bản sao lưu của hiện trạng trước khi khôi phục.

Ví dụ khôi phục tệp `dacsan-20261122-020000.tar.gz` trên server:

```bash
# 0. Giải nén ra thư mục tạm
mkdir -p restore && tar -xzf dacsan-20261122-020000.tar.gz -C restore

# 1. Dừng các service đang ghi dữ liệu (giữ db chạy)
docker compose -f deploy/docker/docker-compose.server.yml stop backend frontend backup

# 2. Khôi phục cơ sở dữ liệu (XÓA và tạo lại các bảng có trong bản sao lưu)
docker compose -f deploy/docker/docker-compose.server.yml exec -T db \
  sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner' < restore/db.dump

# 3. Khôi phục tệp (chép đè vào volume media và private)
docker run --rm -v dacsan_media:/data/media -v dacsan_private:/data/private -v "$PWD/restore":/restore alpine \
  sh -c "cp -a /restore/media/. /data/media/ && cp -a /restore/private/. /data/private/"

# 4. Chạy lại
docker compose -f deploy/docker/docker-compose.server.yml up -d
```

Khi backend khởi động, `init_db()` tự chạy migration Alembic, nên khôi phục một bản sao lưu cũ hơn phiên bản code hiện tại vẫn được nâng cấp schema.

Backend chạy bằng user thường (uid 10001). Tệp chép ở bước 3 giữ chủ sở hữu ghi trong bản sao lưu; khi khởi động ở bước 4,
backend tự trao lại quyền các tệp đó cho mình. Khôi phục từ trang quản trị cũng tự trao quyền sau khi chép tệp.

Mỗi bản sao lưu đã được nạp thử cơ sở dữ liệu ngay khi tạo, nhưng vẫn nên **diễn tập khôi phục toàn bộ** định kỳ (ví dụ mỗi quý)
trên một máy khác hoặc project khác để chắc ảnh, PDF và bản thảo cũng dùng được.

## 4. Quét mã độc tệp tải lên

Service `clamav` (image `clamav/clamav`) quét mọi tệp quản trị viên tải lên và bản thảo tác giả gửi, ngay sau khi lưu:

- Có mã độc: tệp bị xóa, người tải lên nhận thông báo lỗi, sự việc ghi vào **Nhật ký hoạt động** (thao tác *Chặn tệp có mã độc*).
- Máy quét đang khởi động/lỗi: mặc định **từ chối** tệp (`CLAMAV_FAIL_OPEN=false`). Đặt `true` nếu muốn vẫn nhận tệp (không được quét) khi máy quét lỗi.
- Cần khoảng 1–1,5GB RAM. Lần đầu chạy, `clamav` tải bộ nhận diện mất vài phút; sau đó tự cập nhật (freshclam). Bộ nhận diện lưu ở volume `clamdb`.
- Trên máy lập trình, `clamav` không tự chạy: `docker compose -f deploy/docker/docker-compose.yml --profile scan up -d clamav` rồi đặt `CLAMAV_HOST=clamav` trong `deploy/docker/.env` và khởi động lại backend.

Kiểm tra máy quét: trang quản trị › Sao lưu và bảo mật tệp (ô *Quét mã độc tệp tải lên*), hoặc

```bash
docker compose -f deploy/docker/docker-compose.server.yml ps clamav     # healthy = sẵn sàng
docker compose -f deploy/docker/docker-compose.server.yml logs --tail 20 clamav
```
