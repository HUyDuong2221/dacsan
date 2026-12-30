import Link from 'next/link';

/** Tên tác giả: có hồ sơ thì mở trang tác giả, chưa có thì tìm các bài ghi cùng tên. */
export default function AuthorLinks({ authors }: { authors: { name: string; slug: string | null }[] }) {
  return (
    <span className="au-links">
      {authors.map((a, i) => (
        <span key={a.name}>
          {i > 0 && ', '}
          <Link href={a.slug ? `/tac-gia/${a.slug}` : `/search?author=${encodeURIComponent(a.name)}`} title={a.slug ? 'Xem hồ sơ tác giả' : 'Tìm các bài của tác giả này'}>{a.name}</Link>
        </span>
      ))}
    </span>
  );
}
