'use client';
import { useEffect, useRef, useState } from 'react';
import Portal from '../ui/Portal';
import { checkMaintenance } from '@/lib/maintenance';
import { adm } from './ResourceManager';

function fmtDT(iso?: string | null) {
  if (!iso) return '—';
  const t = new Date(iso.replace(/([+-]\d{2})(\d{2})$/, '$1:$2')); // "+0700" -> "+07:00"
  if (isNaN(t.getTime())) return iso;
  const p = (n: number) => String(n).padStart(2, '0');
  return `${p(t.getDate())}/${p(t.getMonth() + 1)}/${t.getFullYear()} ${p(t.getHours())}:${p(t.getMinutes())}`;
}
const fmtEpoch = (s?: number) => (s ? fmtDT(new Date(s * 1000).toISOString()) : '—');
function fmtSize(b: number) {
  if (b >= 1024 ** 3) return `${(b / 1024 ** 3).toLocaleString('vi-VN', { maximumFractionDigits: 2 })} GB`;
  if (b >= 1024 ** 2) return `${(b / 1024 ** 2).toLocaleString('vi-VN', { maximumFractionDigits: 1 })} MB`;
  return `${Math.max(1, Math.round(b / 1024)).toLocaleString('vi-VN')} KB`;
}

const ACTIVE = ['queued', 'running', 'finishing']; // trạng thái khôi phục còn đang diễn ra
const CONFIRM = ['KHÔI PHỤC', 'KHOI PHUC'];

