import { get } from '@/lib/api';
import { SITE_NAME } from '@/lib/seo';

export const dynamic = 'force-dynamic';

const esc = (s: string) => s.replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f]/g, '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

/** Nguồn tin RSS: số đặc san, bài viết, tin hoạt động mới nhất. */
export async function GET() {
  const d = await get<{ site_url: string; items: { title: string; path: string; date: string; summary: string }[] }>('/feed').catch(() => null);
  if (!d) return new Response('Tạm thời không tải được', { status: 503 });
  const items = d.items.map((x) => {
    const url = esc(d.site_url + x.path);
    return `<item><title>${esc(x.title)}</title><link>${url}</link><guid isPermaLink="true">${url}</guid><pubDate>${new Date(`${x.date}T00:00:00+07:00`).toUTCString()}</pubDate><description>${esc(x.summary)}</description></item>`;
  });
  const xml = `<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel><title>${esc(SITE_NAME)}</title><link>${esc(d.site_url)}/</link><description>Số mới, bài viết và tin hoạt động của Đặc san.</description><language>vi</language><atom:link href="${esc(d.site_url)}/rss.xml" rel="self" type="application/rss+xml"/>${items.join('')}</channel></rss>`;
  return new Response(xml, { headers: { 'Content-Type': 'application/rss+xml; charset=utf-8', 'Cache-Control': 'public, max-age=600' } });
}
