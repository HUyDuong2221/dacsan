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

## T3. Luồng gửi bài — nhánh `dot1/t3-gui-bai` (30/12/2026)

Đã có sẵn: mã tra cứu ngẫu nhiên kèm email, tệp nằm ngoài `/media`, giới hạn tần suất, giới hạn 20 MB, gửi lại thư ở "Hộp thư đi".
Bổ sung: gửi trùng trong 10 phút trả lại mã cũ; kiểm tra nội dung tệp theo đuôi; lưu hồ sơ trước rồi mới tạo thư;
thư cho tác giả có tên bài (đã bỏ liên kết, tối đa 3 thư/địa chỉ/ngày); `SUBMISSION_NOTIFY_EMAILS`; chặn bấm gửi hai lần ở
trình duyệt. Không thêm migration.

- Kiểm tra: 148 kiểm thử, kiểm tra kiểu đạt. Trên stack riêng với máy thư giả:
  - [x] Gửi một bài (và gửi lại y hệt): 1 hồ sơ, 2 thư, tra cứu được bằng mã.
  - [x] Tắt máy thư rồi gửi: hồ sơ còn, thư "failed", gửi lại được, không trùng hồ sơ.
  - [x] Sai loại, giả đuôi, 21 MB bị từ chối bằng tiếng Việt; 19 MB qua được Next.
  - [x] Không đăng nhập không tải được bản thảo (401; `/media` 404).
- **Cần lưu ý khi phát hành:** thư cho tác giả nay chứa tên bài theo yêu cầu T3 (trước đây cố ý không chứa, để biểu mẫu
  không bị dùng gửi thư rác). Kiểm tra `FORWARDED_HOPS` trên máy chủ sau Cloudflare: nếu sai, mọi người gửi bài chung một
  địa chỉ IP và cả trang chỉ nhận 5 bài mỗi giờ.


## T4. Rà soát tên bài, tác giả, mục lục, cách đếm — nhánh `dot1/t4-ra-soat` (30/12/2026)

**Nguyên nhân tách sai (đã xác minh):** giả thuyết đúng với bộ nhập cũ `backend/app/importer.py` (đã gỡ khỏi mã, còn
trong lịch sử git): nó cắt ở dấu " - " đầu tiên và coi vế trái là tác giả. Bộ đọc mục lục hiện tại (`services/toc.py`)
chỉ tách khi vế trái viết IN HOA nên không lặp lại lỗi này; đã thêm kiểm thử với các ví dụ trong đặc tả để giữ như vậy.
Không sửa bộ đọc.

**Cho Ban biên tập duyệt (chưa sửa gì trên dữ liệu thật):**
- [ra-soat-bai.csv](ra-soat-bai.csv): đủ 389 bài công khai; 253 bài có nghi vấn, 187 bài có đề xuất lấy từ mục lục trong
  PDF của chính số đó (170 bài chỉ bổ sung tác giả, 17 bài sửa tên). Chỗ không khớp chắc chắn thì để trống đề xuất.
  Ghi "có" vào cột duyệt cho dòng đồng ý; có thể sửa hai cột đề xuất trước khi duyệt (để trống là giữ nguyên, ghi "-" ở
  cột tác giả đề xuất là xóa tác giả).
- [muc-luc-so-11-nhap.csv](muc-luc-so-11-nhap.csv): 19 mục của số 11, **chưa công bố**. Tệp PDF mở được (130 trang); không
  đọc được mục lục tự động vì mục lục nằm trên bìa, viết liền một đoạn, không có số trang. Số trang trong tệp là dò tìm
  trong thân số, cần đối chiếu; ô trống là không tìm thấy.

**Áp dụng sau khi duyệt** (cần Huy đồng ý vì ghi vào dữ liệu thật; sao lưu trước). Trong `deploy/docker/`:

    docker compose cp ra-soat-bai.csv backend:/tmp/rs.csv
    docker compose exec backend python -m app.services.ra_soat ap-dung /tmp/rs.csv                          # chạy thử
    docker compose exec backend python -m app.services.ra_soat ap-dung /tmp/rs.csv --ghi --nhat-ky /backups/ra-soat.json
    docker compose exec backend python -m app.services.ra_soat hoan-tac /backups/ra-soat.json --ghi         # nếu cần hoàn tác

