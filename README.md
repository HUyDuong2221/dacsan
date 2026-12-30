# Đặc san Khoa học & Phát triển Đà Nẵng

Website đọc toàn văn đặc san số hóa. Frontend và backend tách riêng, giao tiếp qua REST API.

| Thành phần | Công nghệ |
|---|---|
| `frontend/` | Next.js 14 (React, TypeScript), SSR |
| `backend/`  | FastAPI, SQLAlchemy 2, Pydantic |
| DB          | PostgreSQL 16 (extension `unaccent` cho tìm kiếm không dấu) |
| Triển khai  | Docker Compose: `db`, `backend`, `frontend` |

## Chạy (Docker trong WSL)

Mọi tệp triển khai (Docker, Linux, Windows) nằm trong `deploy/`: xem [deploy/README.md](deploy/README.md). Các lệnh `docker compose` dưới đây chạy trong thư mục `deploy/docker`.

```bash
cd deploy/docker
cp .env.example .env        # sửa JWT_SECRET, ADMIN_PASSWORD
docker compose up -d --build
```

- Website: http://localhost:3000 (đổi bằng `WEB_PORT`)
- Quản trị: http://localhost:3000/admin (tài khoản lấy từ `ADMIN_EMAIL` / `ADMIN_PASSWORD`)
- Swagger: http://localhost:8000/docs (đổi bằng `BACKEND_PORT`; bỏ mục `ports` của `backend` khi production)

> **Cẩn thận với `docker compose down -v`**: cờ `-v` xóa vĩnh viễn volume, tức toàn bộ DB, ảnh/PDF đã upload và bản thảo gửi về; Docker không khôi phục được. Chỉ dùng trên máy lập trình khi muốn làm lại dữ liệu mẫu (project `dacsan-dev`). **Không bao giờ chạy trên server**; trên server chỉ dùng `docker compose -f docker-compose.server.yml down` (không `-v`).

Lần đầu DB trống sẽ nạp dữ liệu mẫu (số 17 + 8 số cũ, hoạt động). Đặt `SEED_DEMO=false` để tắt.

Trình duyệt chỉ gọi cùng origin: Next chuyển tiếp `/api/*` và `/media/*` sang backend, nên không cần CORS.

## API

- `GET /api/v1/public/...`: `home`, `issues`, `issues/{slug}`, `articles/{slug}` (hai mục này nhận `?preview=<token>` để xem trước số chưa công bố), `search?q=&author=&field=&year=&issue=`, `search/options`, `pages`, `pages/{slug}`, `banners`, `POST track` (lượt xem/đọc/tải, trình duyệt gửi bằng sendBeacon), `POST subscribe` (gửi email xác nhận), `POST subscribe/confirm`, `POST unsubscribe`, `research`, `featured`, `posts`, `posts/{slug}`, `authors`, `authors/{slug}` (hồ sơ tác giả), `feed` (dữ liệu cho `/rss.xml`), `activities`, `activities/{id}`, `site`, `POST chat`, `POST submissions` (gửi bài, multipart), `POST submissions/track` (tra cứu bằng email + mã), `POST submissions/revision` (nộp bản sửa khi bài ở "Yêu cầu sửa"), `reviews/{token}` (phản biện viên: `GET`, `POST respond`, `POST submit`, `GET file`; xác thực bằng token trong link, không cần tài khoản)
- `/api/v1/admin/...` (Bearer JWT): `POST auth/login`, CRUD `issues|toc-entries|fields|activities|posts|authors|settings`, `GET authors/suggestions` (tên trong bài chưa có hồ sơ) (`toc-entries` = mục lục của số; lọc bằng `?issue_id=`), `POST issues/{id}/toc/preview` và `toc/import` (tạo mục lục từ PDF), `GET/DELETE subscribers`, `POST upload`, CRUD `users` (quyền `users.manage`), `roles` và `GET roles/permissions` (quản lý vai trò, quyền `roles.manage`), `POST auth/change-password`, `POST auth/forgot-password`, `POST auth/reset-password`, `POST auth/register` (tự đăng ký, chờ duyệt; ba mục này không cần đăng nhập), `GET outbox`, `GET outbox/config`, `GET outbox/{id}`, `POST outbox/{id}/resend`, `POST outbox/test` (hộp thư đi, chỉ admin), `GET backups`, `POST backups/run`, `POST backups/{name}/download-link`, `GET backups/download?token=` (sao lưu, chỉ admin), CRUD `pages` (trang nội dung tĩnh), CRUD `banners` (chỉ admin), `GET stats` và `GET stats/export` (thống kê, xuất .xlsx; admin và biên tập viên), `POST issues/{id}/preview-link`, `GET dashboard` (việc cần làm), `GET {nội dung}/{id}/versions` (lịch sử phiên bản của số, mục lục, bài viết, hoạt động, trang), `GET audit-logs` và `audit-logs/options` (nhật ký hoạt động, chỉ admin), `submissions` (danh sách, `PUT` ghi chú, `POST {id}/decision` đổi trạng thái kèm ghi chú bắt buộc, `GET {id}/history`, `GET|POST {id}/reviews` phân công phản biện, `POST {id}/reviews/{rid}/remind|link|cancel`, `POST {id}/toc-entry` (bài Đã nhận đăng → dòng mục lục của số chưa công bố), `GET {id}/file`, `DELETE`)

