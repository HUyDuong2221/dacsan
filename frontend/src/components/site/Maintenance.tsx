'use client';
import { useEffect, useRef, useState } from 'react';
import { usePathname } from 'next/navigation';
import { get } from '@/lib/api';
import { MAINTENANCE_CHECK, MaintenanceState } from '@/lib/maintenance';
import './maintenance.css';

const BUSY_MS = 3000;
const IDLE_MS = 10000;

/**
 * Trang "đang bảo trì" phủ toàn màn hình khi hệ thống sao lưu hoặc khôi phục dữ liệu, trên mọi trang đang mở.
 * Trang bên dưới vẫn còn (nội dung đang nhập không mất khi sao lưu). Hết bảo trì:
 *   - sao lưu: gỡ lớp phủ;
 *   - khôi phục, hoặc trang mở đúng lúc bảo trì (/bao-tri): tải lại để lấy dữ liệu mới;
 *   - trang quản trị sau khôi phục: báo kết quả rồi mới tải lại (phiên đăng nhập cũ đã hết hiệu lực).
 */
export default function Maintenance({ initial }: { initial: MaintenanceState | null }) {
  const path = usePathname();
  const [state, setState] = useState(initial);
  const [result, setResult] = useState<'done' | 'failed' | null>(null); // thông báo kết quả khôi phục cho quản trị
  const [standalone, setStandalone] = useState(false);
  const wasActive = useRef(!!initial?.active);
  const sawRestore = useRef(initial?.kind === 'restore');
  const box = useRef<HTMLDivElement>(null);
  const active = !!state?.active;
  const shown = active || !!result;

  useEffect(() => {
    let alive = true;
    let timer: ReturnType<typeof setTimeout>;
    async function check() {
      clearTimeout(timer);
      let next: MaintenanceState | null = null;
      try { next = await get<MaintenanceState>('/maintenance'); } catch {} // backend bận vài giây: giữ nguyên, hỏi lại
      if (!alive) return;
      if (next) {
        const waitingPage = !!document.getElementById('mt-standalone');
        setStandalone(waitingPage);
        setState(next);
        if (next.active) {
          wasActive.current = true;
          if (next.kind === 'restore') sawRestore.current = true;
          setResult(null);
        } else if (wasActive.current || waitingPage) {
          wasActive.current = false;
          const restored = sawRestore.current;
          sawRestore.current = false;
          if (restored && window.location.pathname.startsWith('/admin')) setResult(next.restore || 'done');
          else if (waitingPage && window.location.pathname === '/bao-tri') window.location.replace('/');
          else if (waitingPage || restored) window.location.reload();
        }
      }
      timer = setTimeout(check, wasActive.current ? BUSY_MS : IDLE_MS);
    }
    check();
    window.addEventListener(MAINTENANCE_CHECK, check);
    window.addEventListener('focus', check);
    return () => {
      alive = false;
      clearTimeout(timer);
      window.removeEventListener(MAINTENANCE_CHECK, check);
      window.removeEventListener('focus', check);
    };
  }, [path]);

  // Khóa trang bên dưới (không bấm, không tab vào được) khi đang hiện lớp phủ.
  useEffect(() => {
    if (!shown) return;
    const others = Array.from(document.body.children).filter((el) => el !== box.current) as HTMLElement[];
    others.forEach((el) => el.setAttribute('inert', ''));
    document.body.classList.add('mt-on');
    box.current?.focus();
    return () => {
      others.forEach((el) => el.removeAttribute('inert'));
      document.body.classList.remove('mt-on');
    };
  }, [shown]);

  if (!shown) return null;
  const restoring = state?.kind === 'restore';
  return (
    <div className="mt-root" role="alertdialog" aria-modal="true" aria-labelledby="mt-title" aria-describedby="mt-text" tabIndex={-1} ref={box}>
      <div className="mt-card">
        <p className="mt-brand">Đặc san Khoa học &amp; Phát triển thành phố Đà Nẵng</p>
        {result ? (
          <>
            <h1 id="mt-title">{result === 'done' ? 'Đã khôi phục dữ liệu' : 'Khôi phục không thành công'}</h1>
            <p id="mt-text">
              {result === 'done'
                ? 'Mọi phiên đăng nhập cũ đã hết hiệu lực. Hãy đăng nhập lại bằng mật khẩu dùng tại thời điểm của bản sao lưu.'
                : 'Xem lý do ở mục Hệ thống › Sao lưu và bảo mật tệp.'}
            </p>
            <button className="mt-btn" onClick={() => window.location.reload()}>{result === 'done' ? 'Đăng nhập lại' : 'Tiếp tục'}</button>
          </>
        ) : (
          <>
            <span className="mt-spin" aria-hidden="true" />
            <h1 id="mt-title">Website đang bảo trì</h1>
            <p id="mt-text">
              Hệ thống đang {restoring ? 'khôi phục' : 'sao lưu'} dữ liệu. Trang sẽ tự hoạt động trở lại khi xong, bạn không cần tải lại.
            </p>
            {!restoring && !standalone && <p className="mt-note">Nội dung bạn đang nhập vẫn được giữ, đừng đóng trang này.</p>}
          </>
        )}
      </div>
    </div>
  );
}
