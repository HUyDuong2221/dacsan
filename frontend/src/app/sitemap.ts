import type { MetadataRoute } from 'next';
import { get } from '@/lib/api';

export const dynamic = 'force-dynamic';

// Backend trả danh sách rỗng khi SEO_INDEXING tắt (chưa chốt tên miền chính thức).
type Data = { site_url: string; urls: { path: string; updated: string | null }[] };

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const d = await get<Data>('/sitemap');
  return d.urls.map((u) => ({ url: d.site_url + u.path, ...(u.updated ? { lastModified: u.updated } : {}) }));
}
