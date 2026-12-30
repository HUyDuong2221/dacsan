/** Số phút đọc ước tính (khoảng 230 tiếng mỗi phút); bài quá ngắn thì 0. Để riêng vì trang máy chủ cũng dùng. */
export function readingMinutes(text: string): number {
  const n = text.split(/\s+/).filter(Boolean).length;
  return n < 150 ? 0 : Math.max(1, Math.round(n / 230));
}
