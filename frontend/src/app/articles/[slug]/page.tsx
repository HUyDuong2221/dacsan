import type { Metadata } from 'next';
import { notFound } from 'next/navigation';
import { get, getOrNull } from '@/lib/api';
import { previewQS } from '@/lib/preview';
import PreviewBar from '@/components/site/PreviewBar';
import TrackView from '@/components/site/TrackView';
import ArticleReader from '@/components/reader/ArticleReader';

type Props = { params: Promise<{ slug: string }> };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { slug } = await params;
  const a = await getOrNull(`/articles/${slug}${await previewQS()}`);
  if (!a) return { title: 'Không tìm thấy bài viết' };
  const base = { title: a.title, description: a.description, ...(a.author ? { authors: [{ name: a.author }] } : {}) };
  if (a.preview) return { ...base, robots: { index: false, follow: false } };
  const site = await get<Record<string, string>>('/site').catch(() => ({} as Record<string, string>));
  const seo = await get<{ indexing: boolean }>('/seo').catch(() => null);
  const page = /\d+/.exec(a.page_label || '')?.[0];
  return {
    ...base,
    ...(seo?.indexing ? { alternates: { canonical: `/articles/${a.slug}` } } : {}),
    openGraph: {
      type: 'article', locale: 'vi_VN', siteName: 'Đặc san Khoa học & Phát triển thành phố Đà Nẵng',
      title: a.title, description: a.description, url: `/articles/${a.slug}`, images: [a.cover_url || '/logo.png'],
    },
    // thẻ trích dẫn khoa học (Google Scholar đọc các thẻ citation_*)
    other: {
      citation_title: a.title,
      ...(a.author ? { citation_author: a.author } : {}),
      citation_journal_title: 'Đặc san Khoa học & Phát triển thành phố Đà Nẵng',
      citation_language: 'vi',
      ...(site.issn ? { citation_issn: site.issn } : {}),
      ...(a.published_at ? { citation_publication_date: a.published_at.replaceAll('-', '/') } : {}),
      ...(page ? { citation_firstpage: page } : {}),
    },
  };
}

export default async function ArticlePage({ params }: Props) {
  const { slug } = await params;
  const a = await getOrNull(`/articles/${slug}${await previewQS()}`);
  if (!a) notFound();
  return (
    <>
      {a.preview ? <PreviewBar slug={a.issue.slug} /> : <TrackView kind="view" issue={a.issue.slug} article={a.slug} />}
      <ArticleReader a={a} />
    </>
  );
}
