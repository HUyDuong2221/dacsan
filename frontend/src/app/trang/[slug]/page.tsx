import type { Metadata } from 'next';
import Link from 'next/link';
import { notFound } from 'next/navigation';
import { fmtDate, getOrNull } from '@/lib/api';
import PdfReader from '@/components/reader/PdfReader';
import { pageMeta } from '@/lib/seo';
import { plainExcerpt } from '@/lib/body';
import '@/components/site/listing.css';

type Props = { params: Promise<{ slug: string }> };

// Trang nội dung tĩnh (Giới thiệu, Ban biên tập, Hỏi đáp...) soạn ở mục "Trang nội dung" trong admin.
async function load(slug: string) {
  return /^[a-z0-9-]{1,120}$/.test(slug) ? getOrNull(`/pages/${slug}`) : null;
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { slug } = await params;
  const p = await load(slug);
  if (!p) return { title: 'Không tìm thấy' };
  return pageMeta({ title: p.title, description: plainExcerpt(p.content) || p.title, path: `/trang/${p.slug}` });
}

// Nhãn nút tải theo đuôi tệp đính kèm
const FILE_KIND: Record<string, string> = { pdf: 'bản PDF', doc: 'bản Word', docx: 'bản Word' };

export default async function StaticPage({ params }: Props) {
  const { slug } = await params;
  const p = await load(slug);
  if (!p) notFound();
  const file: string | null = p.attachment_url || null;
  const ext = file ? (file.split(/[?#]/)[0].match(/\.(\w+)$/)?.[1] || '').toLowerCase() : '';
  // PDF trong kho /media thì hiện luôn trên trang; pdf.js chỉ đọc được tệp cùng nguồn (CSP connect-src)
  const inlinePdf = !!file && ext === 'pdf' && file.startsWith('/media/');
  return (
    <div className="wrap page lst">
      <article className="news-detail">
        <nav className="crumb" aria-label="Đường dẫn"><Link href="/">Trang chủ</Link> / {p.title}</nav>
        <h1>{p.title}</h1>
        {p.updated_at && <div className="meta"><span>Cập nhật {fmtDate(p.updated_at)}</span></div>}
        {/* HTML do quản trị viên / biên tập viên soạn bằng CKEditor trong trang quản trị */}
        <div className="news-body" dangerouslySetInnerHTML={{ __html: p.content }} />
        {file && (
          <>
            <div className="news-acts">
              <a className="p" href={file} download={ext ? `${p.slug}.${ext}` : true}>Tải về {FILE_KIND[ext] || 'tệp đính kèm'}</a>
            </div>
            {inlinePdf && (
              <div className="page-pdf">
                <PdfReader embed src={file} title={p.title} meta="Tệp đính kèm" />
              </div>
            )}
          </>
        )}
      </article>
    </div>
  );
}
