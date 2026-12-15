'use client';
import { useState } from 'react';
import { adm } from './ResourceManager';

type Props = {
  enabled: boolean; backupLeft: number; token: string; onChanged: () => void; onAuthError: () => void;
  required?: boolean; // tài khoản có quyền nhạy cảm: bắt buộc bật, không có nút tắt (máy chủ cũng từ chối tắt)
  onFinished?: () => void; // bấm "Đã lưu xong" sau khi xem mã dự phòng
};

/** Thẻ "Xác thực hai lớp" ở trang Tài khoản của tôi: bật (quét QR + nhập mã), tắt, tạo lại mã dự phòng. */
export default function TwoFactor({ enabled, backupLeft, token, onChanged, onAuthError, required, onFinished }: Props) {
  const [step, setStep] = useState<'idle' | 'password' | 'scan' | 'codes' | 'disable' | 'regen'>('idle');
  const [pw, setPw] = useState('');
  const [code, setCode] = useState('');
  const [setup, setSetup] = useState<{ secret: string; qr_svg: string } | null>(null);
  const [codes, setCodes] = useState<string[]>([]);
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);

  function reset(s: typeof step = 'idle') { setStep(s); setPw(''); setCode(''); setErr(''); }

  async function call(path: string, body: any) {
    setErr(''); setBusy(true);
    try { return await adm(path, token, { method: 'POST', body: JSON.stringify(body) }); }
    catch (e: any) { e.status === 401 ? onAuthError() : setErr(e.message); return null; }
    finally { setBusy(false); }
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (step === 'password') {
      const d = await call('/auth/totp-setup', { password: pw });
      if (d) { setSetup(d); reset('scan'); }
    } else if (step === 'scan') {
      const d = await call('/auth/totp-enable', { code });
      if (d) { setCodes(d.backup_codes); setSetup(null); reset('codes'); onChanged(); }
    } else if (step === 'disable') {
      const d = await call('/auth/totp-disable', { password: pw, code });
      if (d) { reset(); onChanged(); }
    } else if (step === 'regen') {
      const d = await call('/auth/totp-backup', { password: pw, code });
      if (d) { setCodes(d.backup_codes); reset('codes'); onChanged(); }
    }
  }

  function download() {
    const text = `Mã dự phòng xác thực hai lớp - Đặc san KH&PT\nMỗi mã dùng được một lần.\n\n${codes.join('\n')}\n`;
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([text], { type: 'text/plain' }));
    a.download = 'ma-du-phong-2fa.txt';
    a.click();
    URL.revokeObjectURL(a.href);
  }

  const pwField = (
    <label className="acc-f">Mật khẩu hiện tại
      <input className="input" type="password" required value={pw} onChange={(e) => setPw(e.target.value)} autoComplete="current-password" />
    </label>
  );
  const codeField = (label: string) => (
    <label className="acc-f">{label}
      <input className="input" required inputMode="numeric" autoComplete="one-time-code" maxLength={12} value={code}
        onChange={(e) => setCode(e.target.value)} style={{ letterSpacing: 3 }} />
    </label>
  );

  return (
    <form className="acc-card" onSubmit={submit}>
      <div className="acc-ch">
        <h2>Xác thực hai lớp</h2>
        <p>{enabled
          ? `Đang bật. Khi đăng nhập cần thêm mã 6 số từ ứng dụng xác thực. Còn ${backupLeft} mã dự phòng.`
          : step === 'codes'
            ? 'Đã bật. Từ lần đăng nhập sau cần thêm mã 6 số từ ứng dụng xác thực.'
            : 'Đang tắt. Bật để khi đăng nhập phải nhập thêm mã từ ứng dụng trên điện thoại (Google Authenticator, Microsoft Authenticator...).'}
          {required && enabled && ' Bắt buộc với tài khoản có quyền quản trị nhạy cảm nên không tắt được.'}</p>
      </div>

      {step === 'codes' && (
        <div className="acc-grid one">
          <div className="ok" role="status" style={{ margin: 0 }}>Lưu các mã dự phòng dưới đây ở nơi an toàn. Mỗi mã dùng được một lần khi không có điện thoại. Mã chỉ hiện lần này.</div>
          <pre style={{ margin: 0, padding: 12, background: '#f6f7f9', borderRadius: 8, fontSize: 16, columns: 2 }}>{codes.join('\n')}</pre>
        </div>
      )}
      {step === 'password' && <div className="acc-grid one">{pwField}</div>}
      {step === 'scan' && setup && (
        <div className="acc-grid one">
          <p style={{ margin: 0, lineHeight: 1.6 }}>1. Mở ứng dụng xác thực, chọn thêm tài khoản và quét mã QR.</p>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={`data:image/svg+xml;utf8,${encodeURIComponent(setup.qr_svg)}`} alt="Mã QR cài xác thực hai lớp" width={200} height={200} style={{ background: '#fff' }} />
          <p className="muted" style={{ margin: 0 }}>Không quét được? Nhập khóa: <code style={{ userSelect: 'all', wordBreak: 'break-all' }}>{setup.secret}</code></p>
          {codeField('2. Nhập mã 6 số ứng dụng hiển thị')}
        </div>
      )}
      {(step === 'disable' || step === 'regen') && (
        <div className="acc-grid one">{pwField}{codeField('Mã 6 số từ ứng dụng (hoặc mã dự phòng)')}</div>
      )}

      {err && <div className="err" role="alert">{err}</div>}
      <div className="acc-act">
        {step === 'idle' && !enabled && <button type="button" className="btn" onClick={() => reset('password')}>Bật xác thực hai lớp</button>}
        {step === 'idle' && enabled && (
          <>
            <button type="button" className="btn ghost" onClick={() => reset('regen')}>Tạo lại mã dự phòng</button>
            {!required && <button type="button" className="btn ghost" onClick={() => reset('disable')}>Tắt xác thực hai lớp</button>}
          </>
        )}
        {step === 'codes' && (
          <>
            <button type="button" className="btn" onClick={download}>Tải mã về (.txt)</button>
            <button type="button" className="btn ghost" onClick={() => { setCodes([]); reset(); onFinished?.(); }}>Đã lưu xong</button>
          </>
        )}
        {(step === 'password' || step === 'scan' || step === 'disable' || step === 'regen') && (
          <>
            <button className="btn" disabled={busy}>{busy ? 'Đang xử lý…' : step === 'password' ? 'Tiếp tục' : step === 'scan' ? 'Bật' : step === 'disable' ? 'Tắt' : 'Tạo mã mới'}</button>
            <button type="button" className="btn ghost" onClick={() => { setSetup(null); reset(); }}>Hủy</button>
          </>
        )}
      </div>
    </form>
  );
}
