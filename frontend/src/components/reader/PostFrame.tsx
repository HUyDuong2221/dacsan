'use client';
import { useRef, useState } from 'react';
import { PrefsButton, ReadingProgress, shareLink, useReaderPrefs } from './ReadingTools';

/** Khung đọc của bài viết độc lập: chế độ đọc, chia sẻ, tiến độ. Giữ kiểu chữ Times New Roman của mục Bài viết. */
export default function PostFrame({ slug, title, head, children }: { slug: string; title: string; head: React.ReactNode; children: React.ReactNode }) {
  const [prefs, set] = useReaderPrefs();
  const [note, setNote] = useState('');
  const body = useRef<HTMLDivElement>(null);
  return (
    <div className="post post-read" data-theme={prefs.theme} style={{ ['--scale' as string]: prefs.scale }}>
      <ReadingProgress id={`post:${slug}`} target={body} />
      <div className="wrap page">
        <article className="post-doc">
          {head}
          <div className="post-tools">
            <PrefsButton prefs={prefs} set={set} fonts={false} />
            <button type="button" className="rt-btn" onClick={async () => { setNote(await shareLink(title)); setTimeout(() => setNote(''), 2200); }}>Chia sẻ</button>
            <span role="status">{note}</span>
          </div>
          <div ref={body}>{children}</div>
        </article>
      </div>
    </div>
  );
}
