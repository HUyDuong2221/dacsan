import type { Metadata } from 'next';

export const metadata: Metadata = { title: 'Đang bảo trì', robots: { index: false } };

// Nội dung do <Maintenance> trong layout vẽ (phủ toàn màn hình). Thẻ đánh dấu bên dưới cho nó biết trang thật chưa
// được dựng, nên khi hết bảo trì phải tải lại.
export default function MaintenancePage() {
  return <div id="mt-standalone" hidden />;
}
