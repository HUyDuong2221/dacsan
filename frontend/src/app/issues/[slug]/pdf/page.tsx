import type { Metadata } from 'next';
import { notFound } from 'next/navigation';
import { getOrNull } from '@/lib/api';
import { pageMeta } from '@/lib/seo';
import { previewQS } from '@/lib/preview';
import PdfReader, { type TocGroup } from '@/components/reader/PdfReader';
import TrackView from '@/components/site/TrackView';

type Props = { params: Promise<{ slug: string }>; searchParams: Promise<{ page?: string }> };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { slug } = await params;
  const d = await getOrNull(`/issues/${slug}${await previewQS()}`);
  if (!d) return { title: 'Không tìm thấy' };
  // trang đọc chỉ là một cách xem của trang số: máy tìm kiếm dồn về trang số
  return pageMeta({ title: `Đọc PDF ${d.issue.label}`, description: `Bản in ${d.issue.label.toLowerCase()} của Đặc san Khoa học & Phát triển Đà Nẵng.`, path: `/issues/${d.issue.slug}` });
}

// Trình đọc PDF toàn màn hình; ?page=N mở thẳng tới trang N.
export default async function IssuePdf({ params, searchParams }: Props) {
  const { slug } = await params;
  const query = await searchParams;
  const d = await getOrNull(`/issues/${slug}${await previewQS()}`);
  if (!d || !d.issue.pdf_url) notFound();
  const { issue } = d;
  const page = parseInt(query.page || '', 10);
  // mục lục cho nút "Mục lục": số trong page_label ("tr. 9") là số trang của file PDF
  const item = (a: any) => ({ title: a.title, author: a.author || '', page: parseInt(String(a.page_label || '').replace(/\D/g, ''), 10) || 0 });
  const toc: TocGroup[] = [
    ...(d.front.length ? [{ name: 'Trang đầu số', items: d.front.map(item) }] : []),
    ...d.groups.map((g: any) => ({ name: g.field, items: g.items.map(item) })),
  ];
  return (
    <>
    {!d.preview && <TrackView kind="read" issue={issue.slug} />}
    <PdfReader
      src={issue.pdf_url}
      title={`Đặc san ${issue.label.toLowerCase()}.pdf`}
      meta="Đặc san Khoa học & Phát triển"
      backHref={`/issues/${issue.slug}`}
      page={page > 0 ? page : 0}
      toc={toc}
      stats={d.preview ? undefined : { issue: issue.slug }}
    />
    </>
  );
}
