# Hướng dẫn đăng số đặc san và mục lục lên website

Dành cho biên tập viên. Mọi thao tác thực hiện tại trang quản trị: **`https://<tên-miền>/admin`**.

## 1. Đăng nhập

1. Mở `/admin`, nhập email và mật khẩu do quản trị viên cấp.
2. Đăng nhập xong, menu bên trái có các nhóm: **Nội dung** (Số đặc san, Bài viết, Tác giả, Bài gửi, Chuyên mục, Trang nội dung), **Truyền thông** (Hoạt động, Loại hoạt động), **Báo cáo** (Thống kê) và **Hệ thống** (Giao diện; Người dùng › Danh sách người dùng, Quản lý vai trò; Email › Đăng ký email, Hộp thư đi; Sao lưu và bảo mật tệp; Nhật ký hoạt động). Mỗi người chỉ thấy các mục đúng với vai trò của mình (xem mục 8).
3. Hết phiên (khoảng 12 giờ) hoặc đăng nhập sai nhiều lần sẽ bị yêu cầu thử lại sau. Dùng nút **Đăng xuất** khi xong việc.
4. **Quên mật khẩu?** ở màn hình đăng nhập: nhập email, hệ thống gửi liên kết đặt mật khẩu mới (hiệu lực 60 phút, dùng một lần).
5. **Đăng ký tài khoản** ở màn hình đăng nhập: cộng tác viên tự đăng ký (họ tên, email, mật khẩu, đơn vị). Tài khoản ở trạng thái *Chờ duyệt* cho tới khi quản trị viên duyệt (xem mục 8); khi được duyệt, người đăng ký nhận email báo.

## 2. Quy trình đăng một số mới (làm theo thứ tự)

Mô hình: một **số đặc san** có một **mục lục** gồm nhiều dòng (chuyên mục, tác giả, tiêu đề, trang in). Mục lục được quản lý ngay trong số đặc san, không có mục “Bài viết” riêng. Dòng nào có thêm **toàn văn** thì người đọc đọc được trên web; không thì hiện “chỉ có trong bản in”.

### Bước 1. Thêm số đặc san mới
Vào thẻ **Số đặc san** → **+ Thêm số đặc san mới**:

| Ô | Điền gì |
|---|---|
| Số đặc san * | Số thứ tự, ví dụ `18` (không được trùng số đã có) |
| Ngày đăng * | Ngày công bố số. Hệ thống tự tạo nhãn hiển thị từ hai ô này, ví dụ `Số 18 (8-2026)` |
| Chủ đề * | Chủ đề chính của số |
| Giới thiệu | 2–3 câu mô tả số |
| Ảnh bìa | Chọn tệp ảnh (jpg, png, webp) |
| Tệp PDF | Chọn tệp PDF bản in (tối đa 50MB) |
| Số trang | Ví dụ `136` |
| Công bố trên website | **Chỉ đánh dấu khi đã sẵn sàng công bố.** Chưa đánh dấu thì số và mục lục của số không hiện ra ngoài |

Bấm **Lưu**. Nếu bìa/PDF chưa có, có thể bổ sung sau bằng nút **Sửa**.

### Bước 1b. Tạo mục lục tự động từ tệp PDF (khuyến nghị)
Sau khi đã tải **Tệp PDF** lên cho số đặc san:

1. Ở thẻ **Số đặc san**, bấm **Mục lục** ở dòng của số đó, rồi bấm **Tạo mục lục từ PDF**.
2. Hệ thống đọc mục lục trong PDF (ưu tiên bookmark của PDF, nếu không có thì đọc trang "Mục lục" dạng chữ) và hiện bảng đề xuất: chuyên mục, tác giả, tiêu đề, số trang.
3. **Kiểm tra và sửa trực tiếp trong bảng** (tác giả in hoa được tự đổi thành chữ thường đầu từ; tiêu đề nhiều dòng được nối lại). Bỏ đánh dấu các dòng không muốn thêm.
4. Bấm **Thêm … dòng vào mục lục**. Chuyên mục chưa có sẽ được tạo mới; tên chuyên mục khớp với chuyên mục đã có (không phân biệt dấu) thì dùng lại.

