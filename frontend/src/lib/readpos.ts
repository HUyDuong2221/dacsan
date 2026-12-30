// Chỗ đang đọc dở, lưu trên trình duyệt của người đọc (không gửi về máy chủ). Giữ 60 mục đọc gần nhất.
const KEY = 'dacsan_reading';
type Pos = Record<string, { v: number; at: number }>;

function all(): Pos {
  try { return JSON.parse(localStorage.getItem(KEY) || '{}') || {}; } catch { return {}; }
}
export const readPos = (id: string): number => all()[id]?.v || 0;

/** v = 0 thì xóa (đã đọc xong hoặc mới ở đầu). */
export function savePos(id: string, v: number) {
  const p = all();
  if (v) p[id] = { v, at: Date.now() }; else if (p[id]) delete p[id]; else return;
  const keep = Object.entries(p).sort((a, b) => b[1].at - a[1].at).slice(0, 60);
  try { localStorage.setItem(KEY, JSON.stringify(Object.fromEntries(keep))); } catch { /* trình duyệt chặn lưu trữ */ }
}
