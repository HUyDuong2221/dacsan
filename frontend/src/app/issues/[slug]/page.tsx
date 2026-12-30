import type { Metadata } from 'next';
import { notFound } from 'next/navigation';
import { get, getOrNull } from '@/lib/api';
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
  const description = d.issue.summary || undefined;
  const seo = await get<{ indexing: boolean }>('/seo').catch(() => null);
  return {
    title, description,
    ...(seo?.indexing ? { alternates: { canonical: `/issues/${d.issue.slug}` } } : {}),
    openGraph: { type: 'website', title, description, url: `/issues/${d.issue.slug}`, images: [d.issue.cover_url || '/logo.png'] },
  };
}

export default async function IssuePage({ params, searchParams }: Props) {
  const { slug } = await params;
  const query = await searchParams;
  const d = await getOrNull(`/issues/${slug}${await previewQS()}`);
  if (!d) notFound();
  // IssueBrowser tự dựng khung (khối đầu trang tràn hết chiều ngang).
  return (
    <>
      {d.preview ? <PreviewBar slug={d.issue.slug} /> : <TrackView kind="view" issue={d.issue.slug} />}
      <IssueBrowser d={d} initialField={query.field || ''} />
    </>
  );
}
