const p = (n: number) => String(n).padStart(2, '0');

/** "30/12/2026 14:05" theo giờ của máy đang dùng. */
export function fmtDT(iso?: string | null) {
  if (!iso) return '—';
  const t = new Date(iso);
  return `${p(t.getDate())}/${p(t.getMonth() + 1)}/${t.getFullYear()} ${p(t.getHours())}:${p(t.getMinutes())}`;
}
/** ISO -> giá trị của <input type="datetime-local">. */
export function toLocalInput(iso?: string | null) {
  if (!iso) return '';
  const t = new Date(iso);
  return `${t.getFullYear()}-${p(t.getMonth() + 1)}-${p(t.getDate())}T${p(t.getHours())}:${p(t.getMinutes())}`;
}
export const fromLocalInput = (v: string) => (v ? new Date(v).toISOString() : '');