Lưu ý: chức năng chỉ lấy **mục lục**, không lấy nội dung bài. Bấm lại lần nữa không tạo trùng các dòng đã có. Nếu báo "Không nhận diện được mục lục" thì PDF không có bookmark và trang mục lục không đúng dạng dòng "Tiêu đề … số trang"; khi đó hãy nhập từng dòng ở Bước 3.

### Bước 1c. Tạo bài viết riêng, có thể lấy nội dung từ tệp PDF (tùy chọn)
Dùng khi muốn đăng một bài đọc trực tiếp trên web mà không thuộc số đặc san nào. Vào menu **Nội dung › Bài viết** (biên tập viên và quản trị viên). Bài viết đọc tại `/bai-viet/<đường dẫn>` bằng kiểu chữ Times New Roman.

1. Bấm **Thêm bài viết**. Ở đầu form có khung **Tạo nội dung từ PDF** (bấm để mở).
2. **Chọn tệp PDF** (cả số đặc san hoặc riêng một bài, tối đa 50MB, PDF có lớp chữ, không phải bản scan). Tệp chỉ dùng để xử lý, không công khai và tự xóa sau 24 giờ.
3. Nhập **Từ trang – Đến trang** (có ảnh trang để đối chiếu), chọn có **lấy ảnh** hay không, bấm **Đưa vào bài viết**.
4. Hệ thống điền sẵn **Tiêu đề, Tác giả** (chỉ khi các ô này còn trống) và **Toàn văn** vào form; ảnh lấy từ PDF nằm sẵn trong bài, chú thích in nghiêng cạnh ảnh được gắn làm chú thích. Nếu bài đã có nội dung, hệ thống hỏi có thêm vào cuối bài không, nên có thể lấy nhiều dải trang liên tiếp.
5. Ô **Toàn văn** là trình soạn thảo giống mục Hoạt động (định dạng chữ, đề mục, danh sách, bảng, chèn ảnh, nhập từ Word). Đọc lại và sửa, nhất là tên riêng, số liệu và chỗ ngắt đoạn; đánh dấu **Công bố trên website** khi sẵn sàng (hoặc để chưa đánh dấu để lưu nháp), rồi bấm **Lưu**.

Cũng ở **Nội dung › Bài viết**: sửa nội dung, đổi ngày đăng, công bố hoặc ẩn, xóa bài. Danh sách công khai ở `/bai-viet`; muốn hiện trên thanh menu, thêm mục liên kết `/bai-viet` ở **Giao diện › Menu điều hướng**. Bài viết không gửi thư báo cho người đăng ký nhận tin.

Lưu ý: bài xếp hai cột, bài có bảng, biểu đồ hoặc khung chữ đặc biệt có thể cần sửa tay nhiều hơn. Dòng chạy đầu trang, số trang và chữ cái lớn đầu bài được xử lý tự động. Ảnh không dùng đến vẫn nằm lại trong kho ảnh của site.

### Bước 2. Kiểm tra chuyên mục
Thẻ **Chuyên mục** liệt kê các chuyên mục và thứ tự hiển thị (số nhỏ hiện trước). Thêm chuyên mục mới nếu cần, ví dụ "Khoa học đời sống".

### Bước 3. Chỉnh mục lục của số
Ở thẻ **Số đặc san**, bấm **Mục lục** ở dòng của số đó. Tại đây bạn có thể **+ Thêm dòng mục lục**, **Sửa**, **Xóa** từng dòng:

