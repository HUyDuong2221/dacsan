'use client';
import { useCallback, useEffect, useState } from 'react';
import { adm } from './ResourceManager';

const PORTS: Record<string, number> = { starttls: 587, ssl: 465, none: 25 };

/** Form cấu hình SMTP trong Hộp thư đi (quyền mail.config). Máy chủ không bao giờ trả mật khẩu đã lưu. */
export default function MailConfig({ token, onAuthError, onSaved }: { token: string; onAuthError: () => void; onSaved: () => void }) {
  const [saved, setSaved] = useState<any>(null);
  const [f, setF] = useState<any>(null);
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  const [msg, setMsg] = useState('');

  const fail = useCallback((e: any) => (e.status === 401 ? onAuthError() : setErr(e.message || 'Có lỗi xảy ra')), [onAuthError]);
  // chưa lưu trên web thì gợi ý địa chỉ đang mở trang admin (SITE_URL của máy chủ có thể là giá trị mặc định sai cổng)
  const fill = (d: any) => {
    setSaved(d);
    setF({ host: d.host, port: d.port, security: d.security, user: d.user, sender: d.sender, site_url: d.source === 'web' && d.site_url ? d.site_url : window.location.origin, password: '', current_password: '' });
  };
  useEffect(() => { adm('/mail-config/smtp', token).then(fill).catch(fail); }, [token]); // eslint-disable-line react-hooks/exhaustive-deps

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true); setErr(''); setMsg('');
    try {
      fill(await adm('/mail-config/smtp', token, { method: 'PUT', body: JSON.stringify({ ...f, port: Number(f.port) }) }));
      setMsg('Đã lưu. Hãy gửi thư thử bên dưới để kiểm tra.');
      onSaved();
    } catch (e) { fail(e); }
    setBusy(false);
  }

  async function reset() {
    if (!confirm('Bỏ cấu hình đã nhập trên web và dùng lại cấu hình trong tệp .env của máy chủ?')) return;
    setErr(''); setMsg('');
    try {
      fill(await adm('/mail-config/smtp', token, { method: 'DELETE' }));
      setMsg('Đã bỏ cấu hình trên web.');
      onSaved();
    } catch (e) { fail(e); }
  }

  if (!f) return err ? <div className="err">{err}</div> : null;
  const web = saved.source === 'web';
  const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement>) => setF({ ...f, [k]: e.target.value });

  return (
    <div style={{ marginBottom: 16 }}>
      <div className="row" style={{ marginBottom: 10 }}>
        <button type="button" className="btn ghost sm" aria-expanded={open} onClick={() => setOpen(!open)}>
          {open ? 'Ẩn cấu hình SMTP' : 'Cấu hình SMTP'}
        </button>
        <span className="muted">{web ? 'Đang dùng cấu hình nhập trên web' : 'Đang dùng cấu hình trong tệp .env của máy chủ'}</span>
      </div>
      {saved.password_error && <div className="err" role="alert">Không đọc được mật khẩu SMTP đã lưu (khóa của máy chủ đã đổi). Hãy nhập lại và lưu.</div>}
      {open && (
        <form className="form" onSubmit={save} autoComplete="off" style={{ padding: 16 }}>
          <label>Máy chủ SMTP *
            <input className="input" required maxLength={255} value={f.host} onChange={set('host')} placeholder="smtp.gmail.com" />
          </label>
          <label>Bảo mật *
            <select className="input" value={f.security} onChange={(e) => setF({ ...f, security: e.target.value, port: PORTS[e.target.value] })}>
              <option value="starttls">STARTTLS (cổng 587)</option>
              <option value="ssl">SSL/TLS (cổng 465)</option>
              <option value="none">Không mã hóa</option>
            </select>
          </label>
          <label>Cổng *
            <input className="input" type="number" required min={1} max={65535} value={f.port} onChange={set('port')} />
          </label>
          <label>Địa chỉ gửi *
            <input className="input" type="email" required maxLength={255} value={f.sender} onChange={set('sender')} placeholder="dacsan@example.vn" />
          </label>
          <label>Tài khoản SMTP
            <input className="input" maxLength={255} autoComplete="off" value={f.user} onChange={set('user')} placeholder="thường là địa chỉ email" />
          </label>
          <label>Mật khẩu SMTP <small className="muted">({web && saved.password_set ? 'đã lưu, để trống nếu không đổi' : 'Gmail dùng mật khẩu ứng dụng'})</small>
            <input className="input" type="password" maxLength={500} autoComplete="new-password" value={f.password} onChange={set('password')} />
          </label>
          <label className="full">Địa chỉ website <small className="muted">(dùng cho link trong email)</small>
            <input className="input" type="url" maxLength={300} value={f.site_url} onChange={set('site_url')} />
          </label>
          <label className="full">Mật khẩu đăng nhập của bạn * <small className="muted">(xác nhận trước khi lưu)</small>
            <input className="input" type="password" required autoComplete="current-password" value={f.current_password} onChange={set('current_password')} />
          </label>
          {err && <div className="err full" role="alert">{err}</div>}
          {msg && <div className="ok full" role="status">{msg}</div>}
          <div className="full row">
            <button className="btn" disabled={busy}>{busy ? 'Đang lưu…' : 'Lưu cấu hình'}</button>
            {web && <button type="button" className="btn ghost" onClick={reset}>Bỏ, dùng lại .env</button>}
          </div>
        </form>
      )}
    </div>
  );
}
