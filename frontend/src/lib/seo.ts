import type { Metadata } from 'next';
import { get } from './api';

export const SITE_NAME = 'Đặc san Khoa học & Phát triển thành phố Đà Nẵng';
export const ORG_NAME = 'Liên hiệp các Hội Khoa học và Kỹ thuật thành phố Đà Nẵng';

type Seo = { site_url: string; indexing: boolean };
export const getSeo = () => get<Seo>('/seo').catch(() => null);

type Page = {
  title: string; path: string; description?: string; image?: string | null; type?: 'website' | 'article' | 'profile';
  published?: string | null; modified?: string | null; authors?: string[]; fullTitle?: boolean;
};

/** Thẻ tiêu đề, mô tả, chia sẻ và canonical cho một trang công khai. Canonical chỉ có khi SEO_INDEXING bật. */
export async function pageMeta(p: Page): Promise<Metadata> {
  const seo = await getSeo();
  const description = p.description || undefined;
  const images = [p.image || '/logo.png'];
  const og = { locale: 'vi_VN', siteName: SITE_NAME, title: p.title, description, url: p.path, images };
  return {
    title: p.fullTitle ? { absolute: p.title } : p.title,
    description,
    ...(p.authors?.length ? { authors: p.authors.map((name) => ({ name })) } : {}),
    ...(seo?.indexing ? { alternates: { canonical: p.path, types: { 'application/rss+xml': '/rss.xml' } } } : {}),
    openGraph: p.type === 'article'
      ? { ...og, type: 'article', ...(p.published ? { publishedTime: p.published } : {}), ...(p.modified ? { modifiedTime: p.modified } : {}), ...(p.authors?.length ? { authors: p.authors } : {}) }
      : { ...og, type: p.type || 'website' },
    twitter: { card: p.image ? 'summary_large_image' : 'summary', title: p.title, description, images },
  };
}

// ---------- dữ liệu có cấu trúc (schema.org), in ra bằng <JsonLd> ----------
/** Đường dẫn đầy đủ theo SITE_URL. */
export const absUrl = (base: string | undefined, path: string) => (/^https?:\/\//.test(path) ? path : `${(base || '').replace(/\/$/, '')}${path}`);

export const publisher = (base?: string) => ({ '@type': 'Organization', name: ORG_NAME, logo: { '@type': 'ImageObject', url: absUrl(base, '/logo.png') } });

export function periodical(base?: string, issn?: string) {
  return { '@type': 'Periodical', '@id': absUrl(base, '/#dac-san'), name: SITE_NAME, url: absUrl(base, '/'), ...(issn ? { issn } : {}) };
}

export function breadcrumb(base: string | undefined, items: [string, string][]) {
  return {
    '@type': 'BreadcrumbList',
    itemListElement: items.map(([name, path], i) => ({ '@type': 'ListItem', position: i + 1, name, item: absUrl(base, path) })),
  };
}

export const persons = (base: string | undefined, authors?: { bare: string; slug: string | null }[]) =>
  (authors || []).map((a) => ({ '@type': 'Person', name: a.bare, ...(a.slug ? { url: absUrl(base, `/tac-gia/${a.slug}`) } : {}) }));
