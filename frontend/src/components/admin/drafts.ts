// Bản nháp tự lưu của form quản trị, nằm ở localStorage của trình duyệt này. Khóa gồm email người đăng nhập để người khác
// dùng chung máy không thấy; bấm Đăng xuất thì xóa hết.
const PREFIX = 'dacsan_draft:';
let owner = '';

export type Draft = { at: string; base?: string; data: any };

export function setDraftOwner(email: string) { owner = email; }
const full = (key: string) => `${PREFIX}${owner}:${key}`;

export function saveDraft(key: string, data: any) {
  if (!owner) return;
  try { localStorage.setItem(full(key), JSON.stringify({ at: new Date().toISOString(), base: data.updated_at, data } as Draft)); } catch {}
}
export function readDraft(key: string): Draft | null {
  if (!owner) return null;
  try { return JSON.parse(localStorage.getItem(full(key)) || 'null'); } catch { return null; }
}
export function dropDraft(key: string) {
  try { localStorage.removeItem(full(key)); } catch {}
}
export function clearDrafts() {
  owner = ''; // form đang mở không ghi lại nháp khi bị gỡ
  try { Object.keys(localStorage).filter((k) => k.startsWith(PREFIX)).forEach((k) => localStorage.removeItem(k)); } catch {}
}
