# Nhật ký đợt 1

Mỗi việc một nhánh, xếp chồng theo thứ tự (nhánh sau chứa nhánh trước). Gốc: nhánh của PR #11. Chưa push, chưa triển khai.

## T0. Khảo sát — nhánh `dot1/t0-khao-sat` (30/12/2026)

- Đã làm: [KHAO-SAT.md](KHAO-SAT.md), `scripts/kiem-tra.sh`.
- Kiểm tra: `scripts/kiem-tra.sh` đạt (133 kiểm thử, kiểm tra kiểu, build production).
- Còn lại: chưa xác minh được cách triển khai trên máy chủ thật.

## T1. Sao lưu và khôi phục thử — nhánh `dot1/t1-sao-luu` (30/12/2026)

- Đã làm: `backup.sh once` + `counts.txt` trong bản sao lưu, `scripts/sao-luu-ra-ngoai.sh`, `scripts/khoi-phuc-thu.sh`,
  email cảnh báo (`BACKUP_ALERT_EMAILS`, mặc định tắt), [KHOI-PHUC.md](KHOI-PHUC.md). Không thêm migration.
- Kiểm tra: 136 kiểm thử đạt. Diễn tập trên máy phát triển (Huy cho phép khôi phục vào container tạm):
  - [x] Số bản ghi khớp 24/24 bảng.
  - [x] Mở được PDF và bản thảo từ bản khôi phục.
  - [x] Giả lập lỗi: mã thoát 1, có cảnh báo; email cảnh báo được kiểm bằng kiểm thử (không gửi thư thật).
  - [x] Thời gian khôi phục: 7 giây (269 MB).
- Còn lại, cần làm trên máy chủ thật: chọn nơi chép ra ngoài và đặt cron; đặt `BACKUP_ALERT_EMAILS`. Chưa thử đích qua ssh.

## T2. Sửa nhanh phần công khai — nhánh `dot1/t2-sua-nhanh` (30/12/2026)

- Công tắc trợ lý `ASSISTANT_ENABLED`, **mặc định tắt**. Đổi giá trị trong `.env` rồi `up -d` (khởi động lại backend); không cần build.
- Chân trang: sáu ô địa chỉ, điện thoại, email, số giấy phép, cơ quan cấp, ngày cấp ở quản trị › Giao diện › Thông tin website.
  Dòng còn chữ mẫu `[...]` bị bỏ ngay ở máy chủ, không cần sửa dữ liệu thật.
- Mục "Nghiên cứu – Trao đổi" tự ẩn khỏi menu khi chưa có bài. Không thêm migration.
- **T2c chưa sửa trên dữ liệu thật** (cần Huy đồng ý). Cách làm sau khi triển khai: quản trị › Chuyên mục › đổi tên
  "Phát triển bềnh vững" thành "Phát triển bền vững" › Lưu. Các số 05 và 12 đổi theo trong cùng một lần lưu (có kiểm thử).
  Nếu chuỗi sai còn ở tiêu đề số, sửa trong "Số đặc san".
- Kiểm tra: 141 kiểm thử đạt, kiểm tra kiểu đạt, thử trên stack riêng với đúng nội dung mẫu của trang thật.
  - [x] HTML 10 trang công khai không còn `[...`, `[email]`, `[Số nhà`.
  - [ ] "bềnh vững": chờ thao tác trên dữ liệu thật ở trên.
  - [x] Bật/tắt trợ lý đúng, kể cả gọi thẳng API.
  - [x] Máy tính và điện thoại (Edge giả lập): không tràn ngang, không lỗi console. Chưa thử điện thoại thật.

