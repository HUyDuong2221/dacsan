'use client';
import { useCallback, useEffect, useState } from 'react';
import Footer from '@/components/site/Footer';
import { get } from '@/lib/api';
import { adm } from './ResourceManager';
import Scaled from './Scaled';
import './site-info.css';

// `fallback`: chữ website đang tự hiện khi cấu hình chưa có (khớp components/site/Footer.tsx), để form giống website.
type Field = { key: string; label: string; help: string; placeholder: string; rows?: number; fallback?: string; wide?: boolean; legacy?: boolean };

const SECTIONS: { title: string; fields: Field[] }[] = [
  { title: 'Cơ quan', fields: [
    { key: 'org_name', label: 'Tên cơ quan chủ quản', help: 'Hiện ở chân trang và trong email hệ thống gửi đi.', placeholder: 'Ví dụ: Liên hiệp các Hội Khoa học và Kỹ thuật thành phố Đà Nẵng',
      fallback: 'Liên hiệp các Hội Khoa học và Kỹ thuật thành phố Đà Nẵng' },
    { key: 'issn', label: 'Mã số ISSN', help: 'Hiện ở đầu trang và chân trang.', placeholder: 'Ví dụ: 2734-9098' },
  ] },
  { title: 'Người phụ trách', fields: [
    { key: 'publisher', label: 'Chịu trách nhiệm xuất bản', help: 'Mỗi người viết trên một dòng.', placeholder: 'Ví dụ: Nguyễn Văn A', rows: 3, fallback: 'VÕ CÔNG TRÍ' },
    { key: 'editors', label: 'Biên tập', help: 'Mỗi người viết trên một dòng.', placeholder: 'Ví dụ: Trần Thị B', rows: 3, fallback: 'MAI ĐỨC LỘC – LÊ MINH HÙNG' },
  ] },
  { title: 'Liên hệ', fields: [
    { key: 'address', label: 'Địa chỉ', help: 'Để trống thì không hiện dòng này.', placeholder: 'Số nhà, đường, phường, thành phố', wide: true },
    { key: 'phone', label: 'Điện thoại', help: 'Để trống thì không hiện dòng này.', placeholder: 'Ví dụ: 0236 …' },
    { key: 'email', label: 'Email', help: 'Để trống thì không hiện dòng này.', placeholder: 'Ví dụ: toasoan@…' },
    { key: 'contact', label: 'Liên hệ (ô cũ)', help: 'Chỉ dùng khi cả ba ô trên để trống. Xóa nội dung ô này sau khi đã nhập ba ô trên.', placeholder: '', rows: 4, wide: true, legacy: true },
  ] },
  { title: 'Giấy phép và bản quyền', fields: [
    { key: 'license_no', label: 'Số giấy phép xuất bản', help: 'Hiện ở chân trang, cột Giấy phép.', placeholder: 'Ví dụ: 12/GP-…' },
    { key: 'license_authority', label: 'Cơ quan cấp', help: 'Để trống thì không nhắc tới.', placeholder: 'Ví dụ: Bộ …' },
    { key: 'license_date', label: 'Ngày cấp', help: 'Để trống thì không nhắc tới.', placeholder: 'Ví dụ: 01/01/2023' },
    { key: 'license', label: 'Giấy phép (ô cũ)', help: 'Chỉ dùng khi ba ô giấy phép ở trên để trống.', placeholder: '', rows: 3, legacy: true },
    { key: 'copyright', label: 'Ghi chú bản quyền', help: 'Hiện ở dòng cuối cùng của trang.', placeholder: 'Ví dụ: Nội dung theo giấy phép CC BY-NC 4.0', rows: 3 },
  ] },
  { title: 'Trang chủ', fields: [
    { key: 'hero_intro', label: 'Lời giới thiệu số mới nhất', help: 'Hiện ở khối Tiêu điểm trang chủ, chỉ khi bạn chưa chọn mục nào ở trang Tiêu điểm.', placeholder: 'Một, hai câu giới thiệu', rows: 3, wide: true },
  ] },
];
const FIELDS = SECTIONS.flatMap((s) => s.fields);

