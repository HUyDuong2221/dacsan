'use client';
import { useState } from 'react';
import { adm } from './ResourceManager';
import { fmtDT } from './datetime';

/** Các bản cũ của một mục. "Đưa vào form" chỉ nạp nội dung cũ vào form đang mở; phải bấm Lưu mới thay bản hiện tại. */
export default function VersionHistory({ resKey, id, token, onLoad, onError }: { resKey: string; id: number; token: string; onLoad: (data: any) => void; onError: (e: any) => void }) {
  const [rows, setRows] = useState<any[] | null>(null);
  const [note, setNote] = useState('');

  async function toggle() {
    if (rows) { setRows(null); return; }
    try { setRows(await adm(`/${resKey}/${id}/versions`, token)); } catch (e) { onError(e); }
  }
  async function use(v: any) {
    try {
      const d = await adm(`/${resKey}/${id}/versions/${v.id}`, token);
      onLoad(d.data);
      setNote(`Đã nạp bản cũ (thay lúc ${fmtDT(v.replaced_at)}) vào form. Kiểm tra rồi bấm Lưu để khôi phục.`);
    } catch (e) { onError(e); }
  }

  return (
    <div className="vh">
      <button type="button" className="btn ghost sm" aria-expanded={!!rows} onClick={toggle}>{rows ? 'Đóng lịch sử phiên bản' : 'Lịch sử phiên bản'}</button>
      {note && <p className="ok" role="status">{note}</p>}
      {rows && !rows.length && <p className="muted">Chưa có bản cũ nào. Mỗi lần lưu thay đổi, bản trước đó được giữ lại ở đây.</p>}
      {rows && rows.length > 0 && (
        <ul>
          {rows.map((v) => (
            <li key={v.id}>
              <span>Bản trước khi <b>{v.replaced_by || 'ai đó'}</b> sửa lúc {fmtDT(v.replaced_at)}{v.title && <em>{v.title}</em>}</span>
              <button type="button" className="btn ghost sm" onClick={() => use(v)}>Đưa vào form</button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