## Vai trò

Vai trò lưu ở bảng `roles` (bảng cha của `users`), mỗi vai trò là một danh sách chức năng do quản trị viên tích chọn ở **Quản lý vai trò**. Có sẵn: **Quản trị viên** (toàn quyền, không sửa được), **Biên tập viên** (nội dung, công bố, xử lý bài gửi), **Cộng tác viên** (chỉ nhập/sửa mục lục của số **chưa công bố**; mặc định cho tài khoản tự đăng ký). Danh mục chức năng khai báo ở `backend/app/permissions.py`; các ghi chú "chỉ admin" ở mục API là quyền của vai trò mặc định. Quyền được kiểm tra ở backend cho mọi API và đọc lại từ DB mỗi request. Tài khoản đầu tiên là `ADMIN_EMAIL`/`ADMIN_PASSWORD`; các tài khoản khác tạo trong trang quản trị. Bản thảo gửi về lưu ở volume `private` (`PRIVATE_DIR`), không nằm trong `/media`.

## Định dạng toàn văn bài

Ô "Toàn văn" (tùy chọn) của mỗi dòng mục lục trong admin dùng markdown rút gọn: `## Đề mục`, đoạn cách nhau một dòng trống, ảnh `![chú thích](/media/x.jpg)`. Dòng mục lục không có toàn văn sẽ hiện thông báo "chỉ có bản in".

## Test

```bash
docker compose -f deploy/docker/docker-compose.yml exec backend python -m pytest -q     # chạy trên SQLite
cd frontend && npm install && npm run typecheck && npm run build
```

## Chưa làm / lưu ý

