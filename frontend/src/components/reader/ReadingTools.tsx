'use client';
import { useEffect, useRef, useState, type RefObject } from 'react';
import { createPortal } from 'react-dom';
import { readPos, savePos } from '@/lib/readpos';
import './reading-tools.css';

// Cỡ chữ, kiểu chữ, màu nền khi đọc: nhớ trên trình duyệt, dùng chung cho bài trong số và bài viết độc lập.
export type Prefs = { scale: number; font: 'serif' | 'sans'; theme: 'light' | 'sepia' | 'dark' };
const KEY = 'dacsan_reader';
const DEF: Prefs = { scale: 1, font: 'serif', theme: 'light' };
const MIN = 0.8, MAX = 1.5;

export function useReaderPrefs(): [Prefs, (p: Partial<Prefs>) => void] {
  const [prefs, setPrefs] = useState<Prefs>(DEF);
  useEffect(() => {
    try {
      const p = JSON.parse(localStorage.getItem(KEY) || '{}') || {};
      setPrefs({
        scale: Math.min(MAX, Math.max(MIN, Number(p.scale) || 1)),
        font: p.font === 'sans' ? 'sans' : 'serif',
        theme: ['sepia', 'dark'].includes(p.theme) ? p.theme : 'light',
      });
    } catch { /* giữ mặc định */ }
  }, []);
  const set = (p: Partial<Prefs>) => setPrefs((old) => {
    const next = { ...old, ...p };
    try { localStorage.setItem(KEY, JSON.stringify(next)); } catch { /* trình duyệt chặn lưu trữ */ }
    return next;
  });
  return [prefs, set];
}

const THEMES = [['light', 'Sáng'], ['sepia', 'Ngà'], ['dark', 'Tối']] as const;

