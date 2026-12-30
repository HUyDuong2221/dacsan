'use client';
import { useCallback, useEffect, useState } from 'react';
import { adm } from './ResourceManager';
import { fmtDT } from './datetime';
import type { Can } from './resources';

// Các khối xử lý trong hộp thoại Bài gửi: quyết định, phản biện, đưa vào mục lục, lịch sử.
type Common = { sub: any; token: string; onChanged: (s?: any) => void; onError: (e: any) => void; onDone: (text: string) => void };

const mailNote = (st?: string | null) => (st === 'unconfigured' ? ' Máy chủ chưa cấu hình SMTP nên thư CHƯA được gửi (đã lưu ở Hộp thư đi).' : st ? ' Thư đang được gửi.' : '');
const ACTION: Record<string, string> = { reviewing: 'Đưa vào xét duyệt', in_review: 'Chuyển sang phản biện', approved: 'Chấp nhận', revision: 'Yêu cầu sửa', rejected: 'Từ chối', accepted: 'Nhận đăng' };
const LETTER: Record<string, string> = {
  approved: 'Ban biên tập đã chấp nhận bài viết của bạn. Chúng tôi sẽ thông báo khi bài được xếp vào số đăng cụ thể.',
  revision: 'Ban biên tập đề nghị bạn chỉnh sửa bài viết theo các góp ý dưới đây, sau đó nộp bản sửa tại trang tra cứu bài gửi (dùng email và mã tra cứu).\n\nGóp ý:\n',
  rejected: 'Sau khi xem xét, ban biên tập rất tiếc chưa thể sử dụng bài viết của bạn. Cảm ơn bạn đã quan tâm và gửi bài cho Đặc san.',
  accepted: 'Bài viết của bạn đã được nhận đăng trên Đặc san. Cảm ơn bạn đã gửi bài.',
};

export function DecisionPanel({ sub, token, onChanged, onError, onDone }: Common) {
  const [to, setTo] = useState('');
  const [note, setNote] = useState('');
  const [notify, setNotify] = useState(false);
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);
  useEffect(() => { setTo(''); setNote(''); setNotify(false); setMessage(''); }, [sub.id, sub.status]);
  if (!sub.next_statuses?.length) return null;

  function pick(v: string) { setTo(v); setNotify(!!LETTER[v]); setMessage(LETTER[v] || ''); }
  async function insertReviews() {
    try {
      const rs = (await adm(`/submissions/${sub.id}/reviews`, token)).filter((r: any) => r.status === 'submitted' && r.form_data?.comments_author);
      if (!rs.length) return onError(new Error('Chưa có nhận xét phản biện nào để chèn'));
      const text = rs.map((r: any, i: number) => `Phản biện ${i + 1}:\n${r.form_data.comments_author}`).join('\n\n'); // không nêu tên phản biện viên
      setMessage((m) => `${m.trimEnd()}\n\n${text}`.trim().slice(0, 5000));
    } catch (e) { onError(e); }
  }
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      const r = await adm(`/submissions/${sub.id}/decision`, token, { method: 'POST', body: JSON.stringify({ status: to, note, message: notify ? message : '' }) });
      onChanged(r); onDone(`Đã chuyển sang “${r.status_label}”.${mailNote(r.email_status)}`);
    } catch (e) { onError(e); }
    setBusy(false);
  }
  return (
    <section className="wf">
      <h3>Quyết định</h3>
      <div className="wf-acts" role="group" aria-label="Chọn bước tiếp theo">
        {sub.next_statuses.map((s: any) => (
          <button type="button" key={s.value} aria-pressed={to === s.value} className={'wf-act' + (to === s.value ? ' on' : '') + (s.value === 'rejected' ? ' no' : '')} onClick={() => pick(s.value)}>{ACTION[s.value] || s.label}</button>
        ))}
      </div>
      {to && (
        <form onSubmit={submit} className="wf-form">
          <label>Lý do, ghi chú nội bộ * <small className="muted">(lưu vào lịch sử, tác giả không thấy)</small>
            <textarea className="input" rows={2} required maxLength={5000} value={note} onChange={(e) => setNote(e.target.value)} />
          </label>
          <label className="wf-chk"><input type="checkbox" checked={notify} onChange={(e) => setNotify(e.target.checked)} /> Gửi email báo tác giả ({sub.email})</label>
          {notify && (
            <>
              <label>Nội dung gửi tác giả * <small className="muted">(thư tự thêm lời chào, tên bài, mã tra cứu; cũng hiện ở trang tra cứu)</small>
                <textarea className="input" rows={7} required maxLength={5000} value={message} onChange={(e) => setMessage(e.target.value)} />
              </label>
              {sub.reviews?.submitted > 0 && <div><button type="button" className="btn ghost sm" onClick={insertReviews}>Chèn nhận xét của phản biện</button></div>}
            </>
          )}
          <div className="row">
            <button className="btn" disabled={busy || !note.trim() || (notify && !message.trim())}>{busy ? 'Đang lưu…' : `Xác nhận: ${ACTION[to]}`}</button>
            <button type="button" className="btn ghost" onClick={() => setTo('')}>Bỏ</button>
          </div>
        </form>
      )}
    </section>
  );
}