| Ô | Điền gì |
|---|---|
| Thứ tự | Số thứ tự theo mục lục bản in: 0, 1, 2… (số nhỏ hiện trước) |
| Chuyên mục | Chọn chuyên mục |
| Tác giả | Tên tác giả như bản in |
| Tiêu đề * | Tiêu đề trong mục lục |
| Trang in | Ví dụ `tr. 13` (giữ đúng dạng "tr. số") |
| Thuộc "Trang đầu số" | Đánh dấu cho các mục như "Lời thưa", "Lãnh đạo Ban chấp hành". Chúng hiện ở khung "Trang đầu số" |
| Lời dẫn, Toàn văn | **Tùy chọn.** Có toàn văn thì người đọc đọc được trên web (xem mục 3). Để trống = chỉ có bản in |
| Hiện ở mục Nghiên cứu – Trao đổi | Đánh dấu nếu muốn dòng này xuất hiện ở trang Nghiên cứu – Trao đổi |
| Hiện ở slide trang chủ + Đoạn trích | Đánh dấu để dòng này nổi bật ở đầu trang chủ (nên chọn 4–6 dòng) |

Mục lục **hiện ra ngoài khi số đặc san được đánh dấu “Công bố trên website”**. Không có trạng thái nháp riêng cho từng dòng.

## 3. Cách viết ô "Toàn văn" (tùy chọn)

Chỉ dùng 3 quy tắc:

```
Đoạn mở đầu viết bình thường.

Đoạn thứ hai: cách đoạn trước đúng MỘT dòng trống.

## Tên đề mục

Nội dung dưới đề mục.

![Chú thích ảnh](/media/ten-anh.jpg)
```

- **Đoạn văn**: cách nhau bằng một dòng trống. Không cần gõ xuống dòng giữa đoạn.
- **Đề mục**: dòng bắt đầu bằng `## ` (hai dấu thăng rồi dấu cách). Các đề mục tự thành mục lục bên trái bài.
- **Ảnh**: `![chú thích](đường-dẫn-ảnh)` trên một dòng riêng. Đường dẫn bắt đầu bằng `/media/` hoặc `https://`.
- Chưa hỗ trợ in đậm, in nghiêng, liên kết, bảng, danh sách. Nếu dán từ Word, hãy dán dạng văn bản thuần rồi chèn lại đề mục.
- Mẹo: soạn trước ở Word/Notepad rồi dán vào, tránh mất nội dung nếu trình duyệt tải lại.

### Lấy đường dẫn cho ảnh trong bài
Hệ thống chưa có thư viện ảnh riêng. Cách làm hiện tại:
1. Mở một biểu mẫu có ô tải tệp (ví dụ **Hoạt động → + Thêm mới → ô Tệp đính kèm**), chọn ảnh.
2. Ô bên cạnh sẽ hiện đường dẫn dạng `/media/xxxx.jpg`. Sao chép nó.
3. Bấm **Hủy** (không cần lưu), quay lại bài và dán vào cú pháp ảnh ở trên.

Tệp được phép tải lên: jpg, jpeg, png, webp, pdf, doc, docx, xls, xlsx, tối đa 50MB.

## 4. Các nội dung khác

- **Tác giả** (quyền *Quản lý hồ sơ tác giả*): mỗi hồ sơ là một trang công khai ở `/tac-gia` gồm học vị, nơi công tác, ảnh, giới thiệu và danh sách bài.
  - Tạo nhanh: khung *Tên trong bài chưa có hồ sơ* liệt kê các tên đang ghi ở bài đã công bố; bấm một tên để mở form điền sẵn.
  - Bài tự gắn vào hồ sơ theo **họ tên**, không cần chọn tay. Học vị (TS., ThS.…) không ảnh hưởng. Tác giả từng ghi tên khác (bút danh, viết tắt) thì thêm vào ô *Cách ghi tên khác*.
  - Đánh dấu **Hiển thị trên website** thì trang mới hiện. Chỉ đăng thông tin và ảnh mà tác giả đã đồng ý công khai.
  - Hai người trùng cả họ tên sẽ chung một danh sách bài: hệ thống chưa phân biệt được.
