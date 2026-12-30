import type { Metadata } from 'next';
import Link from 'next/link';
import { notFound } from 'next/navigation';
import { fmtDate, getOrNull } from '@/lib/api';
import { absUrl, breadcrumb, getSeo, pageMeta, persons, publisher } from '@/lib/seo';
import JsonLd from '@/components/site/JsonLd';
import AuthorLinks from '@/components/reader/AuthorLinks';
import PostFrame from '@/components/reader/PostFrame';
import { readingMinutes } from '@/lib/readtime';
import '../post.css';

type Props = { params: Promise<{ slug: string }> };

async function load(slug: string) {
  return /^[a-z0-9-]{1,200}$/.test(slug) ? getOrNull(`/posts/${slug}`) : null;
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { slug } = await params;
  const p = await load(slug);
  if (!p) return { title: 'Không tìm thấy bài viết' };
  return pageMeta({
    title: p.title, description: p.excerpt, path: `/bai-viet/${p.slug}`, image: p.cover, type: 'article',
    published: p.published_at, modified: p.updated_at, authors: p.authors.map((x: any) => x.bare),
  });
}

export default async function PostPage({ params }: Props) {
  const { slug } = await params;
  const p = await load(slug);
  if (!p) notFound();
  const toc: { id: string; text: string; level: number }[] = p.toc || [];
  const base = (await getSeo())?.site_url;
  const url = absUrl(base, `/bai-viet/${p.slug}`);
  const mins = readingMinutes(p.body.replace(/<[^>]+>/g, ' '));
  const head = (
    <>
      <nav className="crumb" aria-label="Đường dẫn"><Link href="/">Trang chủ</Link> / <Link href="/bai-viet">Bài viết</Link></nav>
      <h1>{p.title}</h1>
      <div className="post-meta">
        {p.authors.length > 0 && <span>Tác giả: <b><AuthorLinks authors={p.authors} /></b></span>}
        {p.published_at && <span>{fmtDate(p.published_at)}</span>}
        {mins > 0 && <span>{mins} phút đọc</span>}
      </div>
    </>
  );
  return (
    <>
      <JsonLd graph={[
        { '@type': 'Article', headline: p.title.slice(0, 110), name: p.title, url, mainEntityOfPage: url, inLanguage: 'vi', author: persons(base, p.authors), publisher: publisher(base),
          ...(p.excerpt ? { description: p.excerpt } : {}), ...(p.cover ? { image: absUrl(base, p.cover) } : {}),
          ...(p.published_at ? { datePublished: p.published_at } : {}), ...(p.updated_at ? { dateModified: p.updated_at } : {}) },
        breadcrumb(base, [['Trang chủ', '/'], ['Bài viết', '/bai-viet'], [p.title, `/bai-viet/${p.slug}`]]),
      ]} />
      <PostFrame slug={p.slug} title={p.title} head={head}>
        {toc.length >= 3 && (
          <nav className="post-toc" aria-label="Mục lục bài">
            <b>Nội dung bài</b>
            <ol>{toc.map((h) => <li key={h.id}><a href={`#${h.id}`}>{h.text}</a></li>)}</ol>
          </nav>
        )}
        {/* HTML do quản trị viên / biên tập viên soạn bằng CKEditor trong trang quản trị (cùng cách với Hoạt động và Trang nội dung) */}
        <div className="post-body" dangerouslySetInnerHTML={{ __html: p.body }} />
      </PostFrame>
    </>
  );
}