const plusDays = (n: number) => { const d = new Date(Date.now() + n * 864e5); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };
const OPEN = ['invited', 'accepted', 'overdue'];
const vnDay = (iso: string) => iso.slice(0, 10).split('-').reverse().join('/');

export function ReviewPanel({ sub, token, can, onChanged, onError, onDone }: Common & { can: Can }) {
  const [rows, setRows] = useState<any[] | null>(null);
  const [form, setForm] = useState<any>(null);
  const [link, setLink] = useState('');
  const [busy, setBusy] = useState(false);
  const canAssign = can('submissions.review');
  const load = useCallback(() => adm(`/submissions/${sub.id}/reviews`, token).then(setRows).catch(onError), [sub.id, token]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { setLink(''); setForm(null); }, [sub.id]);
  useEffect(() => { load(); }, [load, sub.status]);

  const url = `/submissions/${sub.id}/reviews`;
  async function run(fn: () => Promise<any>, text: string) {
    setBusy(true);
    try {
      const r = await fn();
      if (r?.review_url) setLink(window.location.origin + r.review_url);
      onDone(text + mailNote(r?.email_status)); await load(); onChanged();
      return true;
    } catch (e) { onError(e); return false; } finally { setBusy(false); }
  }
  async function assign(e: React.FormEvent) {
    e.preventDefault();
    if (await run(() => adm(url, token, { method: 'POST', body: JSON.stringify(form) }), `Đã phân công ${form.reviewer_name}.`)) setForm(null);
  }
  const act = (r: any, path: string, text: string, body?: object) => run(() => adm(`${url}/${r.id}/${path}`, token, { method: 'POST', body: body ? JSON.stringify(body) : undefined }), text);
  const assignable = ['new', 'reviewing', 'in_review'].includes(sub.status);
  if (!rows || (!rows.length && !(canAssign && assignable))) return null;

  return (
    <section className="wf">
      <div className="wf-h"><h3>Phản biện</h3>{canAssign && assignable && !form && <button type="button" className="btn ghost sm" onClick={() => setForm({ reviewer_name: '', reviewer_email: '', due_date: plusDays(14), send_email: true })}>+ Mời phản biện</button>}</div>
      {form && (
        <form onSubmit={assign} className="wf-form wf-grid">
          <label>Họ tên phản biện viên *<input className="input" required minLength={2} maxLength={200} value={form.reviewer_name} onChange={(e) => setForm({ ...form, reviewer_name: e.target.value })} /></label>
          <label>Email *<input className="input" type="email" required value={form.reviewer_email} onChange={(e) => setForm({ ...form, reviewer_email: e.target.value })} /></label>
          <label>Hạn gửi đánh giá *<input className="input" type="date" required min={plusDays(0)} value={form.due_date} onChange={(e) => setForm({ ...form, due_date: e.target.value })} /></label>
          <label className="wf-chk"><input type="checkbox" checked={form.send_email} onChange={(e) => setForm({ ...form, send_email: e.target.checked })} /> Gửi thư mời kèm liên kết</label>
          <p className="muted wf-full">Phản biện viên không cần tài khoản và không thấy tên, email tác giả. Kiểm tra để bản thảo không ghi tên tác giả bên trong. Hệ thống tự nhắc khi còn 3 ngày và khi quá hạn.</p>
          <div className="row wf-full"><button className="btn" disabled={busy}>Mời phản biện</button><button type="button" className="btn ghost" onClick={() => setForm(null)}>Bỏ</button></div>
        </form>
      )}
      {link && (
        <div className="wf-link">
          <label>Liên kết phản biện (chỉ hiện một lần, dùng khi cần gửi tay)<input className="input mono" readOnly value={link} onFocus={(e) => e.target.select()} /></label>
          <button type="button" className="btn ghost sm" onClick={() => navigator.clipboard?.writeText(link).then(() => onDone('Đã sao chép liên kết.')).catch(() => {})}>Sao chép</button>
        </div>
      )}
      {!rows.length && !form && <p className="muted">Chưa mời ai phản biện.</p>}
      {rows.map((r) => (
        <article key={r.id} className="wf-rv">
          <div className="wf-h">
            <div><b>{r.reviewer_name}</b> <span className="muted">{r.reviewer_email}</span></div>
            <span className={`wf-st ${r.status}`}>{r.status_label}</span>
          </div>
          <p className="muted">Hạn {vnDay(r.due_date)}{r.reminder_count > 0 && ` · đã nhắc ${r.reminder_count} lần`}{r.submitted_at && ` · nộp ${fmtDT(r.submitted_at)}`}</p>
          {r.status === 'submitted' && (
            <div className="wf-ans">
              <p>Khuyến nghị: <b>{r.recommendation_label}</b></p>
              <p><b>Nhận xét gửi tác giả</b><br />{r.form_data.comments_author}</p>
              {r.form_data.comments_editor && <p><b>Nhận xét riêng cho ban biên tập</b><br />{r.form_data.comments_editor}</p>}
            </div>
          )}
          {canAssign && OPEN.includes(r.status) && (
            <div className="row">
              <button type="button" className="btn ghost sm" disabled={busy} onClick={() => act(r, 'remind', `Đã nhắc ${r.reviewer_name}.`)}>Nhắc hạn</button>
              <button type="button" className="btn ghost sm" disabled={busy} onClick={() => confirm('Gửi lại thư mời với liên kết mới? Liên kết cũ sẽ hết hiệu lực.') && act(r, 'link', 'Đã tạo liên kết mới.', { send_email: true })}>Gửi lại thư mời</button>
              <button type="button" className="btn danger sm" disabled={busy} onClick={() => confirm(`Hủy lời mời ${r.reviewer_name}? Liên kết phản biện sẽ hết hiệu lực.`) && act(r, 'cancel', 'Đã hủy lời mời.')}>Hủy lời mời</button>
            </div>
          )}
        </article>
      ))}
    </section>
  );
}