- **Hoạt động** (trang chủ, khối "Tin hoạt động", và trang Tin hoạt động): tiêu đề, loại, ngày, nội dung (có *Nhập từ Word*), tệp đính kèm, liên kết tới bài gốc. Bỏ đánh dấu *Hiển thị* để ẩn.
- **Giao diện › Thông tin website** (quyền *Giao diện*): sửa chữ ở đầu trang và chân trang: tên cơ quan chủ quản, mã ISSN, người chịu trách nhiệm xuất bản, biên tập (mỗi người một dòng), địa chỉ liên hệ, giấy phép, ghi chú bản quyền và lời giới thiệu ở trang chủ. Sửa trong ô, xem trước chân trang ở cuối trang rồi bấm **Lưu thay đổi** (hoặc **Hoàn tác** nếu gõ nhầm). Ô để trống thì phần đó không hiện.
- **Email › Đăng ký email**: danh sách người đăng ký nhận tin. Người đăng ký phải bấm liên kết trong email xác nhận (cột *Đã xác nhận*); chỉ người đã xác nhận mới nhận thư báo số mới. Mỗi thư có liên kết để người nhận tự hủy đăng ký.
- **Thư báo số mới (tự động)**: khi một số được đánh dấu **Công bố trên website** lần đầu, hệ thống tự gửi mỗi người đã xác nhận đăng ký nhận tin một thư báo số mới (tên số, giới thiệu, danh sách bài, liên kết đọc). Trước khi công bố, trang quản trị hỏi xác nhận. Mỗi số chỉ gửi một lần: sửa số, hoặc bỏ công bố rồi công bố lại, không gửi thêm. Vì vậy nên nhập xong mục lục rồi mới công bố. Kết quả gửi xem ở **Email › Hộp thư đi**.
- **Email › Hộp thư đi** (quản trị viên): mọi email hệ thống gửi (đặt lại mật khẩu, báo đăng ký tài khoản, duyệt tài khoản, xác nhận nhận tin, thư báo số mới), kèm trạng thái *Đã gửi / Gửi lỗi / Chưa cấu hình SMTP*, nội dung thư, nút **Gửi lại** và ô **Gửi thư thử**. Chưa cấu hình máy chủ gửi thư (SMTP) thì thư vẫn được lưu ở đây để xem và gửi tay.
- **Trang nội dung** (quản trị viên, biên tập viên): các trang Giới thiệu, Ban biên tập, Hỏi đáp… hiện tại `/trang/<đường dẫn>` và ở cột "Thông tin" dưới chân trang. Soạn bằng ô nội dung (có *Nhập từ Word*); Hỏi đáp nên để mỗi câu hỏi là một Đề mục. Bỏ đánh dấu *Hiển thị* để ẩn trang. Ô *Tệp đính kèm* nhận tệp Word hoặc PDF: người đọc có nút tải về, riêng tệp PDF còn được hiện luôn trên trang.
- **Thể lệ gửi bài**: là một Trang nội dung có sẵn, đường dẫn `the-le-gui-bai`. Ô cam kết trong form Gửi bài liên kết tới trang này. Soạn nội dung thể lệ ở đây hoặc tải bản thể lệ (Word/PDF) vào ô *Tệp đính kèm*. Không đổi đường dẫn và không xóa trang này, nếu không liên kết trong form sẽ hỏng.
- **Giao diện › Banner trang chủ** (quản trị viên):
  - *Danh sách banner*: mỗi banner có ảnh, **vị trí** (đầu trang, dưới Tiêu điểm, trên Chuyên mục, trên Tin hoạt động, trên Kho lưu trữ, cuối trang), thứ tự, liên kết khi bấm (tùy chọn), mô tả ảnh. Các banner **cùng vị trí tự chạy thành slider** (có nút ‹ ›, vuốt được trên điện thoại, tự dừng khi rê chuột vào); một banner thì hiện ảnh tĩnh. Bỏ đánh dấu *Hiển thị* để ẩn tạm.
  - *Cấu hình theo vị trí*: **Hiển thị** (bỏ đánh dấu để tạm ẩn cả vị trí, mọi banner ở đó không hiện nhưng vẫn giữ nguyên; bấm *Lưu cấu hình vị trí*), chiều cao trên máy tính và điện thoại, độ rộng (theo khung nội dung hoặc tràn màn hình), cách hiện ảnh (cắt cho vừa khung hoặc hiện đủ ảnh), thời gian tự chuyển. Nên dùng ảnh cùng tỉ lệ với khung để không bị cắt mất chữ.
