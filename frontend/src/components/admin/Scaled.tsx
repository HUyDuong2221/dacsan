'use client';
import { useEffect, useRef, useState } from 'react';

/* Khung xem trước: thu nhỏ nội dung rộng `width` px vừa bề rộng khung, giữ nguyên tỉ lệ thật của website. Chỉ để xem. */
export default function Scaled({ width, children }: { width: number; children: React.ReactNode }) {
  const box = useRef<HTMLDivElement>(null);
  const inner = useRef<HTMLDivElement>(null);
  const [size, setSize] = useState({ k: 0.5, h: 260 });
  useEffect(() => {
    const el = box.current, body = inner.current;
    if (!el || !body) return;
    body.setAttribute('inert', ''); // chỉ để xem: không bấm, không nhận tiêu điểm bàn phím
    const measure = () => setSize({ k: el.clientWidth / width, h: body.offsetHeight });
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    ro.observe(body);
    measure();
    return () => ro.disconnect();
  }, [width]);
  return (
    <div ref={box} className="hdr-prev" style={{ width: '100%', height: size.h * size.k + 2, overflow: 'hidden', border: '1px solid #DCE5F0', borderRadius: 8, background: '#fff', position: 'relative' }}>
      <div ref={inner} style={{ width, transform: `scale(${size.k})`, transformOrigin: 'top left', position: 'absolute', left: 0, top: 0, pointerEvents: 'none' }}>{children}</div>
    </div>
  );
}