export function TocPanel({ sub, token, canDecide, onChanged, onError, onDone }: Common & { canDecide: boolean }) {
  const [issues, setIssues] = useState<any[] | null>(null);
  const [fields, setFields] = useState<any[]>([]);
  const [f, setF] = useState({ issue_id: '', field_id: '', page_label: '' });
  const [busy, setBusy] = useState(false);
  const active = canDecide && sub.status === 'accepted' && !sub.toc_entry;
  useEffect(() => {
    if (!active) return;
    setF({ issue_id: '', field_id: '', page_label: '' });
    Promise.all([adm('/issues?published=false', token), adm('/fields', token)]).then(([i, fl]) => { setIssues(i); setFields(fl); }).catch(onError);
  }, [active, sub.id]); // eslint-disable-line react-hooks/exhaustive-deps
  if (sub.toc_entry) {
    const e = sub.toc_entry;
    return (
      <section className="wf"><h3>Mục lục</h3>
        <p>Đã đưa vào <b>{e.issue_label}</b>{e.page_label && `, ${e.page_label}`}. {e.issue_published ? <a href={`/articles/${e.slug}`} target="_blank" rel="noreferrer">Xem trên trang</a> : <span className="muted">Số này chưa công bố. Nhập số trang, toàn văn ở Số đặc san › Mục lục.</span>}</p>
      </section>
    );
  }
  if (!active) return null;
  async function submit(e: React.FormEvent) {
    e.preventDefault(); setBusy(true);
    try {
      const r = await adm(`/submissions/${sub.id}/toc-entry`, token, { method: 'POST', body: JSON.stringify({ issue_id: Number(f.issue_id), field_id: f.field_id ? Number(f.field_id) : null, page_label: f.page_label }) });
      onChanged(r); onDone(`Đã đưa vào mục lục ${r.toc_entry.issue_label}.`);
    } catch (e) { onError(e); }
    setBusy(false);
  }
  return (
    <section className="wf"><h3>Đưa vào mục lục</h3>
      {!issues ? <p className="muted">Đang tải…</p> : !issues.length ? <p className="muted">Chưa có số nào đang soạn. Hãy tạo số mới (chưa công bố) ở mục Số đặc san trước.</p> : (
        <form onSubmit={submit} className="wf-form wf-grid">
          <label>Số đặc san (chưa công bố) *
            <select className="input" required value={f.issue_id} onChange={(e) => setF({ ...f, issue_id: e.target.value })}>
              <option value="">— Hãy chọn —</option>{issues.map((i) => <option key={i.id} value={i.id}>{i.label}</option>)}
            </select>
          </label>
          <label>Chuyên mục
            <select className="input" value={f.field_id} onChange={(e) => setF({ ...f, field_id: e.target.value })}>
              <option value="">Theo đề xuất của tác giả{sub.field_name ? ` (${sub.field_name})` : ''}</option>{fields.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}
            </select>
          </label>
          <label>Trang in<input className="input" maxLength={40} placeholder="VD: tr. 13" value={f.page_label} onChange={(e) => setF({ ...f, page_label: e.target.value })} /></label>
          <div className="row wf-full"><button className="btn" disabled={busy}>Đưa vào mục lục</button></div>
        </form>
      )}
    </section>
  );
}

export function HistoryPanel({ sub, token, version, onError }: { sub: any; token: string; version: number; onError: (e: any) => void }) {
  const [rows, setRows] = useState<any[]>([]);
  useEffect(() => { adm(`/submissions/${sub.id}/history`, token).then(setRows).catch(onError); }, [sub.id, version]); // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <section className="wf"><h3>Lịch sử</h3>
      <ol className="wf-hist">
        {[...rows].reverse().map((h) => (
          <li key={h.id}>
            <div>{h.from_status !== h.to_status && h.from_status ? <b>{h.from_label} → {h.to_label}</b> : <b>{h.from_status ? h.to_label : 'Mới nhận'}</b>} <span className="muted">{fmtDT(h.changed_at)}{h.changed_by_name && ` · ${h.changed_by_name}`}</span></div>
            <p>{h.note}</p>
          </li>
        ))}
      </ol>
    </section>
  );
}
