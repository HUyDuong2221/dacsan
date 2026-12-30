'use client';
import { useCallback, useEffect, useRef, useState } from 'react';
import { adm } from './ResourceManager';
import Portal from '../ui/Portal';
import type { Can } from './resources';
import { fmtDT } from './datetime';
import { readParam, setParams } from './adminUrl';
import { DecisionPanel, HistoryPanel, ReviewPanel, TocPanel } from './SubmissionWorkflow';
import './workflow.css';

const COLOR: Record<string, string> = { new: '#b26a00', replied: '#0e7a4b', reviewing: '#0B4F9C', in_review: '#5b3fa8', approved: '#0a6f80', revision: '#b26a00', accepted: '#0e7a4b', rejected: '#c8372d' };
const STATUSES: [string, string][] = [['new', 'Mới nhận'], ['replied', 'Đã phản hồi'], ['reviewing', 'Đang xét duyệt'], ['in_review', 'Phân công phản biện'], ['revision', 'Yêu cầu sửa'], ['approved', 'Chấp nhận'], ['accepted', 'Đã nhận đăng'], ['rejected', 'Từ chối']];
const CLOSED = ['accepted', 'rejected'];
// bộ lọc theo việc cần làm (trùng khóa với API /dashboard)
const TODO: [string, string, (s: any) => boolean][] = [
  ['overdue', 'Có phản biện quá hạn', (s) => s.reviews.overdue > 0 && !CLOSED.includes(s.status)],
  ['ready', 'Đủ đánh giá, chờ quyết định', (s) => s.reviews.ready],
  ['no_toc', 'Nhận đăng, chưa vào mục lục', (s) => s.status === 'accepted' && !s.toc_entry],
];
const STEP = 30;
const fold = (t: string) => t.normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[đĐ]/g, 'd').toLowerCase();
const MAIL_COLOR: Record<string, string> = { sent: '#0e7a4b', pending: '#0B4F9C', failed: '#c8372d', unconfigured: '#b26a00' };

// lời chào, tên bài, mã tra cứu và liên kết tra cứu do máy chủ tự thêm vào thư
const draftFor = (s: any) => ({
  subject: `Đặc san KH&PT đã nhận bài viết (mã ${s.code})`,
  message: 'Ban biên tập đã nhận được bài viết của bạn. Cảm ơn bạn đã gửi bài cho Đặc san.',
});