- **Giao diện › Menu điều hướng** (quản trị viên): thêm, đổi tên, sắp thứ tự, xóa các mục trên thanh menu. Có thể chọn nhanh các Trang nội dung, hoặc nhập liên kết tới trang web bên ngoài (`https://…`, mở ở tab mới). Bỏ đánh dấu cột *Hiển thị* để tạm ẩn một mục khỏi website mà vẫn giữ trong danh sách (cần ít nhất một mục đang hiển thị). *Dùng menu mặc định* để trở về menu ban đầu.
- **Giao diện › Bố cục trang chủ** (quản trị viên): các khối của trang chủ theo thứ tự từ trên xuống: *Tiêu điểm và Số mới nhất*, *Dải số liệu*, *Chuyên mục*, *Bài viết*, *Tin hoạt động*, *Kho lưu trữ*, *Gửi bài và Đăng ký nhận tin*. Bỏ đánh dấu **Hiển thị** để ẩn một khối (dữ liệu không mất), dùng nút ↑ ↓ để đổi thứ tự, sửa **tiêu đề hiển thị** của khối và **số mục** (khối Bài viết). Muốn có danh sách bài viết ở trang chủ: đánh dấu **Hiển thị** cho khối **Bài viết**, đặt vị trí và số bài; khối lấy các bài đã *công bố* ở Nội dung › Bài viết (mới nhất trước) và tự ẩn khi chưa có bài nào. Banner đi theo khối đứng ngay sau nó. *Dùng bố cục mặc định* để trở về như ban đầu.
- **Báo cáo › Thống kê** (quản trị viên, biên tập viên): chọn kỳ (7 ngày, 30 ngày, 90 ngày, năm nay, 12 tháng hoặc tự chọn từ ngày–đến ngày).
  - *Bài gửi*: số bài nhận được, tỷ lệ chấp nhận (trên số bài đã có quyết định Chấp nhận/Từ chối), thời gian trung bình đến quyết định, thời gian phản hồi đầu tiên, số bài theo trạng thái và theo tháng.
  - *Lượt xem và lượt tải*: lượt xem trang (mục lục số và trang bài), lượt đọc PDF, lượt tải PDF; biểu đồ theo ngày (rê chuột để xem số, hoặc bấm *Xem bảng số liệu*); bài và số được xem nhiều nhất. Không tính máy tìm kiếm, số chưa công bố và lượt lặp lại của cùng người đọc trong 30 phút.
  - **Xuất Excel**: tải tệp .xlsx của kỳ đang chọn, gồm các sheet Tổng quan, Bài gửi theo tháng / theo trạng thái, danh sách Bài gửi, Lượt theo bài, Lượt theo số, Lượt theo ngày.
- **Sao lưu và bảo mật tệp** (quản trị viên): thời điểm và kết quả bản sao lưu gần nhất (tự chạy mỗi tuần một lần, bản cũ quá 2 tháng tự xóa), nút **Sao lưu ngay**, danh sách bản sao lưu với nút **Tải về**; trạng thái máy quét mã độc. Tệp tải lên có mã độc sẽ bị chặn và ghi vào Nhật ký. Hãy định kỳ tải một bản sao lưu về lưu ở nơi khác. Nút **Khôi phục** đưa **toàn bộ website** về thời điểm của bản đã chọn (phải nhập lại mật khẩu và gõ `KHÔI PHỤC`): những gì tạo hoặc sửa sau đó sẽ mất, mọi người phải đăng nhập lại; hệ thống tự sao lưu hiện trạng trước, nên khôi phục nhầm vẫn quay lại được. Trong lúc sao lưu hoặc khôi phục, mọi trang hiện thông báo **Website đang bảo trì** và tự trở lại khi xong. Chi tiết và cách khôi phục bằng lệnh: `docs/SAO-LUU.md`.
- **Nhật ký hoạt động** (quản trị viên): mọi thao tác thêm, sửa, xóa trong trang quản trị và các lần đăng nhập (kể cả đăng nhập sai), kèm người thực hiện, thời điểm, IP. Lọc theo đối tượng, thao tác, người, ngày, từ khóa.

