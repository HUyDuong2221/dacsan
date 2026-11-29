// Dòng gợi ý kích thước, tỉ lệ ảnh hiện dưới các ô tải ảnh trong trang quản trị.
// Số liệu lấy theo khung hiển thị thật trên website (gấp khoảng 2 lần để nét trên màn hình độ phân giải cao):
// đổi CSS của khung thì sửa lại ở đây.
import type { BannerLayout } from '@/lib/banners';

const FORMATS = 'JPG, PNG hoặc WebP.';

/** Bìa số đặc san: khung dọc tỉ lệ khổ in (bìa sách, kho lưu trữ), một số danh sách cắt theo 3:4. */
export const ISSUE_COVER_HINT = `Kích thước phù hợp: 1190 × 1720 px (ảnh dọc, tỉ lệ khoảng 0,7 : 1 như khổ A4). ${FORMATS} Chữ quan trọng nên cách mép một chút vì vài danh sách cắt nhẹ ở trên, dưới.`;

/** Ảnh Tiêu điểm: khung 16:9 ở trang chủ, khung dọc 3:4 ở trang /tieu-diem. */
export const SPOTLIGHT_IMAGE_HINT = `Để trống thì lấy bìa số đặc san hoặc ảnh đầu tiên trong nội dung. Kích thước phù hợp: 1600 × 900 px (16:9). ${FORMATS} Trang chủ: ảnh ngang lệch tỉ lệ 16:9 bị kéo giãn cho kín khung; ảnh dọc hiện trọn trên nền mờ. Trang “Tiêu điểm” cắt lấy phần giữa theo khung dọc 3:4, nên đặt chủ thể ở giữa.`;

/** Ảnh bìa bài viết: 16:10 ở /bai-viet, 4:3 ở trang chủ. */
export const POST_COVER_HINT = `Hiện ở danh sách bài viết và khối Tiêu điểm, không hiện trong trang bài. Để trống thì lấy ảnh đầu tiên trong bài. Kích thước phù hợp: 1200 × 750 px (ảnh ngang, tỉ lệ 16:10). ${FORMATS} Đặt chủ thể ở giữa vì mép ảnh có thể bị cắt.`;

/** Ảnh chèn trong trình soạn thảo (bài viết, hoạt động, trang nội dung): khung đọc rộng tối đa khoảng 780px. */
export const BODY_IMAGE_HINT = 'Ảnh chèn vào bài: nên rộng khoảng 1600 px, tỉ lệ tùy ý (ảnh ngang 3:2 hoặc 16:9 dễ đọc nhất). JPG, PNG hoặc WebP.';

export const LOGO_HINT = 'Kích thước phù hợp: 1780 × 630 px (ảnh ngang, tỉ lệ khoảng 2,8 : 1), PNG hoặc WebP nền trong suốt. Logo hiện ở đầu trang chủ và các trang. Muốn trở về logo gốc thì bấm “Dùng logo mặc định”.';

const BANNER_CONTENT_W = 1216; // bề rộng khung nội dung trên máy tính
const BANNER_SCREEN_W = 1920; // "tràn màn hình": tính theo màn hình Full HD

/** Banner: khung phụ thuộc vị trí (chiều cao, độ rộng, cách hiện ảnh cấu hình ở "Cấu hình theo vị trí"). */
export function bannerImageHint(layout: BannerLayout) {
  const full = layout.width === 'full';
  const w = full ? BANNER_SCREEN_W : BANNER_CONTENT_W;
  const k = full ? 1 : 2;
  const ratio = (w / layout.h).toLocaleString('vi-VN', { maximumFractionDigits: 1 });
  const other = layout.fit === 'cover' ? 'Ảnh khác tỉ lệ sẽ bị cắt mép.' : 'Ảnh khác tỉ lệ vẫn hiện đủ, phần trống phủ bằng ảnh làm mờ.';
  return `Kích thước phù hợp cho vị trí đã chọn: ${w * k} × ${layout.h * k} px (tỉ lệ ${ratio} : 1; khung máy tính ${w} × ${layout.h} px). ${FORMATS} ${other} Điện thoại dùng khung cao ${layout.hm} px và hẹp hơn nhiều, nên đặt chữ, chủ thể ở giữa.`;
}
