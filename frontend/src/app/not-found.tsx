import type { Metadata } from 'next';
import Link from 'next/link';
import { SearchBox } from '@/components/reader/Parts';

export const metadata: Metadata = { title: 'Không tìm thấy trang' };

export default function NotFound() {
  return (
    <div className="wrap page oops">
      <h1 className="serif">Không tìm thấy trang</h1>
      <p>Địa chỉ có thể đã đổi hoặc nội dung chưa được công bố. Bạn thử tìm theo tên bài hoặc tác giả.</p>
      <SearchBox placeholder="Tên bài hoặc tác giả" />
      <p className="row"><Link href="/issues" className="btn ghost">Các số đã phát hành</Link><Link href="/" className="btn ghost">Trang chủ</Link></p>
    </div>
  );
}