Chỉ sửa tên và tác giả; đường dẫn bài giữ nguyên nên không cần chuyển hướng. Dòng đã bị sửa sau khi xuất sẽ được bỏ qua.

**Cách đếm bài (T4c):**
- 389 và 311 đến từ hai bộ dữ liệu khác nhau: trang thật có 389 bài; 311 là dữ liệu máy phát triển. 0 và 77 bài có toàn
  văn cũng vậy: 77 bài trên máy phát triển là chữ mẫu, trang thật chưa có toàn văn nào. Không công bố toàn văn khi chưa
  xác nhận bản quyền.
- Trong mã, trang chủ bỏ "trang đầu số" còn thẻ số, chi tiết số và tìm kiếm thì tính cả. Nay cả bốn nơi cùng bỏ; phần
  "Trang đầu số" vẫn hiện ở trang chi tiết số. Trang thật hiện không có mục nào loại này nên con số không đổi.
- Số chưa có mục lục vẫn hiện số bài theo ô "số bài in" do quản trị nhập (nếu có).

- Kiểm tra: toàn bộ kiểm thử backend đạt.
  - [x] CSV đủ 389 bài, có các ví dụ trong đặc tả.
  - [x] Trên bản sao (Postgres tạm, đã xóa): đánh dấu thử cả 187 đề xuất; chạy thử không đổi gì; ghi thật đổi đúng 187
    bài; chạy lại không đổi thêm.
  - [x] Hoàn tác trên bản sao: dữ liệu trở lại đúng như ban đầu.

## T5. Trợ lý tra cứu — nhánh `dot1/t5-tro-ly` (30/12/2026)

- Trang Tìm kiếm và trợ lý dùng chung một hàm tìm và xếp hạng (`services/chat_search.py`), không dùng mô hình AI.
  **Trang Tìm kiếm đổi cách khớp:** khớp nguyên từ (trước đây khớp cả một phần từ), bài phải có đủ mọi từ, gõ có dấu thì
  phân biệt dấu, kết quả xếp theo mức phù hợp (trước đây số mới trước).
- Trợ lý: tối đa 5 bài kèm "Xem tất cả kết quả"; lọc đúng số N và nói rõ khi số không có hoặc chưa công bố; hỏi tên rồi
  chỉ tìm ở ô tác giả; "Thể lệ gửi bài" dẫn tới `/trang/the-le-gui-bai`; không có kết quả thì nói không tìm thấy.
- Ngưỡng giới hạn tần suất đặt được bằng `SEARCH_RATE_LIMIT`, `CHAT_RATE_LIMIT`. Không thêm migration.
- Kiểm tra: toàn bộ kiểm thử backend và kiểm tra kiểu đạt; xem khung chat trên stack riêng (máy tính, điện thoại giả lập).
  - [x] Câu 1–6 đạt trong kiểm thử tự động (`tests/test_28_assistant.py`). Câu 1, 2 chạy thêm trên dữ liệu công khai
    thật: bài cần tìm đứng đầu, không lẫn bài "Vương Hữu Lễ" hay "Tiếng Dân".
  - [x] Bài gửi và bài chưa công bố không xuất hiện.
  - [ ] **Câu 7–10 chờ Ban biên tập chọn** (tên tác giả có dấu, chủ đề nhiều từ, đúng tên bài, số chưa công bố).
    Chưa đủ 10/10 nên trợ lý **giữ tắt** (`ASSISTANT_ENABLED=false`).

## T6. Thẻ chia sẻ — nhánh `dot1/t6-the-chia-se` (30/12/2026)

- Trang bài có title, description, thẻ Open Graph và ảnh bìa của số (chưa có bìa thì dùng logo). Không có lời dẫn thì
  mô tả ghép từ tên bài, tác giả, số, trang; phần nào trống thì bỏ. Sửa dấu thừa ở trích dẫn, thẻ bài và khối tiêu điểm
  khi bài không có tác giả.
- Tên miền lấy từ một biến `SITE_URL`. Sitemap và canonical đã viết nhưng **đang tắt** (`SEO_INDEXING=false`); khi đơn
  vị chủ quản chốt tên miền chính thức thì đặt `SITE_URL`, `SEO_INDEXING=true` rồi khởi động lại backend.
- robots.txt của trang thật: phần chặn bot AI do **Cloudflare** chèn ("BEGIN Cloudflare Managed content"), không nằm
  trong mã. Muốn đổi thì chỉnh trong bảng điều khiển Cloudflare. Chưa sửa gì.