## 5. Sửa, ẩn và xóa

- **Sửa**: bấm *Sửa* ở dòng tương ứng, chỉnh rồi *Lưu*.
- **Ẩn tạm cả số và mục lục**: bỏ đánh dấu *Công bố trên website* của số (không mất dữ liệu).
- **Xóa**: nút *Xóa* sẽ xóa vĩnh viễn, không hoàn tác. **Xóa một số đặc san sẽ xóa luôn toàn bộ mục lục của số đó.** Muốn gỡ tạm, hãy bỏ đánh dấu *Công bố trên website* thay vì xóa.
- **Hẹn giờ công bố** (số đặc san, bài viết): chọn ngày giờ ở ô *Hẹn giờ công bố* rồi *Lưu*, để trống ô *Công bố trên website*. Đến giờ, nội dung tự hiện ra ngoài (chậm tối đa khoảng một phút). Với số mới, thư báo cũng gửi tới người đăng ký vào lúc đó. Muốn hủy thì xóa ngày giờ rồi *Lưu*. Cần quyền **Công bố**.
- **Lịch sử phiên bản**: trong form sửa, bấm *Lịch sử phiên bản*, chọn bản cũ, bấm *Đưa vào form*, kiểm tra rồi *Lưu*. Mỗi mục giữ 30 bản gần nhất. Xóa một mục thì lịch sử của mục đó cũng mất.
- **Bản nháp tự lưu**: đang nhập mà đóng tab hay mất mạng thì lần sau mở lại form sẽ có nút khôi phục. Bản nháp chỉ nằm trên trình duyệt đang dùng và bị xóa khi *Đăng xuất*.
- Ô **Lọc nhanh** phía trên bảng giúp tìm theo tiêu đề, tác giả, số…

## 6. Xử lý sự cố

| Hiện tượng | Nguyên nhân thường gặp |
|---|---|
| Đã lưu mục lục nhưng không thấy trên web | **Số đặc san chưa đánh dấu Công bố trên website** |
| Báo "Dữ liệu trùng hoặc tham chiếu không hợp lệ" | Số đặc san bị trùng số thứ tự, hoặc tên chuyên mục bị trùng |
| Báo "Thiếu trường: …" | Chưa điền ô có dấu `*` |
| Bài hiện "Chưa có toàn văn" | Ô *Toàn văn* đang để trống |
| Đề mục không thành chữ lớn | Thiếu dấu cách sau `##`, hoặc `##` không nằm đầu dòng |
| Ảnh trong toàn văn không hiện | Đường dẫn sai hoặc không bắt đầu bằng `/media/` hay `https://` |
| Báo "Định dạng không được phép" / "Tệp vượt quá 50MB" | Nén bớt PDF hoặc đổi sang định dạng được phép |
| Bị đẩy ra màn hình đăng nhập | Phiên hết hạn, đăng nhập lại (nội dung chưa lưu sẽ mất) |

## 7. Danh sách kiểm tra trước khi công bố một số

- [ ] Số đặc san có ngày đăng, bìa, PDF, số trang, chủ đề đúng
- [ ] Mọi dòng mục lục đúng chuyên mục, *Thứ tự* và *Trang in* khớp bản in
- [ ] Các mục "Lời thưa", "Lãnh đạo…" đã đánh dấu *Trang đầu số*
- [ ] Chọn 4–6 dòng nổi bật cho slide và điền đoạn trích
- [ ] Bấm **Xem trước** ở dòng số đặc san để xem số chưa công bố đúng như người đọc sẽ thấy (mục lục, trang bài, PDF; liên kết có hiệu lực 2 giờ, đầu trang có dải vàng "Bản xem trước")
- [ ] Cuối cùng mới đánh dấu **Công bố trên website** cho số (lần công bố đầu tiên sẽ tự gửi thư báo số mới tới người đăng ký nhận tin)

