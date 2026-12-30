import { toTile } from '@/components/reader/IssueTile';
import type { Metadata } from 'next';
import { fmtDate, get } from '@/lib/api';
import { parseHomeLayout } from '@/lib/homeLayout';
import JsonLd from '@/components/site/JsonLd';
import { ORG_NAME, SITE_NAME, absUrl, getSeo, pageMeta, periodical, publisher } from '@/lib/seo';
import HomeV7, { type HomeProps } from './_home/HomeV7';

export const generateMetadata = (): Promise<Metadata> => pageMeta({
  title: SITE_NAME, fullTitle: true, path: '/', description: `Đọc trực tuyến ${SITE_NAME}, cơ quan của ${ORG_NAME}: các số đã phát hành, bài viết và tin hoạt động.`,
});

export default async function Home() {
  const [d, site, all, banners] = await Promise.all([
    get('/home'),
    get('/site').catch(() => ({} as Record<string, string>)),
    get('/issues').catch(() => ({ issues: [] as any[] })),
    get('/banners').catch(() => [] as HomeProps['banners']),
  ]);
  // Khối "Bài viết" chỉ lấy dữ liệu khi đang bật ở Giao diện › Bố cục trang chủ
  const postsBlock = parseHomeLayout(site.home_layout).find((b) => b.key === 'posts');
  const postRows: any[] = postsBlock && !postsBlock.hidden ? await get('/posts').catch(() => []) : [];
  const posts = postRows.slice(0, postsBlock?.count || 4).map((x) => ({
    slug: x.slug, title: x.title, author: x.author || '', date: fmtDate(x.published_at), excerpt: x.excerpt || '', cover: x.cover || null,
  }));
  const latest = d.latest_issue;
  const articles: any[] = d.articles || [];

  const slides: HomeProps['slides'] = (d.hero || []).map((h: any) => ({
    key: h.key,
    cat: latest && h.key === `issue-${latest.slug}` ? 'SỐ MỚI NHẤT' : 'TIÊU ĐIỂM',
    title: h.title,
    excerpt: h.excerpt || '',
    meta: h.kicker || '',
    href: h.href,
    img: h.img || null,
  }));

  const toc = articles.slice(0, 5).map((a) => ({ slug: a.slug, title: a.title, page: a.page_label || '' }));

  // Chuyên mục lấy từ data; mỗi chuyên mục liệt kê các số đặc san thuộc chuyên mục đó.
  // Chuyên mục chưa có số nào thì không hiện tab (tab trống).
  const topics: HomeProps['topics'] = (d.topics || []).filter((t: any) => t.count > 0).map((t: any) => ({
    name: t.name,
    count: t.count,
    issues: (t.issues || []).map(toTile),
  }));

  const acts = (d.activities || []).map((a: any) => {
    const [, m, day] = (a.date || '').slice(0, 10).split('-');
    // có nội dung -> trang chi tiết trên site; chỉ có liên kết -> trang ngoài; không có gì -> trang danh sách
    const url = a.content ? `/tin-hoat-dong/${a.id}` : a.url || '/tin-hoat-dong';
    return { id: a.id, day: day || '', month: m ? `THG ${Number(m)}` : '', kind: a.kind || '', title: a.title, url };
  });

  const issues = (all.issues || []).map((i: any) => ({
    slug: i.slug,
    label: i.label,
    theme: i.theme || '',
    cover: i.cover_url || null,
    number: i.number,
    year: i.published_at ? i.published_at.slice(0, 4) : 'Khác',
  }));

  const stats = [
    { v: String(d.stats?.issue_count ?? issues.length), l: 'số đặc san\nđã phát hành' },
    { v: String(d.stats?.article_count ?? 0), l: 'bài viết\nđã đăng' },
    { v: latest?.page_count ? String(latest.page_count) : '—', l: 'trang trong\nsố mới nhất' },
    { v: '3', l: 'tháng\nmột kỳ' },
  ];

  const props: HomeProps = {
    site,
    issueCount: d.stats?.issue_count ?? issues.length,
    latest: latest
      ? { slug: latest.slug, label: latest.label, theme: latest.theme, cover: latest.cover_url, pdf: latest.pdf_url, articleCount: latest.article_count, pageCount: latest.page_count }
      : null,
    slides,
    toc,
    tocMore: Math.max(articles.length - toc.length, 0),
    stats,
    topics,
    acts,
    issues,
    banners,
    posts,
  };

  const base = (await getSeo())?.site_url;
  return (
    <>
      <JsonLd graph={[
        { '@type': 'WebSite', name: SITE_NAME, url: absUrl(base, '/'), inLanguage: 'vi', publisher: publisher(base),
          potentialAction: { '@type': 'SearchAction', target: absUrl(base, '/search?q={search_term_string}'), 'query-input': 'required name=search_term_string' } },
        { ...periodical(base, site.issn), publisher: publisher(base) },
      ]} />
      <h1 className="sr">{SITE_NAME}</h1>
      <HomeV7 {...props} />
    </>
  );
}