export default function SubmissionsManager({ token, can, onAuthError }: { token: string; can: Can; onAuthError: () => void }) {
  const canSend = can('submissions.decide');
  const [rows, setRows] = useState<any[]>([]);
  const [filter, setFilterRaw] = useState(() => readParam('loc'));
  const [q, setQ] = useState('');
  const [limit, setLimit] = useState(STEP);
  const [ver, setVer] = useState(0); // tăng để tải lại lịch sử
  const firstOpen = useRef(readParam('bai')); // liên kết trong email mở thẳng một bài: ?bai=<id>
  const setFilter = (v: string) => { setFilterRaw(v); setLimit(STEP); setParams({ loc: v }); };
  const [sel, setSel] = useState<any | null>(null);
  const [mails, setMails] = useState<any[] | null>(null);
  const [draft, setDraft] = useState({ subject: '', message: '' });
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  const [msg, setMsg] = useState('');

  const fail = useCallback((e: any) => (e.status === 401 ? onAuthError() : setErr(e.message)), [onAuthError]);
  const load = useCallback(async () => {
    try {
      const list = await adm('/submissions', token);
      setRows(list);
      const want = firstOpen.current; firstOpen.current = '';
      const row = want && list.find((s: any) => String(s.id) === want);
      if (row) open(row); else if (want) { setParams({ bai: '' }); setErr('Bài gửi này không còn trên hệ thống.'); }
    } catch (e) { fail(e); }
  }, [token, fail]); // eslint-disable-line react-hooks/exhaustive-deps

  const todo = TODO.find(([k]) => k === filter);
  const byFilter = rows.filter((s) => (!filter ? true : todo ? todo[2](s) : s.status === filter));
  const needle = fold(q.trim());
  const shown = needle ? byFilter.filter((s) => fold(`${s.code} ${s.name} ${s.email} ${s.title} ${s.field_name}`).includes(needle)) : byFilter;
  const count = (k: string) => rows.filter((s) => s.status === k).length;
  useEffect(() => { load(); }, [load]);

  const loadMails = useCallback(async (sid: number) => {
    try { setMails(await adm(`/submissions/${sid}/emails`, token)); } catch (e) { fail(e); }
  }, [token, fail]);

  function open(s: any) {
    setParams({ bai: String(s.id) });
    setSel({ ...s }); setDraft(draftFor(s)); setMails(null); setErr(''); setMsg('');
    loadMails(s.id);
  }

  function close() { setSel(null); setParams({ bai: '' }); }

  // sau mỗi thao tác xử lý: cập nhật hộp thoại (giữ ghi chú nội bộ đang gõ dở), bảng, thư và lịch sử
  async function changed(s?: any) {
    try {
      const fresh = s || await adm(`/submissions/${sel.id}`, token);
      setSel((cur: any) => (cur && cur.id === fresh.id ? { ...fresh, note_internal: cur.note_internal } : cur));
      setVer((v) => v + 1); loadMails(fresh.id); load();
    } catch (e) { fail(e); }
  }
  const wf = { sub: sel, token, onChanged: changed, onError: (e: any) => { setMsg(''); fail(e); }, onDone: (t: string) => { setErr(''); setMsg(t); } };

  async function send(e: React.FormEvent) {
    e.preventDefault();
    if (!confirm(`Gửi email đến ${sel.email}?`)) return;
    setBusy(true); setErr(''); setMsg('');
    try {
      const r = await adm(`/submissions/${sel.id}/email`, token, { method: 'POST', body: JSON.stringify(draft) });
      await changed(r.submission);
      if (r.email.status === 'unconfigured') {
        setErr('Máy chủ chưa cấu hình SMTP nên thư CHƯA được gửi đi (đã lưu ở Hộp thư đi).');
      } else {
        setMsg('Đã đưa thư vào hàng gửi. Xem kết quả ở "Email đã gửi" bên dưới.');
        setDraft({ subject: draft.subject, message: '' });
      }
    } catch (e) { fail(e); }
    setBusy(false);
  }

  async function resend(m: any) {
    setErr(''); setMsg('');
    try {
      const r = await adm(`/submissions/${sel.id}/emails/${m.id}/resend`, token, { method: 'POST' });
      await changed(r.submission);
      setMsg('Đang gửi lại. Bấm "Tải lại" sau vài giây để xem kết quả.');
      setTimeout(() => loadMails(sel.id), 3000); // thư gửi nền
    } catch (e) { fail(e); }
  }

  async function saveNote() {
    setErr(''); setMsg('');
    try {
      await adm(`/submissions/${sel.id}`, token, { method: 'PUT', body: JSON.stringify({ note_internal: sel.note_internal || '' }) });
      setMsg('Đã lưu ghi chú'); load();
    } catch (e) { fail(e); }
  }

  async function remove(s: any) {
    if (!confirm(`Xóa vĩnh viễn bài gửi “${s.title}” và bản thảo đính kèm?`)) return;
    try { await adm(`/submissions/${s.id}`, token, { method: 'DELETE' }); close(); setMsg('Đã xóa'); load(); } catch (e) { fail(e); }
  }

  async function download(s: any, old?: any) {
    const r = await fetch(`/api/v1/admin/submissions/${s.id}/file${old ? `?old=${old.id}` : ''}`, { credentials: 'same-origin' });
    if (!r.ok) return setErr('Không tải được bản thảo');
    const url = URL.createObjectURL(await r.blob());
    const a = document.createElement('a');
    a.href = url; a.download = (old || s).file_name; a.click();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
  }

  return (
    <div>
      <div className="row" style={{ marginBottom: 16 }}>
        <select className="input" style={{ maxWidth: 280 }} aria-label="Lọc bài gửi" value={filter} onChange={(e) => setFilter(e.target.value)}>
          <option value="">Tất cả bài gửi ({rows.length})</option>
          <optgroup label="Cần xử lý">{TODO.map(([k, l, f]) => <option key={k} value={k}>{l} ({rows.filter(f).length})</option>)}</optgroup>
          <optgroup label="Theo trạng thái">{STATUSES.map(([k, l]) => <option key={k} value={k}>{l} ({count(k)})</option>)}</optgroup>
        </select>
        <input className="input" type="search" style={{ maxWidth: 320 }} aria-label="Tìm bài gửi" placeholder="Tìm mã, tác giả, tiêu đề…" value={q} onChange={(e) => { setQ(e.target.value); setLimit(STEP); }} />
        <span className="muted" aria-live="polite">{shown.length} bài gửi</span>
      </div>
      {!sel && err && <div className="err">{err}</div>}
      {!sel && msg && <div className="ok">{msg}</div>}
      <div className="tbl">
        <table className="t">
          <thead><tr><th>Ngày gửi</th><th>Mã</th><th>Tác giả</th><th>Tiêu đề</th><th>Chuyên mục đề xuất</th><th>Trạng thái</th><th /></tr></thead>
          <tbody>
            {shown.slice(0, limit).map((s) => (
              <tr key={s.id}>
                <td>{(s.created_at || '').slice(0, 10)}</td>
                <td className="mono">{s.code}</td>
                <td>{s.name}<div className="muted">{s.email}</div></td>
                <td>{s.title}</td>
                <td>{s.field_name}</td>
                <td><b style={{ color: COLOR[s.status] }}>{s.status_label}</b>{s.reviews.open + s.reviews.submitted > 0 && !CLOSED.includes(s.status) && <div className="muted">{s.reviews.submitted} đánh giá{s.reviews.open > 0 && `, chờ ${s.reviews.open}`}{s.reviews.overdue > 0 && <b style={{ color: '#c8372d' }}> · {s.reviews.overdue} quá hạn</b>}</div>}</td>
                <td><button className="btn ghost sm" onClick={() => open(s)}>Xem</button></td>
              </tr>
            ))}
          </tbody>
        </table>
        {!shown.length && <p className="muted">{rows.length ? 'Không có bài khớp bộ lọc.' : 'Chưa có bài gửi.'}</p>}
      </div>
      {shown.length > limit && <button type="button" className="btn ghost" onClick={() => setLimit(limit + STEP)}>Xem thêm ({shown.length - limit})</button>}

      {sel && (
        <Portal>
          <div className="drawer-wrap" style={{ alignItems: 'center', justifyContent: 'center' }}>
            <div className="drawer-bg" onClick={close} />
            <div className="modal-card adm-main" style={{ position: 'relative', background: 'var(--bg)', width: 'min(960px, 96vw)', maxHeight: '94vh', overflow: 'auto', padding: 24, boxShadow: '0 0 40px rgba(23,37,47,.25)' }}>
              <div className="row" style={{ justifyContent: 'space-between' }}>
                <div className="kicker">Bài gửi · mã {sel.code}</div>
                <button className="btn ghost sm" onClick={close}>✕ Đóng</button>
              </div>
              <h2 className="serif" style={{ fontSize: 24, margin: '8px 0 12px' }}>{sel.title}</h2>
              <div className="row sub-status" style={{ marginBottom: 12 }}>
                <span className="muted">Trạng thái:</span>
                <span className="sub-badge" style={{ color: COLOR[sel.status], borderColor: COLOR[sel.status] }}>{sel.status_label}</span>
              </div>

              <p className="muted" style={{ lineHeight: 1.7 }}>
                <b>{sel.name}</b> · <a href={`mailto:${sel.email}`}>{sel.email}</a>{sel.phone && ` · ${sel.phone}`}<br />
                {sel.organization && <>Đơn vị: {sel.organization}<br /></>}
                Chuyên mục đề xuất: {sel.field_name || '—'} · Gửi lúc {fmtDT(sel.created_at)}
              </p>
              <div className="leadbox" style={{ maxWidth: 'none', padding: 16 }}>
                <div className="kicker" style={{ marginBottom: 8 }}>Tóm tắt</div>
                <p style={{ fontStyle: 'normal', fontFamily: 'var(--sans)', fontSize: 15, whiteSpace: 'pre-wrap' }}>{sel.abstract}</p>
              </div>
              <div className="row" style={{ margin: '0 0 16px' }}>
                <button className="btn" onClick={() => download(sel)}>Tải bản thảo ({sel.file_name})</button>
                {sel.old_files?.map((f: any, i: number) => <button key={f.id} type="button" className="btn ghost sm" title={f.file_name} onClick={() => download(sel, f)}>Bản {i + 1} (cũ, đến {fmtDT(f.replaced_at)})</button>)}
              </div>

              {(err || msg) && <div className="wf-flash">{err && <div className="err" role="alert">{err}</div>}{msg && <div className="ok" role="status">{msg}</div>}</div>}

              {canSend && <DecisionPanel {...wf} />}
              <TocPanel {...wf} canDecide={canSend} />
              <ReviewPanel {...wf} can={can} />

              {canSend && (
                <form className="form" onSubmit={send} style={{ gridTemplateColumns: '1fr', padding: 16 }}>
                  <div className="kicker">Trao đổi khác với tác giả ({sel.email})</div>
                  <label>Tiêu đề email *
                    <input className="input" required maxLength={300} value={draft.subject} onChange={(e) => setDraft({ ...draft, subject: e.target.value })} />
                  </label>
                  <label>Nội dung * <small className="muted">(thư tự thêm lời chào, tên bài và mã tra cứu; tác giả cũng thấy nội dung này khi tra cứu)</small>
                    <textarea className="input" rows={5} required maxLength={5000} value={draft.message} onChange={(e) => setDraft({ ...draft, message: e.target.value })} />
                  </label>
                  <div className="row">
                    <button className="btn" disabled={busy || !draft.subject.trim() || !draft.message.trim()}>{busy ? 'Đang gửi…' : 'Gửi email'}</button>
                  </div>
                </form>
              )}

              <HistoryPanel sub={sel} token={token} version={ver} onError={fail} />
              <div style={{ margin: '0 0 16px' }}>
                <div className="row" style={{ justifyContent: 'space-between', marginBottom: 8 }}>
                  <div className="kicker">Email đã gửi</div>
                  <button className="btn ghost sm" onClick={() => loadMails(sel.id)}>Tải lại</button>
                </div>
                {!mails && <p className="muted">Đang tải…</p>}
                {mails && !mails.length && <p className="muted">Chưa gửi email nào.</p>}
                {mails?.map((m) => (
                  <div key={m.id} className="leadbox" style={{ maxWidth: 'none', margin: '0 0 8px', padding: 14 }}>
                    <div><b>{m.subject}</b> · <b style={{ color: MAIL_COLOR[m.status] }}>{m.status_label}</b> <span className="muted">· {fmtDT(m.sent_at || m.created_at)}</span></div>
                    <p style={{ fontStyle: 'normal', fontFamily: 'var(--sans)', fontSize: 14, whiteSpace: 'pre-wrap' }}>{m.message}</p>
                    {m.error && <div className="err">{m.error}</div>}
                    {canSend && m.status !== 'sent' && <button type="button" className="btn ghost sm" onClick={() => resend(m)}>Gửi lại</button>}
                  </div>
                ))}
              </div>

              <div className="form" style={{ gridTemplateColumns: '1fr', padding: 16 }}>
                <label>Ghi chú nội bộ <small className="muted">(chỉ ban biên tập thấy)</small>
                  <textarea className="input" rows={3} readOnly={!canSend} value={sel.note_internal || ''} onChange={(e) => setSel({ ...sel, note_internal: e.target.value })} />
                </label>
              </div>
              <div className="row">
                {canSend && <button className="btn ghost" onClick={saveNote}>Lưu ghi chú</button>}
                {can('submissions.delete') && <button className="btn danger" style={{ marginLeft: 'auto' }} onClick={() => remove(sel)}>Xóa bài gửi</button>}
              </div>
            </div>
          </div>
        </Portal>
      )}
    </div>
  );
}