## 8. Người dùng và phân quyền (dành cho quản trị viên)

Menu **Người dùng › Danh sách người dùng** → **Thêm người dùng**: nhập email đăng nhập, họ tên, vai trò và mật khẩu (tối thiểu 8 ký tự), rồi gửi thông tin đăng nhập cho người đó. Người dùng tự đổi mật khẩu bằng nút **Đổi mật khẩu** ở đầu trang quản trị.

Mỗi người dùng giữ **một vai trò**; vai trò quyết định người đó thấy mục nào trong menu và được làm gì. Hệ thống có sẵn ba vai trò:

| Vai trò | Được làm gì (thiết lập ban đầu) |
|---|---|
| **Quản trị viên** | Toàn quyền: gồm quản lý người dùng, cấu hình site, danh sách đăng ký email, xóa bài gửi |
| **Biên tập viên** | Số đặc san (tạo, sửa, **công bố**, xóa), mục lục, chuyên mục, hoạt động, bài viết, hồ sơ tác giả, tạo mục lục từ PDF, **xử lý bài gửi** |
| **Cộng tác viên** | Chỉ **nhập/sửa mục lục và toàn văn của số chưa công bố**. Không công bố số, không tạo/xóa số, không xóa dòng mục lục, không xem bài gửi |

### Quản lý vai trò

Menu **Người dùng › Quản lý vai trò** liệt kê các vai trò, số chức năng và số người đang giữ.

- **Thêm vai trò**: bấm **+ Thêm vai trò**, đặt tên (ví dụ *Người duyệt bài*), đánh dấu các chức năng được dùng rồi **Lưu vai trò**. Sau đó vào **Danh sách người dùng** để gán vai trò này cho từng người.
- Một số chức năng cần chức năng khác đi kèm (ví dụ *Công bố bài viết* cần *Đăng bài*): hệ thống tự đánh dấu giúp.
- **Số đặc san và mục lục** chung một nhóm: *Tạo, sửa số đặc san* gồm luôn tạo, sửa mục lục, toàn văn và tạo mục lục từ PDF; *Xóa số đặc san* gồm xóa dòng mục lục; *Công bố* gồm sửa số và mục lục đã công bố. *Chỉ nhập, sửa mục lục và toàn văn* dành cho người không được tạo hay sửa số (cộng tác viên).
- Muốn đăng nội dung ra website cần quyền **Công bố**. Người không có quyền này chỉ soạn được bản chưa công bố và không sửa được nội dung đã công bố.
- Sửa vai trò có hiệu lực **ngay** với mọi người đang giữ vai trò đó (họ tải lại trang để thấy menu mới).
- **Quản trị viên** luôn toàn quyền, không sửa hay xóa được. **Cộng tác viên** là vai trò của tài khoản tự đăng ký, sửa được nhưng không xóa được. Các vai trò khác chỉ xóa được khi không còn ai giữ.
- Chức năng gắn nhãn **Nhạy cảm** (người dùng, vai trò, hộp thư đi, sao lưu) cho phép chi phối tài khoản hoặc toàn bộ dữ liệu: chỉ cấp cho người thật sự tin cậy. Người không phải quản trị viên chỉ cấp được những chức năng mình đang có, và không đụng được tới tài khoản quản trị.

Quy trình gợi ý: cộng tác viên nhập mục lục và toàn văn khi số còn ở trạng thái chưa công bố, biên tập viên kiểm tra rồi đánh dấu **Công bố trên website**. Sau khi số đã công bố, cộng tác viên không sửa được nữa.