- Migration: bảng mới dùng Alembic (`backend/app/migrations`, revision `0001_baseline` là mốc schema cũ). `init_db()` tự chạy `alembic upgrade head` khi khởi động; xem trạng thái bằng `docker compose exec backend alembic current` (trong `deploy/docker`). Các bảng cũ vẫn tạo bằng `create_all` + `ALTER` thủ công trong `init_db()`.
- Email: cấu hình `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_SECURITY` (starttls|ssl|none) và `SITE_URL` (địa chỉ website, dùng tạo link trong thư) trong `.env`. Chưa cấu hình thì thư chỉ lưu ở admin › Hộp thư đi. Cũng nhập được trực tiếp ở admin › Hộp thư đi › Cấu hình SMTP (quyền `mail.config`); cấu hình trên web được ưu tiên hơn `.env`. Thư cho tác giả bài gửi được gửi tay từ admin › Bài gửi. Thư mời/nhắc hạn phản biện chưa nối vào bộ gửi (TODO trong `routers/reviews.py`).
- Giới hạn đăng nhập sai (theo IP và theo tài khoản), gửi bài, chống đếm lặp lượt xem dùng **IP thật của người dùng** lấy từ `X-Forwarded-For`. Trình duyệt đi qua Next.js nên backend chỉ thấy IP container frontend; vì vậy **reverse proxy phía trước phải ghi IP vào `X-Forwarded-For`** (nginx: `proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;`; Caddy làm sẵn). Không có reverse proxy thì đặt `FORWARDED_HOPS=0` (mọi người dùng chung một giới hạn).
- **Sao lưu**: service `backup` tạo bản sao lưu hằng tuần (DB + media + bản thảo) vào volume `backups`, nạp thử và đọc lại mỗi bản vừa tạo, tự xóa bản cũ quá 60 ngày, quản trị viên khôi phục được ngay từ trang quản trị; **quét mã độc**: service `clamav` quét mọi tệp tải lên. Cấu hình, đưa bản sao lưu ra ngoài máy chủ và **khôi phục**: [docs/SAO-LUU.md](docs/SAO-LUU.md).
- Giới hạn đăng nhập sai lưu trong bộ nhớ (1 instance). Phiên admin là cookie HttpOnly `dacsan_session` (SameSite=Strict, Secure khi SITE_URL là https), JS không đọc được token; script vẫn dùng được `Authorization: Bearer`.
- Mỗi lần đăng nhập là một phiên lưu ở máy chủ (bảng `user_sessions`). Đăng xuất thu hồi token ngay. Phiên hết hạn sau `SESSION_IDLE_MINUTES` phút không thao tác (mặc định 60) và tối đa 12 giờ. Đổi hoặc đặt lại mật khẩu, bật 2FA, quản trị viên đặt mật khẩu mới hoặc khóa tài khoản thì các phiên khác của người đó bị đăng xuất. "Tài khoản của tôi" có danh sách phiên và nút "Đăng xuất các thiết bị khác".
- Chính sách mật khẩu áp dụng ở mọi chỗ đặt mật khẩu: ít nhất 8 ký tự, có ít nhất 3 trong 4 loại (chữ hoa, chữ thường, chữ số, ký tự đặc biệt), không chứa tên tài khoản, không thuộc danh sách mật khẩu phổ biến. Tài khoản có mật khẩu cũ chưa đạt vẫn đăng nhập được nhưng trang quản trị nhắc đổi.
- Mỗi tài khoản tải tệp lên tối đa `UPLOAD_LIMIT` lần (mặc định 30) trong 15 phút. Mỗi ảnh chèn vào bài, kể cả ảnh trong tệp Word nhập vào, tính là một lần.
- Container backend và frontend không chạy bằng root. Bản production ghi nhật ký truy cập (Caddy) và giữ 90 ngày.
- Backend từ chối khởi động khi `JWT_SECRET`, `ADMIN_PASSWORD` hoặc `POSTGRES_PASSWORD` còn là giá trị mặc định/mẫu (hoặc `JWT_SECRET` ngắn hơn 32 ký tự). Riêng compose dev đặt `ALLOW_INSECURE_SECRETS=true` để chạy được với giá trị mẫu.
- Xác thực hai lớp (TOTP), bật ở "Tài khoản của tôi". **Bắt buộc** với tài khoản có quyền nhạy cảm (quản lý người dùng, vai trò, sao lưu, hộp thư đi, cấu hình SMTP; vai trò Quản trị viên có tất cả): chưa bật thì sau khi đăng nhập chỉ thấy màn hình cài 2FA, API trả 403, và không tắt được 2FA. Các tài khoản khác tùy chọn. Tắt việc bắt buộc bằng `REQUIRE_2FA=false` (không khuyến nghị). Mất điện thoại và mã dự phòng: người có quyền quản lý người dùng bấm "Tắt 2FA" ở dòng người dùng; không còn ai đăng nhập được thì chạy `docker compose exec backend python -m app.services.totp reset <email>`. Đổi `JWT_SECRET` làm hỏng 2FA đã cài của mọi người.
- Chatbot là tra cứu theo từ khóa, chưa dùng LLM.
- HTTPS có ở bản production (Caddy, `docker-compose.production.yml`); bản máy chủ thử nghiệm cần reverse proxy phía trước. Chưa có CI.