- Kiểm tra: kiểm thử backend và kiểm tra kiểu đạt. Trên stack riêng:
  - [x] HTML từ máy chủ đủ thẻ ở 5 bài thuộc 5 số khác nhau.
  - [x] Bài không tác giả, không số trang: không có dấu thừa, không có "undefined".
  - [x] Tắt: không canonical, sitemap rỗng, robots không khai sitemap. Bật: đủ cả ba.
  - [ ] Chưa dán thử liên kết vào Zalo/Facebook (cần bản triển khai công khai).

## T7a. Nâng PDF.js — nhánh `dot1/t7-pdfjs` (30/12/2026)

- Khuyến cáo chính thức (github.com/mozilla/pdf.js/security/advisories): bản 3.11.174 dính CVE-2024-4367 (đến 4.1.392, vá ở
  4.2.67); trước đó đã chặn bằng `isEvalSupported: false`. Lỗi mới hơn GHSA-hq66-cqwq-w95j chỉ ảnh hưởng 5.6.83 đến trước
  6.2.108.
- Nâng lên **4.10.38** (giữ `isEvalSupported: false`). Không lên 6.x vì đòi Node 22.13, máy chủ không Docker đang dùng Node 20.
- Đổi kèm: worker được chép vào `public/` trước khi dev/build (`scripts/copy-pdf-worker.mjs`) vì Next 14 không build được
  worker dạng ES module. Luôn chạy qua `npm run dev` / `npm run build`, không gọi thẳng `next`.
- Quay lại bản cũ: `git revert` commit này rồi build lại.
- Kiểm tra: kiểm tra kiểu và build bản chạy thật đạt; `npm audit` không còn báo pdfjs-dist. Với PDF số 17 thật (144 trang)
  trên stack riêng: vẽ trang, ảnh thu nhỏ, mục lục, tìm và tô sáng, phóng to, xoay, khung điện thoại; không lỗi console.
  - [ ] Chưa thử điện thoại thật, Safari/iOS cũ, nút In.

## T7b. Nâng Next.js — nhánh `dot1/t7-nextjs` (30/12/2026)

**Chọn 16.5.3** (bản LTS đang hoạt động theo nextjs.org/support-policy). 14 đã hết hỗ trợ; 15 chỉ còn vá bảo mật đến
31/01/2027. Đã đọc hướng dẫn nâng cấp chính thức 14→15 và 15→16.

Thay đổi phá vỡ tương thích và cách xử lý:
- React 18.3 → 19.3 (cả kiểu TypeScript).
- `params`, `searchParams`, `cookies()`, `headers()` thành bất đồng bộ: sửa các trang và `previewQS()`.
- `middleware.ts` đổi tên thành `proxy.ts` (chạy bằng Node).
- Turbopack là mặc định: **giữ webpack** (`--webpack` trong `dev` và `build`) để không đổi cấu hình build.
- Thẻ meta có thể bị chèn sau `<head>`: tắt bằng `htmlLimitedBots`.
- Node tối thiểu 20.9 (hai kịch bản triển khai không Docker nay kiểm tra đúng mức này).

**Quay lại bản cũ:** Docker: `git revert` commit này (hoặc về nhánh trước) rồi `up -d --build`; không đổi dữ liệu nên
không cần khôi phục gì. Không Docker: chạy lại kịch bản triển khai từ mã cũ.

- Kiểm tra: kiểm tra kiểu, build bản chạy thật, `next dev` khởi động đạt; `npm audit` không còn báo `next`. Trên stack
  riêng, khung máy tính và điện thoại giả lập:
  - [x] Đăng nhập, gửi bài, tìm kiếm, mở PDF, điều hướng và quay lại, tải tệp.
  - [x] Xem trước số chưa công bố, trang bảo trì, trang 404, header bảo mật, thẻ chia sẻ.
  - [ ] Chưa thử điện thoại thật, chưa thử triển khai không Docker.

**Còn lại:** Node 20 đã hết hạn hỗ trợ (30/04/2026), nên lên Node 22 ở một việc riêng. `npm audit` còn báo `es-toolkit`
(qua CKEditor) và `tar`, ngoài phạm vi T7.

