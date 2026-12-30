# Khảo sát mã nguồn và môi trường (T0)

Ngày khảo sát: 30/12/2026. Người đọc: Huy, Duy. Đi kèm [SPECS-DAC-SAN-DOT-1.md](SPECS-DAC-SAN-DOT-1.md).

## 1. Cấu trúc

| Phần | Công nghệ, vị trí |
|---|---|
| Frontend | Next.js 14 App Router, TypeScript, CSS thuần: `frontend/` |
| Backend | FastAPI, SQLAlchemy 2 (đồng bộ), Alembic: `backend/app/` |
| Cơ sở dữ liệu | PostgreSQL 16 (kiểm thử dùng SQLite) |
| PDF, ảnh | Volume `media` (`MEDIA_DIR`), công khai ở `/media` |
| Bản thảo | Volume `private` (`PRIVATE_DIR`), không công khai |
| Bản sao lưu | Volume `backups`, cùng máy chủ |

Số đặc san liên kết chuyên mục **bằng tên** (`Issue.theme` = `Field.name`, không có khóa ngoại). Bài trong mục lục liên kết
bằng mã (`TocEntry.field_id`).

## 2. Nơi xử lý từng chức năng

| Chức năng | Tệp |
|---|---|
| Trợ lý | `backend/app/routers/public.py` (`chat`), `backend/app/services/chat_search.py`, `frontend/src/components/site/ChatWidget.tsx` |
| Tìm kiếm | `public.py` (`search`), `frontend/src/app/search/` |
| Chân trang | `frontend/src/components/site/Footer.tsx`; nội dung là các dòng `Setting` (`contact`, `license`…), mẫu trong `backend/app/seed.py` |
| Gửi bài | `backend/app/routers/submissions.py`, `frontend/src/components/site/SubmitForm.tsx`, `frontend/src/app/gui-bai/` |
| Email | `backend/app/services/mailer.py` (hàng đợi `email_outbox`), `backend/app/routers/mail.py` |
| Nhập mục lục | `backend/app/services/toc.py`, `backend/app/routers/toc_import.py` |
| Sao lưu | `deploy/docker/backup/backup.sh`, `deploy/linux/backup.sh`, `deploy/windows/backup.ps1` |

**Trợ lý dùng tìm từ khóa nội bộ, không dùng Dify** (trong mã và cấu hình triển khai không có chỗ nào nhắc Dify). Theo T5,
không cần dừng hỏi Duy.

## 3. Lệnh và kết quả chạy thực tế

`bash scripts/kiem-tra.sh` (chạy trong WSL) làm cả bốn bước. Kết quả ngày 30/12/2026:

| Bước | Kết quả |
|---|---|
| Kiểm thử backend (`python -m pytest -q`) | 133 đạt, 6 cảnh báo thư viện |
| Kiểm tra kiểu (`tsc --noEmit`) | Đạt |
| Build production (`next build`) | Đạt |
| `npm audit --omit=dev` | 66 cảnh báo (64 cao, 2 nghiêm trọng), đa số nằm trong chuỗi gói `ckeditor5` |

Chạy máy phát triển: `docker compose up -d --build` trong `deploy/docker/` (web :3100, backend :8100 theo `.env` hiện tại).

Lỗi, thiếu sót có sẵn:

- Không có linter, không có kiểm thử frontend, không có CI.
- `frontend/` và `backend/` không có `.dockerignore`.
- Chưa rà thư viện Python (cần thêm công cụ ngoài, chưa làm).
- `deploy/linux/backup.sh`, `deploy/windows/backup.ps1` không có cảnh báo khi lỗi; không nơi nào tự chép bản sao lưu ra ngoài máy chủ.

## 4. Phiên bản

| Gói | Đang dùng | Ghi chú |
|---|---|---|
| Next.js | 14.2.35 | Bản mới nhất trên npm: 16.5.3 |
| PDF.js (`pdfjs-dist`) | 3.11.174 | Bản mới nhất: 6.5.438. `npm audit` báo lỗ hổng chạy mã từ PDF độc hại với bản ≤ 4.7.76 |
| `isEvalSupported` | `false` trên nhánh này (`PdfReader.tsx`) | Có từ PR #11; `main` và trang thật chưa có |
| CKEditor | 49.1 | `npm audit` báo cảnh báo; nằm ngoài phạm vi T7 |

## 5. Trang thật so với mã nguồn

Chỉ đọc qua giao diện công khai (GET). **Cách triển khai lên máy chủ thật: chưa xác minh được**, không có quyền vào máy chủ.

- Đứng sau Cloudflare. `robots.txt` là nội dung "Cloudflare Managed content", không phải do mã nguồn sinh.
- Chạy bản **cũ hơn PR #11**: `/sitemap.xml` 404, API `/issues` chưa có `article_total`. Khớp nhiều khả năng với `main`.
- PR [#11](https://github.com/HUyDuong2221/dacsan/pull/11) (sửa trợ lý, email gửi bài, sitemap, thẻ trích dẫn) chưa merge.
  Các nhánh đợt 1 được xếp chồng lên nhánh của PR này.

## 6. Vì sao toàn văn có ở máy phát triển mà không có trên trang thật

Không phải do điều kiện hiển thị: bài có `body` không rỗng là hiện toàn văn, không có cờ duyệt riêng.

Trên máy phát triển có 317 dòng mục lục, 77 dòng có `body`, nhưng **72 trong số đó mở đầu bằng cùng một đoạn văn mẫu**
("Trong bối cảnh thành phố đẩy mạnh phát triển theo hướng xanh…") và toàn bộ cùng ngày cập nhật. Đây là dữ liệu thử, không phải
toàn văn thật. Trang thật có 389 bài, 0 bài có `body`: chưa ai nhập toàn văn. Không nên đồng bộ phần này từ máy phát triển.

## 7. Khác biệt so với tài liệu SPECS

| SPECS ghi | Thực tế |
|---|---|
| "báo cáo cũ ghi 77/311 bài có toàn văn" | Số đó là dữ liệu mẫu trên máy phát triển (mục 6) |
| Trợ lý có thể dùng Dify | Tìm từ khóa nội bộ |
| Trợ lý đang trả sai | Đúng trên trang thật. Mã trên nhánh PR #11 đã sửa một phần (so khớp nguyên từ) |
| Tác giả chưa nhận email khi gửi bài | PR #11 đã thêm hai email; trang thật chưa có |
| `/sitemap.xml` 404 | PR #11 đã thêm; T6 yêu cầu để tắt đến khi chốt tên miền |
| `robots.txt` "có thể do dịch vụ trung gian chèn" | Xác nhận: Cloudflare |
| Cần viết sao lưu | Đã có sao lưu hằng tuần kèm kiểm tra tệp; còn thiếu bản ngoài máy chủ, cảnh báo, khôi phục thử |
| `KE-HOACH-PHAT-TRIEN-DAC-SAN.md` là tài liệu nền | Không có tệp này trong kho mã |
| Số liệu 389 bài, 229 thiếu tác giả, số 11 có 0 bài | Đọc lại từ API công khai: khớp |
