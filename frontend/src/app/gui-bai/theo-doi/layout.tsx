import type { Metadata } from 'next';

export const metadata: Metadata = { title: 'Theo dõi bài đã gửi', robots: { index: false } };

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