/** Nút "Aa": bảng chỉnh cỡ chữ, kiểu chữ, màu nền. */
export function PrefsButton({ prefs, set, fonts = true }: { prefs: Prefs; set: (p: Partial<Prefs>) => void; fonts?: boolean }) {
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  const btn = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!open) return;
    const away = (e: PointerEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); };
    const esc = (e: KeyboardEvent) => { if (e.key === 'Escape') { setOpen(false); btn.current?.focus(); } };
    document.addEventListener('pointerdown', away);
    document.addEventListener('keydown', esc);
    return () => { document.removeEventListener('pointerdown', away); document.removeEventListener('keydown', esc); };
  }, [open]);
  const size = (d: number) => set({ scale: Math.min(MAX, Math.max(MIN, Math.round((prefs.scale + d) * 10) / 10)) });
  return (
    <div className="rt-prefs" ref={box}>
      <button ref={btn} type="button" className="rt-btn" aria-expanded={open} onClick={() => setOpen(!open)}><b aria-hidden="true">Aa</b><span>Chế độ đọc</span></button>
      {open && (
        <div className="rt-pop" role="group" aria-label="Chế độ đọc">
          <div className="rt-row"><span>Cỡ chữ</span>
            <div className="rt-seg">
              <button type="button" onClick={() => size(-0.1)} disabled={prefs.scale <= MIN} aria-label="Giảm cỡ chữ">A−</button>
              <output aria-live="polite">{Math.round(prefs.scale * 100)}%</output>
              <button type="button" onClick={() => size(0.1)} disabled={prefs.scale >= MAX} aria-label="Tăng cỡ chữ">A+</button>
            </div>
          </div>
          {fonts && (
            <div className="rt-row"><span>Kiểu chữ</span>
              <div className="rt-seg">
                <button type="button" aria-pressed={prefs.font === 'serif'} onClick={() => set({ font: 'serif' })}>Có chân</button>
                <button type="button" aria-pressed={prefs.font === 'sans'} onClick={() => set({ font: 'sans' })}>Không chân</button>
              </div>
            </div>
          )}
          <div className="rt-row"><span>Màu nền</span>
            <div className="rt-seg">
              {THEMES.map(([k, l]) => <button key={k} type="button" aria-pressed={prefs.theme === k} onClick={() => set({ theme: k })}>{l}</button>)}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

/** Vạch tiến độ ở mép trên màn hình và lời mời đọc tiếp chỗ đang dở. target: khối chữ của bài. */
export function ReadingProgress({ id, target }: { id: string; target: RefObject<HTMLElement | null> }) {
  const [ratio, setRatio] = useState(0);
  const [resume, setResume] = useState(0);
  const [ready, setReady] = useState(false);
  useEffect(() => {
    setReady(true);
    const old = readPos(id);
    if (old && !location.hash && window.scrollY < 200) setResume(old);
    let raf = 0, timer = 0, moved = false;
    const now = () => {
      const el = target.current;
      if (!el) return 0;
      const r = el.getBoundingClientRect();
      const span = r.height - window.innerHeight * 0.6;
      return span <= 0 ? (r.bottom < window.innerHeight ? 1 : 0) : Math.min(1, Math.max(0, (window.innerHeight * 0.2 - r.top) / span));
    };
    const on = () => {
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(() => {
        const v = now();
        setRatio(v);
        if (v > 0.05) { moved = true; setResume(0); }
        window.clearTimeout(timer);
        // chưa cuộn tới đâu thì giữ nguyên chỗ đã lưu lần trước
        timer = window.setTimeout(() => { if (moved) savePos(id, v > 0.05 && v < 0.95 ? Math.round(v * 1000) / 1000 : 0); }, 400);
      });
    };
    window.addEventListener('scroll', on, { passive: true });
    return () => { window.removeEventListener('scroll', on); cancelAnimationFrame(raf); window.clearTimeout(timer); };
  }, [id, target]);
  if (!ready) return null;
  const jump = () => {
    const el = target.current;
    if (!el) return;
    const r = el.getBoundingClientRect();
    window.scrollTo({ top: window.scrollY + r.top - window.innerHeight * 0.2 + resume * (r.height - window.innerHeight * 0.6) });
    setResume(0);
  };
  // gắn vào body: <main> tạo ngữ cảnh xếp lớp riêng nên phần tử bên trong không nằm trên đầu trang được
  return createPortal(
    <>
      <div className="rt-progress" aria-hidden="true"><i style={{ transform: `scaleX(${ratio})` }} /></div>
      {resume > 0 && <ResumeBar text={`Bạn đang đọc dở bài này (${Math.round(resume * 100)}%).`} onGo={jump} onClose={() => { savePos(id, 0); setResume(0); }} />}
    </>,
    document.body,
  );
}

export function ResumeBar({ text, onGo, onClose }: { text: string; onGo: () => void; onClose: () => void }) {
  return (
    <div className="rt-resume" role="status">
      <span>{text}</span>
      <button type="button" className="go" onClick={onGo}>Đọc tiếp</button>
      <button type="button" className="x" onClick={onClose} aria-label="Bỏ qua, đọc từ đầu">✕</button>
    </div>
  );
}

/** Đề mục đang đọc, để tô trong mục lục bài. ids theo thứ tự xuất hiện. */
export function useActiveHeading(ids: string[]): string {
  const [on, setOn] = useState('');
  const key = ids.join('|');
  useEffect(() => {
    const list = key ? key.split('|') : [];
    let raf = 0;
    const calc = () => {
      let cur = '';
      for (const id of list) { const el = document.getElementById(id); if (el && el.getBoundingClientRect().top <= 170) cur = id; }
      setOn(cur);
    };
    const on = () => { cancelAnimationFrame(raf); raf = requestAnimationFrame(calc); };
    calc();
    window.addEventListener('scroll', on, { passive: true });
    return () => { window.removeEventListener('scroll', on); cancelAnimationFrame(raf); };
  }, [key]);
  return on;
}

/** Chia sẻ bằng bảng của điện thoại nếu có, không thì sao chép liên kết. Trả lời nhắn để hiện (rỗng = không cần báo). */
export async function shareLink(title: string): Promise<string> {
  const url = window.location.href;
  if (navigator.share && window.matchMedia('(pointer: coarse)').matches) {
    try { await navigator.share({ title, url }); } catch { /* người dùng đóng bảng chia sẻ */ }
    return '';
  }
  try { await navigator.clipboard.writeText(url); return 'Đã sao chép liên kết'; } catch { return 'Không sao chép được'; }
}
