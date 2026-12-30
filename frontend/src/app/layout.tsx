import type { Metadata, Viewport } from 'next';
import './globals.css';
import './theme-gradient.css';
import SiteNav from '@/components/site/SiteNav';
import Footer from '@/components/site/Footer';
import ChatWidget from '@/components/site/ChatWidget';
import Maintenance from '@/components/site/Maintenance';
import { get } from '@/lib/api';
import { SITE_NAME } from '@/lib/seo';
import type { MaintenanceState } from '@/lib/maintenance';
import { latestIssueLabel, viDate } from '@/lib/siteHeader';

const SITE_DESC = 'Đặc san Khoa học & Phát triển của Liên hiệp các Hội Khoa học và Kỹ thuật thành phố Đà Nẵng – đọc toàn văn trực tuyến.';

export async function generateMetadata(): Promise<Metadata> {
  // địa chỉ công khai (SITE_URL của backend) để ảnh và liên kết trong thẻ chia sẻ là đường dẫn đầy đủ
  const seo = await get<{ site_url: string }>('/seo').catch(() => null);
  return {
    ...(seo?.site_url ? { metadataBase: new URL(seo.site_url) } : {}),
    title: { default: SITE_NAME, template: '%s · Đặc san KH&PT Đà Nẵng' },
    description: SITE_DESC,
    alternates: { types: { 'application/rss+xml': '/rss.xml' } },
    openGraph: { type: 'website', locale: 'vi_VN', siteName: SITE_NAME, images: ['/logo.png'] },
  };
}

export const viewport: Viewport = { width: 'device-width', initialScale: 1, themeColor: '#FFFFFF' };

export const dynamic = 'force-dynamic';

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  const [site, all, pages, maintenance, features] = await Promise.all([
    get('/site').catch(() => ({} as Record<string, string>)),
    get('/issues').catch(() => ({ issues: [] as any[] })),
    get('/pages').catch(() => [] as { slug: string; title: string }[]),
    get<MaintenanceState>('/maintenance').catch(() => null),
    // lỗi thì coi như trợ lý tắt, menu giữ đủ mục
    get<{ assistant: boolean; research: boolean; authors: boolean }>('/features').catch(() => ({ assistant: false, research: true, authors: false })),
  ]);
  const latestLabel = latestIssueLabel(all.issues?.[0]);
  return (
    <html lang="vi" data-scroll-behavior="smooth">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="" />
        <link
          rel="stylesheet"
          href="https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:ital,wght@0,400;0,500;0,600;0,700;0,800;1,700;1,800&family=Source+Serif+4:ital,wght@0,400;0,600;0,700;1,400&display=swap&subset=vietnamese"
        />
      </head>
      <body>
        <a className="skip" href="#noi-dung">Bỏ qua, tới nội dung chính</a>
        <div className="shell">
          <div className="sci-bg" aria-hidden="true">
            <svg viewBox="0 0 520 520" style={{ top: -120, right: -140, width: 620, height: 620, opacity: 0.5 }}>
              <g fill="none" stroke="#1F4BB8" strokeOpacity="0.16" strokeWidth="1">
                <circle cx="260" cy="260" r="120" /><circle cx="260" cy="260" r="186" /><circle cx="260" cy="260" r="252" />
              </g>
              <g style={{ transformOrigin: '260px 260px', animation: 'dcOrbit 64s linear infinite' }}>
                <circle cx="260" cy="74" r="5" fill="#1F4BB8" fillOpacity="0.5" />
              </g>
              <g style={{ transformOrigin: '260px 260px', animation: 'dcOrbitRev 96s linear infinite' }}>
                <circle cx="260" cy="8" r="4" fill="#C8372D" fillOpacity="0.45" />
              </g>
            </svg>
            <div className="blob" />
          </div>
          <SiteNav site={site} dateStr={viDate()} latestLabel={latestLabel} hasResearch={features.research} />
          <main id="noi-dung" tabIndex={-1}>{children}</main>
          <Footer site={site} pages={pages} hasAuthors={features.authors} />
        </div>
        <ChatWidget assistant={features.assistant} />
        <Maintenance initial={maintenance} />
      </body>
    </html>
  );
}
