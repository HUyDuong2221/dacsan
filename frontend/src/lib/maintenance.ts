export type MaintenanceState = { active: boolean; kind: 'backup' | 'restore' | null; restore: 'done' | 'failed' | null };

export const MAINTENANCE_CHECK = 'dacsan:maintenance-check';

/** Gọi sau thao tác bắt đầu bảo trì (sao lưu, khôi phục) để trang bảo trì hiện ngay, không đợi lượt hỏi kế tiếp. */
export function checkMaintenance() {
  window.dispatchEvent(new Event(MAINTENANCE_CHECK));
}
