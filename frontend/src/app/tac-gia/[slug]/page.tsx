import type { Metadata } from 'next';
import Link from 'next/link';
import { notFound } from 'next/navigation';
import { fmtDate, getOrNull } from '@/lib/api';
import { absUrl, breadcrumb, getSeo, pageMeta } from '@/lib/seo';
import JsonLd from '@/components/site/JsonLd';
import Avatar from '../Avatar';
import '@/components/site/listing.css';
import '../authors.css';

type Props = { params: Promise<{ slug: string }> };
const load = async (slug: string) => (/^[a-z0-9-]{1,200}$/.test(slug) ? getOrNull(`/authors/${slug}`) : null);

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const a = await load((await params).slug);
  if (!a) return { title: 'Không tìm thấy tác giả' };
  const n = a.articles.length + a.posts.length;
  return pageMeta({
    title: a.name, path: `/tac-gia/${a.slug}`, type: 'profile', image: a.photo_url,
    description: a.bio_text || `${[a.degree, a.name].filter(Boolean).join(' ')}${a.workplace ? `, ${a.workplace}` : ''}. ${n} bài đăng trên Đặc san Khoa học và Phát triển thành phố Đà Nẵng.`,
  });
}

export default async function AuthorPage({ params }: Props) {
  const a = await load((await params).slug);
  if (!a) notFound();
  const base = (await getSeo())?.site_url;
  const years: [number, any[]][] = [];
  for (const x of a.articles) {
    const g = years.find(([y]) => y === x.year);
    if (g) g[1].push(x); else years.push([x.year, [x]]);
  }
  return (
    <div className="wrap page lst">
      <JsonLd graph={[
        { '@type': 'ProfilePage', url: absUrl(base, `/tac-gia/${a.slug}`), mainEntity: {
          '@type': 'Person', name: a.name, url: absUrl(base, `/tac-gia/${a.slug}`), ...(a.degree ? { honorificPrefix: a.degree } : {}),
          ...(a.workplace ? { affiliation: { '@type': 'Organization', name: a.workplace } } : {}), ...(a.photo_url ? { image: absUrl(base, a.photo_url) } : {}),
          ...(a.bio_text ? { description: a.bio_text } : {}), ...(a.link ? { sameAs: [a.link] } : {}) } },
        breadcrumb(base, [['Trang chủ', '/'], ['Tác giả', '/tac-gia'], [a.name, `/tac-gia/${a.slug}`]]),
      ]} />
      <article className="au-page">
        <nav className="crumb" aria-label="Đường dẫn"><Link href="/">Trang chủ</Link> / <Link href="/tac-gia">Tác giả</Link></nav>
        <header className="au-head">
          <Avatar name={a.name} photo={a.photo_url} large />
          <div>
            {a.degree && <small>{a.degree}</small>}
            <h1>{a.name}</h1>
            {a.workplace && <p>{a.workplace}</p>}
            {a.link && <a href={a.link} target="_blank" rel="noopener noreferrer nofollow">Trang cá nhân ↗</a>}
          </div>
        </header>
        {/* HTML do ban biên tập soạn, đã làm sạch khi lưu */}
        {a.bio && <div className="news-body au-bio" dangerouslySetInnerHTML={{ __html: a.bio }} />}
        {a.articles.length > 0 && (
          <section className="au-works">
            <h2>Bài trên Đặc san <span>{a.articles.length}</span></h2>
            {years.map(([y, list]) => (
              <div key={y} className="au-year">
                <h3>{y}</h3>
                <ul>
                  {list.map((x) => (
                    <li key={x.slug}><Link href={`/articles/${x.slug}`}>{x.title}</Link><small>{[x.issue.label, x.page_label, x.field].filter(Boolean).join(' · ')}</small></li>
                  ))}
                </ul>
              </div>
            ))}
          </section>
        )}
        {a.posts.length > 0 && (
          <section className="au-works">
            <h2>Bài viết <span>{a.posts.length}</span></h2>
            <ul>{a.posts.map((x: any) => <li key={x.slug}><Link href={`/bai-viet/${x.slug}`}>{x.title}</Link><small>{fmtDate(x.published_at)}</small></li>)}</ul>
          </section>
        )}
        {!a.articles.length && !a.posts.length && <p className="lst-empty">Chưa có bài nào được công bố.</p>}
      </article>
    </div>
  );
}
