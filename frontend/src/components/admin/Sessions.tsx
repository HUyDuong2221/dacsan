'use client';
import { useEffect, useState } from 'react';
import { adm } from './ResourceManager';

type Row = { current: boolean; created_at: string; last_seen: string; ip: string; user_agent: string };
type Props = { token: string; idleMinutes: number; onAuthError: () => void };

/** Thẻ "Phiên đăng nhập" ở trang Tài khoản của tôi: các thiết bị đang đăng nhập và nút đăng xuất các thiết bị khác. */
export default function Sessions({ token, idleMinutes, onAuthError }: Props) {
  const [rows, setRows] = useState<Row[] | null>(null);
  const [err, setErr] = useState('');
  const [msg, setMsg] = useState('');
  const [busy, setBusy] = useState(false);

  const fail = (e: any) => (e.status === 401 ? onAuthError() : setErr(e.message));
  const load = () => adm('/auth/sessions', token).then(setRows).catch(fail);
  useEffect(() => { load(); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  async function endOthers() {
    if (!confirm('Đăng xuất tài khoản này khỏi mọi thiết bị khác?')) return;
    setErr(''); setMsg(''); setBusy(true);
    try {
      const d = await adm('/auth/logout-others', token, { method: 'POST' });
      setMsg(d.ended ? `Đã đăng xuất ${d.ended} phiên trên thiết bị khác.` : 'Không còn phiên nào trên thiết bị khác.');
      await load();
    } catch (e) { fail(e); }
    setBusy(false);
  }

  const others = rows ? rows.filter((r) => !r.current).length : 0;
  return (
    <div className="acc-card">
      <div className="acc-ch">
        <h2>Phiên đăng nhập</h2>
        <p>Các thiết bị đang đăng nhập bằng tài khoản này. Phiên tự kết thúc sau {idleMinutes} phút không thao tác. Thấy thiết bị lạ thì đăng xuất các thiết bị khác rồi đổi mật khẩu.</p>
      </div>
      {rows && (
        <ul className="acc-sess">
          {rows.map((r, i) => (
            <li key={i}>
              <b>{device(r.user_agent)}</b>
              {r.current && <span className="acc-tag">Thiết bị này</span>}
              <small>{r.ip || 'Không rõ IP'} · hoạt động lúc {when(r.last_seen)} · đăng nhập lúc {when(r.created_at)}</small>
            </li>
          ))}
        </ul>
      )}
      {err && <div className="err" role="alert">{err}</div>}
      {msg && <div className="ok" role="status">{msg}</div>}
      <div className="acc-act">
        <button type="button" className="btn ghost" disabled={busy || !others} onClick={endOthers}>
          {busy ? 'Đang xử lý…' : `Đăng xuất các thiết bị khác${others ? ` (${others})` : ''}`}
        </button>
      </div>
    </div>
  );
}

function when(iso: string) {
  return new Date(iso).toLocaleString('vi-VN', { dateStyle: 'short', timeStyle: 'short' });
}

// Tên trình duyệt + hệ điều hành đọc từ User-Agent. Thứ tự kiểm tra quan trọng: Edge, Cốc Cốc, Opera đều chứa "Chrome";
// Android chứa "Linux"; iPhone chứa "Mac OS X".
function device(ua: string) {
  const b = /Edg\//.test(ua) ? 'Edge' : /coc_coc/i.test(ua) ? 'Cốc Cốc' : /OPR\//.test(ua) ? 'Opera' : /Firefox\//.test(ua) ? 'Firefox'
    : /Chrome\//.test(ua) ? 'Chrome' : /Safari\//.test(ua) ? 'Safari' : '';
  const o = /Windows/.test(ua) ? 'Windows' : /Android/.test(ua) ? 'Android' : /iPhone|iPad|iPod/.test(ua) ? 'iOS'
    : /Mac OS X|Macintosh/.test(ua) ? 'macOS' : /Linux/.test(ua) ? 'Linux' : '';
  if (b && o) return `${b} trên ${o}`;
  return b || o || (ua ? ua.slice(0, 60) : 'Không rõ thiết bị');
}