/** "Thông tin website": sửa các chữ ở đầu trang, chân trang bằng form thường (lưu vào các dòng cấu hình Setting). */
export default function SiteInfo({ token, onAuthError }: { token: string; onAuthError: () => void }) {
  const [rows, setRows] = useState<any[] | null>(null);
  const [saved, setSaved] = useState<Record<string, string>>({});
  const [values, setValues] = useState<Record<string, string>>({});
  const [pages, setPages] = useState<{ slug: string; title: string }[]>([]);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  const [msg, setMsg] = useState('');
  const [narrow, setNarrow] = useState(false);

  const fail = useCallback((e: any) => (e.status === 401 ? onAuthError() : setErr(e.message || 'Có lỗi xảy ra')), [onAuthError]);
  // keep: giữ lại phần đang nhập khi tải lại sau lỗi lưu, để người dùng không mất chữ đã gõ
  const load = useCallback(async (keep = false) => {
    try {
      const list: any[] = await adm('/settings', token);
      const map: Record<string, string> = Object.fromEntries(list.map((r) => [r.key, r.value ?? '']));
      const now = Object.fromEntries(FIELDS.map((f) => [f.key, map[f.key] ?? f.fallback ?? '']));
      setRows(list); setSaved(now);
      if (!keep) setValues(now);
    } catch (e) { fail(e); }
  }, [token, fail]);
  useEffect(() => { load(); }, [load]);
  useEffect(() => { get('/pages').then((p: any) => setPages(p)).catch(() => {}); }, []);
  useEffect(() => { setNarrow(window.matchMedia('(max-width:720px)').matches); }, []);

  const changed = FIELDS.filter((f) => (values[f.key] ?? '') !== (saved[f.key] ?? ''));
  const dirty = changed.length > 0;
  useEffect(() => {
    if (!dirty) return;
    const warn = (e: BeforeUnloadEvent) => { e.preventDefault(); e.returnValue = ''; };
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, [dirty]);

  function set(key: string, value: string) {
    setValues((v) => ({ ...v, [key]: value })); setMsg('');
  }

  async function save(e: React.FormEvent) {
    e.preventDefault();
    if (!rows || !dirty) return;
    setBusy(true); setErr(''); setMsg('');
    try {
      for (const f of changed) {
        const value = values[f.key].trim();
        const row = rows.find((r) => r.key === f.key);
        if (row) await adm(`/settings/${row.id}`, token, { method: 'PUT', body: JSON.stringify({ value }) });
        else await adm('/settings', token, { method: 'POST', body: JSON.stringify({ key: f.key, value }) });
      }
      await load();
      setMsg('Đã lưu. Website hiện thông tin mới khi tải lại trang.');
    } catch (e) { fail(e); await load(true); }
    setBusy(false);
  }

  if (!rows) return err ? <div className="err" role="alert">{err}</div> : <p className="muted">Đang tải…</p>;
  const site = { ...Object.fromEntries(rows.map((r) => [r.key, r.value])), ...values };

  return (
    <form className="si" onSubmit={save}>
      <p className="si-intro">Sửa chữ trong các ô bên dưới rồi bấm <b>Lưu thay đổi</b>. Khung xem trước ở cuối trang đổi ngay khi bạn gõ. Ô để trống thì phần đó không hiện trên website.</p>

      {SECTIONS.map((s) => (
        <section key={s.title} className="si-card">
          <h2>{s.title}</h2>
          <div className="si-fields">
            {s.fields.filter((f) => !f.legacy || saved[f.key]).map((f) => {
              const v = values[f.key] ?? '';
              const isChanged = v !== (saved[f.key] ?? '');
              const common = { id: `si-${f.key}`, className: 'input', value: v, placeholder: f.placeholder, 'aria-describedby': `si-${f.key}-help` };
              return (
                <div key={f.key} className={'si-field' + (f.wide ? ' wide' : '') + (isChanged ? ' changed' : '')}>
                  <label htmlFor={`si-${f.key}`}>{f.label}{isChanged && <em>Chưa lưu</em>}</label>
                  <small id={`si-${f.key}-help`}>{f.help}{f.key === 'org_name' && ' Để trống thì dùng tên mặc định.'}</small>
                  {f.rows
                    ? <textarea {...common} rows={f.rows} onChange={(e) => set(f.key, e.target.value)} />
                    : <input {...common} onChange={(e) => set(f.key, e.target.value)} />}
                  {/\[[^\]]*\]/.test(v) && <span className="si-todo">Còn chỗ trong ngoặc vuông […] chưa điền. Hãy thay bằng thông tin thật.</span>}
                </div>
              );
            })}
          </div>
        </section>
      ))}

      <section className="si-card">
        <h2>Xem trước chân trang</h2>
        <div className="si-preview">
          <Scaled width={narrow ? 560 : 1280}><Footer site={site} pages={pages} /></Scaled>
        </div>
      </section>

      <div className="si-foot">
        {err && <div className="err" role="alert">{err}</div>}
        {msg && <div className="ok" role="status">{msg}</div>}
        <div className="si-bar">
          <button className="btn" disabled={busy || !dirty}>{busy ? 'Đang lưu…' : 'Lưu thay đổi'}</button>
          <button type="button" className="btn ghost" disabled={busy || !dirty} onClick={() => { setValues(saved); setErr(''); }}>Hoàn tác</button>
          <span aria-live="polite">{dirty ? `Có ${changed.length} ô đã sửa, chưa lưu` : 'Chưa có thay đổi'}</span>
        </div>
      </div>
    </form>
  );
}
