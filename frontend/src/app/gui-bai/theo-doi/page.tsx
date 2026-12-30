'use client';
import Link from 'next/link';
import { useState } from 'react';
import { fmtDate } from '@/lib/api';

const TONE: Record<string, string> = {
  new: '#5a6b76', replied: '#0e7a4b', reviewing: '#0B4F9C', in_review: '#5b3fa8', approved: '#0a6f80', revision: '#b26a00', accepted: '#0e7a4b', rejected: '#c8372d',
};

export default function TheoDoi() {
  const [email, setEmail] = useState('');
  const [code, setCode] = useState('');
  const [res, setRes] = useState<any>(null);
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState(false); // vừa nộp bản sửa xong

  async function look(e: React.FormEvent) {
    e.preventDefault();
    setErr(''); setRes(null); setSent(false); setBusy(true);
    try {
      const r = await fetch('/api/v1/public/submissions/track', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email, code }),
      });
      const d = await r.json().catch(() => ({}));
      if (r.ok) setRes(d); else setErr(typeof d.detail === 'string' ? d.detail : 'Không tra cứu được.');
    } catch { setErr('Không kết nối được máy chủ.'); }
    setBusy(false);
  }

  return (
    <div className="wrap page">
      <div className="pagehead">
        <div className="kicker">Gửi bài</div>
        <h1>Tra cứu tình trạng bài gửi</h1>
      </div>
      <form onSubmit={look} className="form" style={{ maxWidth: 560, gridTemplateColumns: '1fr' }}>
        <label>Email đã dùng khi gửi bài<input className="input" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} /></label>
        <label>Mã tra cứu<input className="input mono" required value={code} onChange={(e) => setCode(e.target.value)} maxLength={16} style={{ letterSpacing: '.15em', textTransform: 'uppercase' }} /></label>
        {err && <div className="err">{err}</div>}
        <div className="row"><button className="btn" disabled={busy}>Tra cứu</button><Link href="/gui-bai" className="btn ghost">Gửi bài mới</Link></div>
      </form>
      {res && (
        <div className="box" style={{ maxWidth: 560 }}>
          <div className="mono muted" style={{ fontSize: 12 }}>MÃ {res.code}</div>
          <h3 style={{ margin: '6px 0 12px' }}>{res.title}</h3>
          <div style={{ marginBottom: 12 }}>
            Tình trạng:{' '}
            <b style={{ color: TONE[res.status] || 'inherit' }}>{res.status_label}</b>
          </div>
          {res.note && (
            <div className="leadbox" style={{ margin: '0 0 12px', padding: 16 }}>
              <div className="kicker" style={{ marginBottom: 8 }}>Phản hồi của ban biên tập</div>
              <p style={{ fontStyle: 'normal', fontFamily: 'var(--sans)', fontSize: 15, whiteSpace: 'pre-wrap' }}>{res.note}</p>
            </div>
          )}
          {res.can_revise && <Revision email={email} code={code} maxMb={res.max_mb} onDone={(d) => { setRes(d); setSent(true); }} />}
          {sent && <p className="ok" role="status">Đã nhận bản sửa. Ban biên tập sẽ xem xét và phản hồi qua email.</p>}
          <div className="muted">Gửi ngày {fmtDate(res.created_at)} · Cập nhật {fmtDate(res.updated_at)}</div>
        </div>
      )}
    </div>
  );
}

/** Nộp bản sửa khi ban biên tập yêu cầu. Xác thực bằng chính email và mã vừa dùng để tra cứu. */
function Revision({ email, code, maxMb, onDone }: { email: string; code: string; maxMb: number; onDone: (d: any) => void }) {
  const [file, setFile] = useState<File | null>(null);
  const [note, setNote] = useState('');
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!file || busy) return;
    if (file.size > maxMb * 1024 * 1024) return setErr(`Bản thảo vượt quá ${maxMb}MB`);
    setErr(''); setBusy(true);
    const fd = new FormData();
    fd.append('email', email); fd.append('code', code); fd.append('note', note); fd.append('file', file);
    try {
      const r = await fetch('/api/v1/public/submissions/revision', { method: 'POST', body: fd });
      const d = await r.json().catch(() => ({}));
      if (r.ok) return onDone(d);
      setErr(typeof d.detail === 'string' ? d.detail : 'Không gửi được, vui lòng thử lại.');
    } catch { setErr('Không kết nối được máy chủ.'); }
    setBusy(false);
  }
  return (
    <form onSubmit={submit} className="form" style={{ gridTemplateColumns: '1fr', margin: '0 0 12px' }}>
      <h3 style={{ margin: 0 }}>Nộp bản sửa</h3>
      <label>Bản thảo đã sửa *<input className="input" type="file" required accept=".doc,.docx,.pdf,.odt" onChange={(e) => setFile(e.target.files?.[0] || null)} />
        <small className="muted">Word, PDF hoặc .odt, tối đa {maxMb}MB.</small></label>
      <label>Ghi chú cho ban biên tập<textarea className="input" rows={3} maxLength={2000} value={note} onChange={(e) => setNote(e.target.value)} placeholder="Tóm tắt những chỗ đã sửa" /></label>
      {err && <div className="err" role="alert">{err}</div>}
      <div className="row"><button className="btn" disabled={busy || !file}>{busy ? 'Đang gửi…' : 'Gửi bản sửa'}</button></div>
    </form>
  );
}
