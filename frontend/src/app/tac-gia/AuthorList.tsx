'use client';
import Link from 'next/link';
import { useState } from 'react';
import Avatar from './Avatar';

const fold = (s: string) => s.normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/đ/gi, 'd').toLowerCase();

export default function AuthorList({ items }: { items: any[] }) {
  const [q, setQ] = useState('');
  const shown = items.filter((a) => fold(`${a.name} ${a.workplace}`).includes(fold(q.trim())));
  return (
    <>
      {items.length > 8 && (
        <input className="input au-find" type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Lọc theo tên hoặc nơi công tác" aria-label="Lọc tác giả" />
      )}
      <ul className="au-grid">
        {shown.map((a) => (
          <li key={a.slug}>
            <Link href={`/tac-gia/${a.slug}`}>
              <Avatar name={a.name} photo={a.photo_url} />
              <span>
                <b>{[a.degree, a.name].filter(Boolean).join(' ')}</b>
                {a.workplace && <small>{a.workplace}</small>}
                <em>{a.count} bài</em>
              </span>
            </Link>
          </li>
        ))}
      </ul>
      {!shown.length && <p className="lst-empty" role="status">Không có tác giả nào khớp “{q}”.</p>}
    </>
  );
}