- Đổi vai trò hoặc **khóa tài khoản** (bỏ đánh dấu *Đang hoạt động*) có hiệu lực **ngay lập tức**, kể cả khi người đó đang đăng nhập.
- Quên mật khẩu: người dùng tự bấm **Quên mật khẩu?** ở màn hình đăng nhập (cần đã cấu hình email), hoặc quản trị viên mở **Sửa** người dùng và nhập mật khẩu mới (để trống ô mật khẩu = giữ nguyên).
- **Duyệt tài khoản tự đăng ký**: số cạnh mục *Người dùng* là số tài khoản *Chờ duyệt* (quản trị viên cũng nhận email báo). Mở **Sửa**, kiểm tra thông tin, chọn vai trò, đánh dấu **Đang hoạt động** rồi Lưu: tài khoản được duyệt và người đăng ký nhận email. Không hợp lệ thì **Xóa**.
- Hệ thống không cho tự xóa/tự đổi vai trò/tự khóa mình, và luôn giữ ít nhất một quản trị viên đang hoạt động.

## 9. Bài gửi từ tác giả

Người ngoài gửi bản thảo tại trang **/gui-bai** (nút **Gửi bài** trên thanh menu), không cần tài khoản: họ điền họ tên, email, tiêu đề, tóm tắt, chọn chuyên mục đề xuất, tải bản thảo (Word, PDF hoặc .odt, tối đa 20MB) và đánh dấu cam kết bản quyền. Sau khi gửi, tác giả nhận một **mã tra cứu** 8 ký tự và dùng mã cùng email để xem tình trạng tại **/gui-bai/theo-doi**.

Trang **Việc cần làm** (mở đầu tiên sau khi đăng nhập) cho biết có bao nhiêu bài mới, bài chờ quyết định, phản biện quá hạn. Bấm vào một dòng để mở đúng danh sách.

Ban biên tập xử lý ở thẻ **Bài gửi** (quản trị viên và biên tập viên). Bấm **Xem** ở dòng bài gửi rồi làm theo thứ tự:
1. **Tải bản thảo**, đọc thông tin tác giả và tóm tắt.
2. **Mời phản biện** (nếu cần): nhập tên, email, hạn gửi đánh giá. Phản biện viên nhận thư có liên kết riêng, không cần tài khoản và không thấy tên tác giả. Liên kết chỉ hiện một lần lúc mời; làm mất thì bấm **Gửi lại thư mời** (liên kết cũ hết hiệu lực). Mời nhầm người thì **Hủy lời mời**.
3. **Nhắc hạn**: bấm khi cần. Hệ thống cũng tự nhắc một lần khi còn 3 ngày và một lần khi đã quá hạn.
4. **Quyết định**: chọn trạng thái mới, ghi **ghi chú nội bộ** (bắt buộc, chỉ ban biên tập thấy) và **nội dung gửi tác giả**. Có thể chèn nhận xét của phản biện, tên phản biện không bị lộ. Tác giả nhận thư và cũng thấy nội dung này khi tra cứu.
5. Chọn **Yêu cầu sửa** thì tác giả nộp bản sửa ngay tại trang tra cứu. Bài tự quay về **Đang xét duyệt**, ban biên tập nhận thư báo, bản cũ vẫn tải lại được.
6. **Đưa vào mục lục**: bài **Đã nhận đăng** được chuyển thành một dòng mục lục của số *chưa công bố*. Sau đó vào **Số đặc san › Mục lục** để nhập số trang và toàn văn.

Khung **Lịch sử** ghi lại mọi bước, ai làm và lúc nào. Khung **Trao đổi khác với tác giả** dùng để gửi thư không kèm quyết định.

Máy chủ chưa cấu hình email (SMTP) thì **không thư nào được gửi**, kể cả thư nhắc tự động. Khi đó hãy chép liên kết phản biện và tự gửi cho phản biện viên.

Bản thảo được lưu riêng, không có đường dẫn công khai, chỉ người có quyền tải được. Xóa bài gửi (chỉ quản trị viên) sẽ xóa cả bản thảo.