/** Hệ thống › Sao lưu: trạng thái sao lưu định kỳ, sao lưu ngay, tải và khôi phục bản sao lưu; trạng thái máy quét mã độc. */
export default function BackupView({ token, onAuthError }: { token: string; onAuthError: () => void }) {
  const [d, setD] = useState<any>(null);
  const [err, setErr] = useState('');
  const [msg, setMsg] = useState('');
  const [waiting, setWaiting] = useState(false);
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);
  const [pick, setPick] = useState<any>(null); // bản sao lưu đang hỏi xác nhận khôi phục
  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [formErr, setFormErr] = useState('');
  const [sending, setSending] = useState(false);
  const [watching, setWatching] = useState(false); // đang chờ một lần khôi phục chạy xong
  const [relogin, setRelogin] = useState(false); // khôi phục xong: phiên đăng nhập cũ hết hiệu lực

  function fail(e: any) {
    if (e.status === 401) return onAuthError();
    setErr(e.message || 'Có lỗi xảy ra'); setMsg('');
  }
  async function load() {
    try {
      const x = await adm('/backups', token);
      setD(x);
      if (ACTIVE.includes(x.restore?.state)) setWatching(true);
      return x;
    } catch (e) { fail(e); }
  }
  useEffect(() => {
    load();
    return () => { if (timer.current) clearInterval(timer.current); };
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  // Trong lúc khôi phục, backend có thể lỗi vài giây (đang đổi database): bỏ qua lỗi và hỏi lại.
  useEffect(() => {
    if (!watching) return;
    const t = setInterval(async () => {
      try {
        const x = await adm('/backups', token);
        setD(x);
        if (!ACTIVE.includes(x.restore?.state)) setWatching(false);
      } catch (e: any) {
        if (e.status === 401) { setWatching(false); setRelogin(true); }
      }
    }, 3000);
    return () => clearInterval(t);
  }, [watching, token]);

  async function runNow() {
    setErr(''); setMsg('');
    try {
      await adm('/backups/run', token, { method: 'POST' });
      const before = d?.status?.time;
      setWaiting(true);
      setMsg('Đã gửi yêu cầu. Sao lưu bắt đầu trong vài giây; website tạm bảo trì tới khi xong.');
      checkMaintenance();
      let n = 0;
      timer.current = setInterval(async () => {
        n += 1;
        const x = await load();
        if ((x?.status?.time && x.status.time !== before) || n > 60) {
          if (timer.current) clearInterval(timer.current);
          setWaiting(false);
          setMsg(x?.status?.time !== before ? (x.status.ok ? 'Sao lưu xong.' : 'Sao lưu lỗi, xem thông báo bên trên.') : 'Chưa thấy kết quả. Kiểm tra container backup có đang chạy không.');
        }
      }, 5000);
    } catch (e) { fail(e); }
  }

  async function download(name: string) {
    setErr('');
    try {
      const r = await adm(`/backups/${encodeURIComponent(name)}/download-link`, token, { method: 'POST' });
      window.location.href = r.url; // trình duyệt tải thẳng (tệp lớn), link hết hạn sau 5 phút
    } catch (e) { fail(e); }
  }

  function openRestore(f: any) {
    setPick(f); setPassword(''); setConfirm(''); setFormErr(''); setErr(''); setMsg('');
  }

  async function restore(ev: React.FormEvent) {
    ev.preventDefault();
    setFormErr(''); setSending(true);
    try {
      await adm(`/backups/${encodeURIComponent(pick.name)}/restore`, token, { method: 'POST', body: JSON.stringify({ password, confirm }) });
      setPick(null); setPassword('');
      await load();
      setWatching(true);
      checkMaintenance();
    } catch (e: any) {
      if (e.status === 401) return onAuthError();
      setFormErr(e.message || 'Có lỗi xảy ra');
    } finally { setSending(false); }
  }

  if (relogin) {
    return (
      <div>
        <div className="ok" role="status">Dữ liệu đã được khôi phục. Mọi phiên đăng nhập cũ đã hết hiệu lực.</div>
        <p className="muted" style={{ marginBottom: 16 }}>Đăng nhập lại bằng mật khẩu đang dùng tại thời điểm của bản sao lưu, rồi mở lại trang này để xem kết quả.</p>
        <button className="btn" onClick={onAuthError}>Đăng nhập lại</button>
      </div>
    );
  }
  if (!d) return err ? <div className="err">{err}</div> : <p className="muted">Đang tải…</p>;
  const st = d.status;
  const sc = d.scanner;
  const rs = d.restore;
  const restoring = watching || ACTIVE.includes(rs?.state);

  return (
    <div>
      <div className="st-tiles">
        <div className="st-tile">
          <span className="st-tl">Bản sao lưu gần nhất</span>
          <b className="st-tv" style={{ fontSize: 22 }}>{st ? fmtDT(st.time) : 'Chưa có'}</b>
          <span className="st-tn">
            {st ? (st.ok ? <span style={{ color: '#0e7a4b', fontWeight: 600 }}>✓ Thành công · {fmtSize(st.size)}</span> : <span style={{ color: 'var(--c-red)', fontWeight: 600 }}>✕ Lỗi</span>) : 'Container backup chưa chạy lần nào'}
          </span>
        </div>
        <div className="st-tile">
          <span className="st-tl">Số bản đang lưu</span>
          <b className="st-tv">{d.files.length}</b>
          <span className="st-tn">Tự sao lưu mỗi tuần (mặc định 02:00 Chủ nhật), xóa bản cũ quá 60 ngày (cấu hình BACKUP_DAY, BACKUP_AT, BACKUP_KEEP_DAYS)</span>
        </div>
        <div className="st-tile">
          <span className="st-tl">Quét mã độc tệp tải lên</span>
          <b className="st-tv" style={{ fontSize: 22, color: !sc.enabled ? 'var(--c-mute)' : sc.online ? '#0e7a4b' : 'var(--c-red)' }}>
            {!sc.enabled ? 'Đang tắt' : sc.online ? 'Đang hoạt động' : 'Không kết nối được'}
          </b>
          <span className="st-tn">
            {!sc.enabled ? 'Chưa đặt CLAMAV_HOST: tệp tải lên không được quét.'
              : sc.online ? 'ClamAV quét mọi tệp admin tải lên và bản thảo tác giả gửi.'
              : sc.fail_open ? 'Máy quét lỗi: tệp vẫn được nhận nhưng KHÔNG được quét (CLAMAV_FAIL_OPEN=true).'
              : 'Máy quét đang khởi động hoặc lỗi: mọi tệp tải lên bị từ chối cho tới khi máy quét hoạt động lại.'}
          </span>
        </div>
      </div>

      {!d.enabled && <div className="err">Backend chưa được gắn thư mục sao lưu (volume <code>backups</code>). Cập nhật tệp docker compose rồi khởi động lại.</div>}
      {d.enabled && d.stale && <div className="err" role="alert">Hơn 8 ngày chưa có bản sao lưu mới. Kiểm tra container <code>backup</code> (docker compose ps / logs backup).</div>}
      {st && !st.ok && <div className="err" role="alert">Lần sao lưu {fmtDT(st.time)} lỗi: {st.message}</div>}
      {restoring && rs && (
        <div className="ok" role="status">
          Đang khôi phục {rs.file}: {rs.message}. {rs.state === 'queued' ? 'Bắt đầu trong vài giây.' : 'Website đang bảo trì, đừng tắt máy chủ.'}
        </div>
      )}
      {!restoring && rs?.state === 'failed' && (
        <div className="err" role="alert">Khôi phục {rs.file} ({fmtEpoch(rs.epoch)}) thất bại: {rs.message}{rs.safety ? ` Hiện trạng trước đó được lưu ở ${rs.safety}.` : ''}</div>
      )}
      {!restoring && rs?.state === 'done' && (
        <div className="ok" role="status">Lần khôi phục gần nhất: {rs.file}, lúc {fmtEpoch(rs.epoch)}.{rs.safety ? ` Hiện trạng trước đó được lưu ở ${rs.safety}.` : ''}</div>
      )}
      {err && <div className="err" role="alert">{err}</div>}
      {msg && <div className="ok" role="status">{msg}</div>}

      <div className="tbar">
        <button className="btn" disabled={waiting || restoring || !d.enabled || d.requested} onClick={runNow}>
          {waiting || d.requested ? 'Đang chờ sao lưu…' : 'Sao lưu ngay'}
        </button>
        <span className="tbar-count">{d.files.length} bản</span>
      </div>
      <div className="tbl">
        <table className="t">
          <thead><tr><th>Bản sao lưu</th><th>Thời điểm</th><th className="st-num">Dung lượng</th><th className="t-actcell" /></tr></thead>
          <tbody>
            {d.files.map((f: any) => (
              <tr key={f.name}>
                <td className="mono">{f.name}</td>
                <td>{fmtDT(f.created_at)}</td>
                <td className="st-num">{fmtSize(f.size)}</td>
                <td className="t-actcell">
                  <div className="t-act">
                    <button className="btn ghost sm" onClick={() => download(f.name)}>Tải về</button>
                    <button className="btn danger sm" disabled={restoring} onClick={() => openRestore(f)}>Khôi phục</button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {!d.files.length && <p className="muted" style={{ padding: 16 }}>Chưa có bản sao lưu nào.</p>}
      </div>
      <p className="muted st-note">
        Mỗi bản gồm cơ sở dữ liệu, ảnh/PDF đã tải lên và bản thảo tác giả gửi (không công khai), nên chứa dữ liệu nhạy cảm: chỉ tải về máy tin cậy, lưu ở nơi an toàn.
        Bản sao lưu nằm cùng máy chủ với dữ liệu; hãy định kỳ tải một bản về nơi khác. Hướng dẫn khôi phục: docs/SAO-LUU.md. Mọi lần tải và khôi phục đều được ghi vào Nhật ký hoạt động.
      </p>

      {pick && (
        <Portal>
          <div className="drawer-wrap" style={{ alignItems: 'center', justifyContent: 'center' }}>
            <div className="drawer-bg" onClick={() => !sending && setPick(null)} />
            <div className="modal-card adm-main" role="dialog" aria-modal="true" aria-labelledby="rs-title" style={{ position: 'relative', background: 'var(--bg)', width: 'min(560px, 96vw)', maxHeight: '94vh', overflow: 'auto', padding: 24, boxShadow: '0 0 40px rgba(23,37,47,.25)' }}>
              <h2 id="rs-title" className="serif" style={{ fontSize: 22, margin: '0 0 8px' }}>Khôi phục dữ liệu</h2>
              <p style={{ margin: '0 0 10px' }}>Toàn bộ website sẽ quay về thời điểm <b>{fmtDT(pick.created_at)}</b> (<span className="mono">{pick.name}</span>).</p>
              <ul style={{ margin: '0 0 14px', paddingLeft: 20, lineHeight: 1.6 }}>
                <li>Bài viết, bài gửi, phản biện, đăng ký email, thống kê và nhật ký sau thời điểm đó sẽ mất.</li>
                <li>Tài khoản và mật khẩu cũng quay về như cũ. Mọi người phải đăng nhập lại.</li>
                <li>Số đặc san công bố sau thời điểm đó, khi công bố lại có thể gửi email thông báo lần nữa.</li>
                <li>Hệ thống tự sao lưu hiện trạng trước khi khôi phục.</li>
              </ul>
              <form onSubmit={restore} style={{ display: 'grid', gap: 14 }}>
                <label className="acc-f">Mật khẩu của bạn
                  <input className="input" type="password" required autoFocus autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
                </label>
                <label className="acc-f">Gõ KHÔI PHỤC để xác nhận
                  <input className="input" required autoComplete="off" value={confirm} onChange={(e) => setConfirm(e.target.value)} />
                </label>
                {formErr && <div className="err" role="alert">{formErr}</div>}
                <div className="row" style={{ justifyContent: 'flex-end', gap: 10 }}>
                  <button type="button" className="btn ghost" disabled={sending} onClick={() => setPick(null)}>Hủy</button>
                  <button className="btn danger" disabled={sending || !password || !CONFIRM.includes(confirm.normalize('NFC').trim().toUpperCase())}>
                    {sending ? 'Đang gửi…' : 'Khôi phục'}
                  </button>
                </div>
              </form>
            </div>
          </div>
        </Portal>
      )}
    </div>
  );
}
