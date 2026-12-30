import type { Metadata } from 'next';
import { pageMeta } from '@/lib/seo';
import { get } from '@/lib/api';
import { ArticleCard } from '@/components/reader/Parts';

export const generateMetadata = (): Promise<Metadata> => pageMeta({
  title: 'Nghiên cứu – Trao đổi', path: '/research', description: 'Các bài nghiên cứu, trao đổi học thuật và phản biện trên Đặc san Khoa học và Phát triển thành phố Đà Nẵng.',
});

export default async function Research() {
  const items = await get('/research');
  return (
    <div className="wrap page">
      <div className="pagehead">
        <div className="kicker">Nghiên cứu – Trao đổi</div>
        <h1>Trao đổi học thuật và phản biện</h1>
      </div>
      <div className="cards">{items.map((a: any) => <ArticleCard key={a.slug} a={a} />)}</div>
      {!items.length && <p className="muted">Chưa có bài.</p>}
    </div>
  );
}
