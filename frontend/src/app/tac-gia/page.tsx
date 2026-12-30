import type { Metadata } from 'next';
import { get } from '@/lib/api';
import { pageMeta } from '@/lib/seo';
import AuthorList from './AuthorList';
import '@/components/site/listing.css';
import './authors.css';

export const generateMetadata = (): Promise<Metadata> => pageMeta({
  title: 'Tác giả', path: '/tac-gia', description: 'Các tác giả có bài đăng trên Đặc san Khoa học và Phát triển thành phố Đà Nẵng.',
});

export default async function Authors() {
  const items: any[] = await get('/authors').catch(() => []);
  return (
    <div className="wrap page lst">
      <header className="lst-head">
        <small>TÁC GIẢ</small>
        <h1>Tác giả</h1>
        <p>Các tác giả có bài đăng trên Đặc san, xếp theo tên gọi.</p>
      </header>
      {items.length ? <AuthorList items={items} /> : <p className="lst-empty">Hồ sơ tác giả đang được cập nhật.</p>}
    </div>
  );
}