**Đã gộp T7a và T7b** (nhánh `dot1/gop`): lockfile tạo lại bằng `npm install`.
- Kiểm tra bản gộp: 164 kiểm thử backend, kiểm tra kiểu, build và ảnh Docker đạt; mở các trang chính và trình đọc PDF bằng
  Edge (khung máy tính, điện thoại giả lập) không lỗi. Chưa thử điện thoại thật.

## Hoàn thiện CMS và quy trình xuất bản — nhánh `feat/quy-trinh-xuat-ban` (30/12/2026)

**Quy trình bài gửi:** màn hình quyết định, mời và theo dõi phản biện, lịch sử, đưa vào mục lục; thư mời, thư nhắc hạn (tay và
tự động), thư báo quyết định; tác giả nộp bản sửa tại trang tra cứu, bản cũ được giữ.

**CMS:** hẹn giờ công bố, lịch sử phiên bản (30 bản), bản nháp tự lưu, mỗi mục quản trị một địa chỉ, trang "Việc cần làm".

**CSDL:** Alembic `0019` (thêm cột `publish_at`, bảng `content_versions`, `submission_files`). Chỉ thêm, không sửa dữ liệu cũ.
Sao lưu trước khi triển khai.

**Quay lại bản cũ:** mã cũ không biết phiên bản `0019`, nên trước khi chạy mã cũ phải khôi phục bản sao lưu hoặc hạ phiên bản
bằng Alembic (mất lịch sử phiên bản và danh sách bản thảo cũ).

- Kiểm tra: toàn bộ kiểm thử backend, kiểm tra kiểu, build và ảnh Docker đạt; đi trọn quy trình bằng Edge trên stack riêng
  (Postgres, khung máy tính và điện thoại giả lập).
  - [ ] Chưa gửi thư qua máy chủ SMTP thật, chưa thử điện thoại thật, chưa thử triển khai không Docker.
- Liên kết phản biện được che trong Hộp thư đi sau khi gửi. Thư *chưa gửi được* vẫn giữ liên kết để còn gửi lại.

**Chưa làm:** thư viện ảnh/tệp dùng chung và dọn tệp thừa, khóa ngoại số ↔ chuyên mục, phân trang phía máy chủ, CI.

## Giao diện, trải nghiệm đọc, hồ sơ tác giả, SEO — nhánh `feat/doc-tac-gia-seo` (30/12/2026)

**Giao diện:** trang trong dùng đầu trang gọn (logo nằm trong thanh menu), còn hai kiểu chữ, trang lỗi và trang 404 có ô tìm
kiếm, liên kết "bỏ qua menu" cho bàn phím, tô từ khớp ở kết quả tìm kiếm.

**Đọc bài:** cỡ chữ, kiểu chữ, nền sáng/ngà/tối; vạch tiến độ; đọc tiếp chỗ đang dở (cả trình đọc PDF); mục đang đọc trong
"Nội dung bài"; trích dẫn BibTeX và RIS; bài liên quan theo chủ đề; bản in gọn.

**Tác giả:** trang `/tac-gia`, hồ sơ từng người, quản trị › Tác giả có gợi ý tên. Bài gắn theo họ tên.

**SEO:** mô tả và thẻ chia sẻ cho mọi trang, dữ liệu có cấu trúc, `/rss.xml`, sitemap có trang tác giả. Canonical và sitemap chỉ
bật khi `SEO_INDEXING=true` và `SITE_URL` đúng tên miền chính thức.

**CSDL:** Alembic `0020` (bảng `authors`; thêm quyền `authors.manage` cho vai trò Biên tập viên). Vai trò tự tạo phải đánh dấu quyền
này bằng tay. Sao lưu trước khi triển khai.

**Quay lại bản cũ:** hạ về `0019_publishing_workflow` bằng Alembic (mất các hồ sơ tác giả) trước khi chạy mã cũ, hoặc khôi phục bản
sao lưu.

- Kiểm tra: toàn bộ kiểm thử backend, kiểm tra kiểu, build và ảnh Docker đạt; mở các trang công khai bằng Edge ở ba bề rộng
  (1366, 1024, 390) trên stack riêng: không tràn ngang, không lỗi console, tương phản chữ đạt 4,5 ở trang đọc.
  - [ ] Chưa thử điện thoại thật, chưa kiểm tra bằng công cụ của Google (cần tên miền công khai).

**Chưa làm:** nhập toàn văn cho số cũ, tìm trong nội dung PDF, phân trang phía máy chủ.
