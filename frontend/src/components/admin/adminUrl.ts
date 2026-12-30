// Địa chỉ của trang quản trị: /admin?muc=<mục>&... để tải lại trang, nút Back và liên kết trong email mở đúng chỗ.
export function readParam(key: string): string {
  return typeof window === 'undefined' ? '' : new URLSearchParams(window.location.search).get(key) || '';
}

/** Mở một mục: thay toàn bộ tham số cũ, thêm một bước vào lịch sử trình duyệt. */
export function pushTab(tab: string, extra: Record<string, string> = {}) {
  const q = new URLSearchParams({ muc: tab, ...extra }).toString();
  if (window.location.search !== `?${q}`) window.history.pushState(null, '', `/admin?${q}`);
}

/** Đổi vài tham số trong mục đang mở (bộ lọc, bài đang xem), không thêm bước lịch sử. */
export function setParams(params: Record<string, string>) {
  const q = new URLSearchParams(window.location.search);
  Object.entries(params).forEach(([k, v]) => (v ? q.set(k, v) : q.delete(k)));
  window.history.replaceState(null, '', `/admin?${q.toString()}`);
}
