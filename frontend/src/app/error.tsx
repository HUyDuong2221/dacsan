'use client';
import Link from 'next/link';

export default function ErrorPage({ reset }: { error: Error; reset: () => void }) {
  return (
    <div className="wrap page oops">
      <h1 className="serif">Chưa mở được trang này</h1>
      <p>Máy chủ đang bận hoặc kết nối bị gián đoạn. Bạn thử lại sau ít giây.</p>
      <p className="row"><button type="button" className="btn" onClick={reset}>Thử lại</button><Link href="/" className="btn ghost">Trang chủ</Link></p>
    </div>
  );
}
