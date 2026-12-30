import type { MetadataRoute } from 'next';
import { get } from '@/lib/api';

export const dynamic = 'force-dynamic';

export default async function robots(): Promise<MetadataRoute.Robots> {
  const seo = await get<{ site_url: string; indexing: boolean }>('/seo').catch(() => null);
  return {
    rules: { userAgent: '*', allow: '/', disallow: ['/admin', '/api/', '/phan-bien/', '/xem-truoc', '/bao-tri'] },
    ...(seo?.indexing && seo.site_url ? { sitemap: `${seo.site_url}/sitemap.xml` } : {}),
  };
}
