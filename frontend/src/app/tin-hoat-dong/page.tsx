import type { Metadata } from 'next';
import { pageMeta } from '@/lib/seo';
import { get } from '@/lib/api';
import NewsList from '@/components/site/NewsList';
import '@/components/site/listing.css';

export const generateMetadata = (): Promise<Metadata> => pageMeta({
  title: 'Tin hoạt động', path: '/tin-hoat-dong', description: 'Tin hoạt động của Liên hiệp các Hội Khoa học và Kỹ thuật thành phố Đà Nẵng và các hội thành viên.',
});

// Danh sách "Hoạt động" trong trang quản trị (chỉ mục đang bật Hiển thị), mới nhất trước.
// Hiện 10 tin mới nhất, còn lại mở bằng "Xem thêm" (NewsList).
export default async function News() {
  const items: any[] = await get('/activities').catch(() => []);
  return (
    <div className="wrap page lst">
      <header className="lst-head">
        <small>TIN HOẠT ĐỘNG</small>
        <h1>Tin hoạt động</h1>
        <p>Hội thảo, giải thưởng, hợp tác và các hoạt động của Liên hiệp các Hội Khoa học và Kỹ thuật thành phố Đà Nẵng.</p>
      </header>
      {items.length === 0 ? (
        <p className="lst-empty">Chưa có tin hoạt động.</p>
      ) : (
        <NewsList items={items} />
      )}
    </div>
  );
}
