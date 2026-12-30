import type { Metadata } from 'next';
import { notFound } from 'next/navigation';
import { get, getOrNull } from '@/lib/api';
import { SITE_NAME, absUrl, breadcrumb, getSeo, pageMeta, periodical, persons, publisher } from '@/lib/seo';
import JsonLd from '@/components/site/JsonLd';
import { previewQS } from '@/lib/preview';
import PreviewBar from '@/components/site/PreviewBar';
import TrackView from '@/components/site/TrackView';
import ArticleReader from '@/components/reader/ArticleReader';

type Props = { params: Promise<{ slug: string }> };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { slug } = await params;
  const a = await getOrNull(`/articles/${slug}${await previewQS()}`);
  if (!a) return { title: 'Không tìm thấy bài viết' };
  const names: string[] = a.authors.map((x: any) => x.bare);
  if (a.preview) return { title: a.title, description: a.description, robots: { index: false, follow: false } };
  const site = await get<Record<string, string>>('/site').catch(() => ({} as Record<string, string>));
  const page = /\d+/.exec(a.page_label || '')?.[0];
  return {
    ...(await pageMeta({
      title: a.title, description: a.description, path: `/articles/${a.slug}`, image: a.cover_url, type: 'article',
      published: a.published_at, modified: a.updated_at, authors: names,
    })),
    // thẻ trích dẫn khoa học (Google Scholar đọc các thẻ citation_*)
    other: {
      citation_title: a.title,
      ...(names.length ? { citation_author: names } : {}),
      citation_journal_title: SITE_NAME,
      citation_issue: String(a.issue_number),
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
  const [seo, site] = await Promise.all([getSeo(), get<Record<string, string>>('/site').catch(() => ({} as Record<string, string>))]);
  const base = seo?.site_url;
  const url = absUrl(base, `/articles/${a.slug}`);
  return (
    <>
      {!a.preview && (
        <JsonLd graph={[
          { '@type': a.is_research ? 'ScholarlyArticle' : 'Article', headline: a.title.slice(0, 110), name: a.title, url, mainEntityOfPage: url, inLanguage: 'vi',
            description: a.description, author: persons(base, a.authors), publisher: publisher(base), ...(a.cover_url ? { image: absUrl(base, a.cover_url) } : {}),
            ...(a.published_at ? { datePublished: a.published_at } : {}), ...(a.updated_at ? { dateModified: a.updated_at } : {}),
            ...(a.field ? { articleSection: a.field } : {}), ...(a.page_label ? { pagination: a.page_label.replace(/^tr\.\s*/, '') } : {}),
            isPartOf: { '@type': 'PublicationIssue', issueNumber: String(a.issue_number), name: a.issue.label, url: absUrl(base, `/issues/${a.issue.slug}`), isPartOf: periodical(base, site.issn) } },
          breadcrumb(base, [['Trang chủ', '/'], ['Đặc san', '/issues'], [a.issue.label, `/issues/${a.issue.slug}`], [a.title, `/articles/${a.slug}`]]),
        ]} />
      )}
      {a.preview ? <PreviewBar slug={a.issue.slug} /> : <TrackView kind="view" issue={a.issue.slug} article={a.slug} />}
      <ArticleReader a={a} />
    </>
  );
}
