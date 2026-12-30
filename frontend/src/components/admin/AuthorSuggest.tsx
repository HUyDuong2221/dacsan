'use client';
import { useEffect, useState } from 'react';
import { adm } from './ResourceManager';

type Item = { name: string; count: number; sample: string };
const STEP = 12;

/** Tên đang ghi ở bài đã công bố mà chưa có hồ sơ: bấm một tên để mở form điền sẵn. version đổi thì tải lại. */
export default function AuthorSuggest({ token, version, onPick, onAuthError }: { token: string; version: number; onPick: (row: any) => void; onAuthError: () => void }) {
  const [items, setItems] = useState<Item[]>([]);
  const [n, setN] = useState(STEP);
  const [err, setErr] = useState('');
  useEffect(() => {
    adm('/authors/suggestions', token).then((d) => { setItems(d); setErr(''); }).catch((e) => (e.status === 401 ? onAuthError() : setErr(e.message)));
  }, [token, version]); // eslint-disable-line react-hooks/exhaustive-deps
  if (err) return <div className="err" role="alert">{err}</div>;
  if (!items.length) return null;
  return (
    <section className="au-sug">
      <h3>Tên trong bài chưa có hồ sơ ({items.length})</h3>
      <p className="muted">Bấm vào tên để tạo hồ sơ. Tên bị nhập nhầm thì sửa ở mục lục của số, không cần tạo hồ sơ.</p>
      <div>
        {items.slice(0, n).map((x) => (
          <button key={x.name} type="button" className="btn ghost sm" title={`Ví dụ: ${x.sample}`} onClick={() => onPick({ name: x.name })}>{x.name} <span className="muted">{x.count} bài</span></button>
        ))}
        {items.length > n && <button type="button" className="btn ghost sm" onClick={() => setN(n + 36)}>Xem thêm {items.length - n} tên</button>}
      </div>
    </section>
  );
}
