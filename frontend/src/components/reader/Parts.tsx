import Link from 'next/link';

export function Cover({ issue, text }: { issue: any; text?: string }) {
  const label = text ?? `bìa số ${String(issue.number).padStart(2, '0')}`;
  return (
    <div className="cover">
      {/* eslint-disable-next-line @next/next/no-img-element */}
      {issue.cover_url && <img src={issue.cover_url} alt={`Bìa ${issue.label}`} />}
      {!issue.cover_url && <span>{label}</span>}
    </div>
  );
}

const fold = (s: string) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/đ/g, 'd').replace(/Đ/g, 'D').toLowerCase();

/** Tô các từ khớp với từ khóa (nguyên từ; gõ không dấu thì khớp không dấu, giống cách máy chủ tìm). */
function Mark({ text, q }: { text: string; q?: string }) {
  if (!q) return <>{text}</>;
  const plain = fold(q) === q.normalize('NFC').toLowerCase();
  const norm = (s: string) => (plain ? fold(s) : s.normalize('NFC').toLowerCase());
  const words = new Set(norm(q).match(/[\p{L}\p{N}]+/gu) || []);
  return <>{text.normalize('NFC').split(/([\p{L}\p{N}]+)/u).map((w, i) => (i % 2 && words.has(norm(w)) ? <mark key={i}>{w}</mark> : w))}</>;
}

export function ArticleCard({ a, mark }: { a: any; mark?: string }) {
  return (
    <Link href={`/articles/${a.slug}`} className="card">
      <div className="tag">{a.field}</div>
      <h3><Mark text={a.title} q={mark} /></h3>
      <div className="meta">{a.author && <><Mark text={a.author} q={mark} /> · </>}{[a.issue?.label, a.page_label].filter(Boolean).join(' · ')}</div>
    </Link>
  );
}

export function SearchBox({
  action = '/search',
  placeholder = 'Tìm theo tiêu đề, tác giả hoặc chuyên mục',
  hidden,
  defaultValue,
  button = true,
  large,
}: any) {
  return (
    <form action={action} className="row" style={{ flexWrap: 'nowrap', flex: 1, minWidth: 240 }}>
      {hidden && Object.entries(hidden).map(([k, v]: any) => <input key={k} type="hidden" name={k} value={v} />)}
      <input className={`input ${large ? 'lg' : ''}`} name="q" placeholder={placeholder} defaultValue={defaultValue} minLength={2} required />
      {button && <button className="btn">Tìm</button>}
    </form>
  );
}
