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
