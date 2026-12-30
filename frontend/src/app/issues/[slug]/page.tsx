import type { Metadata } from 'next';
import { notFound } from 'next/navigation';
import { get, getOrNull } from '@/lib/api';
import { SITE_NAME, absUrl, breadcrumb, getSeo, pageMeta, periodical, publisher } from '@/lib/seo';
import JsonLd from '@/components/site/JsonLd';
import { previewQS } from '@/lib/preview';
import IssueBrowser from '@/components/reader/IssueBrowser';
import PreviewBar from '@/components/site/PreviewBar';
import TrackView from '@/components/site/TrackView';

type Props = { params: Promise<{ slug: string }>; searchParams: Promise<{ field?: string }> };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { slug } = await params;
  const d = await getOrNull(`/issues/${slug}${await previewQS()}`);
  if (!d) return { title: 'Không tìm thấy' };
  const title = `Mục lục ${d.issue.label}`;
  if (d.preview) return { title, robots: { index: false, follow: false } };
  const t = d.issue.theme || d.issue.title;
  return pageMeta({
    title: `${d.issue.label}${t ? `: ${t}` : ''}`, path: `/issues/${d.issue.slug}`, image: d.issue.cover_url,
    description: d.issue.summary || `Mục lục ${d.issue.label.toLowerCase()} ${SITE_NAME}: ${d.total} bài.`,
  });
}

export default async function IssuePage({ params, searchParams }: Props) {
  const { slug } = await params;
  const query = await searchParams;
  const d = await getOrNull(`/issues/${slug}${await previewQS()}`);
  if (!d) notFound();
  const [seo, site] = await Promise.all([getSeo(), get<Record<string, string>>('/site').catch(() => ({} as Record<string, string>))]);
  const base = seo?.site_url;
  // IssueBrowser tự dựng khung (khối đầu trang tràn hết chiều ngang).
  return (
    <>
      {!d.preview && (
        <JsonLd graph={[
          { '@type': 'PublicationIssue', issueNumber: String(d.issue.number), name: d.issue.label, url: absUrl(base, `/issues/${d.issue.slug}`),
            ...(d.issue.published_at ? { datePublished: d.issue.published_at } : {}), ...(d.issue.cover_url ? { image: absUrl(base, d.issue.cover_url) } : {}),
            ...(d.issue.page_count ? { numberOfPages: d.issue.page_count } : {}), isPartOf: periodical(base, site.issn), publisher: publisher(base),
            hasPart: d.groups.flatMap((g: any) => g.items).map((a: any) => ({ '@type': 'Article', name: a.title, url: absUrl(base, `/articles/${a.slug}`) })) },
          breadcrumb(base, [['Trang chủ', '/'], ['Đặc san', '/issues'], [d.issue.label, `/issues/${d.issue.slug}`]]),
        ]} />
      )}
      {d.preview ? <PreviewBar slug={d.issue.slug} /> : <TrackView kind="view" issue={d.issue.slug} />}
      <IssueBrowser d={d} initialField={query.field || ''} />
    </>
  );
}
