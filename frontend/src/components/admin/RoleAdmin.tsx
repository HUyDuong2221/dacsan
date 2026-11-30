'use client';
import { useCallback, useEffect, useState } from 'react';
import { adm } from './ResourceManager';
import './role-admin.css';

type Role = {
  id: number; code: string; name: string; description: string; permissions: string[]; user_count: number;
  is_admin: boolean; is_system: boolean; editable: boolean; deletable: boolean;
};
type Perm = { key: string; label: string; hint: string; requires: string[]; sensitive: boolean; grantable: boolean };
type Group = { title: string; items: Perm[] };
type Draft = { id?: number; name: string; description: string; permissions: string[]; readonly: boolean };

/** Quản lý vai trò: danh sách vai trò, và trang thêm/sửa với mọi chức năng của hệ thống (danh mục lấy từ máy chủ). */
export default function RoleAdmin({ token, onAuthError }: { token: string; onAuthError: () => void }) {
  const [roles, setRoles] = useState<Role[] | null>(null);
  const [groups, setGroups] = useState<Group[]>([]);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  const [msg, setMsg] = useState('');
  const draftKey = draft ? draft.id ?? 'new' : null;

  const fail = useCallback((e: any) => (e.status === 401 ? onAuthError() : setErr(e.message)), [onAuthError]);
  const load = useCallback(async () => {
    try {
      const [r, g] = await Promise.all([adm('/roles', token), adm('/roles/permissions', token)]);
      setRoles(r); setGroups(g);
    } catch (e) { fail(e); }
  }, [token, fail]);
  useEffect(() => { load(); }, [load]);
  // trang thêm/sửa thay chỗ danh sách: mở hoặc đóng thì về đầu trang
  useEffect(() => { window.scrollTo({ top: 0 }); }, [draftKey]);

  const all = groups.flatMap((g) => g.items);
  const total = all.length;

  function open(r?: Role) {
    setErr(''); setMsg('');
    setDraft(r ? { id: r.id, name: r.name, description: r.description, permissions: r.permissions, readonly: !r.editable }
      : { name: '', description: '', permissions: [], readonly: false });
  }
  function close() { setErr(''); setDraft(null); }

  // Tích một quyền thì tích luôn quyền bắt buộc đi kèm; bỏ một quyền thì bỏ luôn các quyền phụ thuộc vào nó.
  function setPerms(keys: string[], on: boolean) {
    setDraft((d) => {
      if (!d) return d;
      const have = new Set(d.permissions);
      const todo = [...keys];
      while (todo.length) {
        const k = todo.pop()!;
        if (on ? have.has(k) : !have.has(k)) continue;
        if (on) { have.add(k); todo.push(...(all.find((p) => p.key === k)?.requires || [])); }
        else { have.delete(k); todo.push(...all.filter((p) => p.requires.includes(k)).map((p) => p.key)); }
      }
      return { ...d, permissions: all.map((p) => p.key).filter((k) => have.has(k)) };
    });
  }

  async function save(e: React.FormEvent) {
    e.preventDefault();
    if (!draft || draft.readonly) return;
    setErr(''); setMsg(''); setBusy(true);
    const body = JSON.stringify({ name: draft.name, description: draft.description, permissions: draft.permissions });
    try {
      await adm(draft.id ? `/roles/${draft.id}` : '/roles', token, { method: draft.id ? 'PUT' : 'POST', body });
      setDraft(null); setMsg('Đã lưu vai trò. Quyền mới áp dụng ngay; người đang đăng nhập tải lại trang để thấy menu mới.'); load();
    } catch (e) { fail(e); }
    setBusy(false);
  }

  async function remove(r: Role) {
    if (!confirm(`Xóa vai trò “${r.name}”? Không thể hoàn tác.`)) return;
    setErr(''); setMsg('');
    try { await adm(`/roles/${r.id}`, token, { method: 'DELETE' }); setMsg('Đã xóa vai trò'); load(); }
    catch (e) { fail(e); }
  }

  if (!roles) return err ? <div className="err" role="alert">{err}</div> : <p className="muted">Đang tải…</p>;

  if (draft) {
    const chosen = new Set(draft.permissions);
    const grantable = all.filter((p) => p.grantable).map((p) => p.key);
    const sensitive = all.filter((p) => p.sensitive && chosen.has(p.key)).length;
    return (
      <form className="role-ed" onSubmit={save}>
        <div className="role-top">
          <button type="button" className="role-link" onClick={close}>← Danh sách vai trò</button>
          <h2 className="serif">{draft.readonly ? 'Chức năng của vai trò' : draft.id ? 'Sửa vai trò' : 'Thêm vai trò'}</h2>
          {draft.readonly && <p>Bạn chỉ xem được, không sửa được vai trò này.</p>}
        </div>

        <div className="role-card role-info">
          <label>Tên vai trò *
            <input className="input" required minLength={2} maxLength={100} readOnly={draft.readonly} value={draft.name}
              placeholder="Ví dụ: Người duyệt bài" onChange={(e) => setDraft({ ...draft, name: e.target.value })} />
          </label>
          <label>Mô tả
            <input className="input" maxLength={300} readOnly={draft.readonly} value={draft.description}
              placeholder="Vai trò này dành cho ai, làm việc gì" onChange={(e) => setDraft({ ...draft, description: e.target.value })} />
          </label>
        </div>

        <div className="role-card">
          <div className="role-head">
            <div>
              <h3>Chức năng được dùng</h3>
              <p>Chọn những việc người giữ vai trò này được làm. Chức năng đi kèm được tự chọn.</p>
            </div>
            {!draft.readonly && (
              <div className="role-quick">
                <button type="button" className="btn ghost" onClick={() => setPerms(grantable, true)}>Chọn tất cả</button>
                <button type="button" className="btn ghost" onClick={() => setPerms(grantable, false)}>Bỏ chọn hết</button>
              </div>
            )}
          </div>
          {groups.map((g, i) => {
            const keys = g.items.filter((p) => p.grantable).map((p) => p.key);
            const n = g.items.filter((p) => chosen.has(p.key)).length;
            const full = keys.length > 0 && keys.every((k) => chosen.has(k));
            return (
              <div key={g.title} className="role-grp" role="group" aria-labelledby={`role-g${i}`}>
                <div className="role-rail">
                  <h4 id={`role-g${i}`}>{g.title}</h4>
                  <span className={'role-count' + (n ? ' on' : '')}>{n}/{g.items.length} đã chọn</span>
                  {!draft.readonly && keys.length > 0 && (
                    <button type="button" className="role-link" onClick={() => setPerms(keys, !full)}>{full ? 'Bỏ chọn nhóm' : 'Chọn cả nhóm'}</button>
                  )}
                </div>
                <div className="role-tiles">
                  {g.items.map((p) => {
                    const locked = draft.readonly || !p.grantable;
                    return (
                      <label key={p.key} className={'role-tile' + (chosen.has(p.key) ? ' on' : '') + (locked ? ' locked' : '')}>
                        <input type="checkbox" disabled={locked} checked={chosen.has(p.key)} onChange={(e) => setPerms([p.key], e.target.checked)} />
                        <span>
                          <b>{p.label}{p.sensitive && <> <em className="role-warn">Nhạy cảm</em></>}</b>
                          {p.hint && <small>{p.hint}</small>}
                          {!draft.readonly && !p.grantable && <small>Bạn không có chức năng này nên không cấp được.</small>}
                        </span>
                      </label>
                    );
                  })}
                </div>
              </div>
            );
          })}
        </div>

        <div className="role-foot">
          {err && <div className="err" role="alert">{err}</div>}
          <div className="role-bar">
            <div className="role-acts">
              {!draft.readonly && <button className="btn" disabled={busy}>{busy ? 'Đang lưu…' : 'Lưu vai trò'}</button>}
              <button type="button" className="btn ghost" onClick={close}>{draft.readonly ? 'Đóng' : 'Hủy'}</button>
            </div>
            <div className="role-sum">
              <span aria-live="polite">
                Đã chọn <b>{chosen.size}</b> trên {total} chức năng
                {sensitive > 0 && <i> · {sensitive} chức năng nhạy cảm</i>}
              </span>
              <span className="role-meter" aria-hidden="true"><span style={{ width: `${total ? (chosen.size / total) * 100 : 0}%` }} /></span>
            </div>
          </div>
        </div>
      </form>
    );
  }

  return (
    <div className="role">
      <div className="tbar">
        <button type="button" className="btn" onClick={() => open()}>+ Thêm vai trò</button>
        <span className="tbar-count">{roles.length} vai trò</span>
      </div>
      {err && <div className="err" role="alert">{err}</div>}
      {msg && <div className="ok" role="status">{msg}</div>}

      <div className="tbl">
        <table className="t">
          <thead><tr><th>Vai trò</th><th>Chức năng</th><th>Người dùng</th><th className="t-actcell" /></tr></thead>
          <tbody>
            {roles.map((r) => (
              <tr key={r.id}>
                <td>
                  <b>{r.name}</b>{r.is_system && <span className="role-tag">Mặc định</span>}
                  {r.description && <div className="muted">{r.description}</div>}
                </td>
                <td>{r.is_admin ? 'Toàn quyền' : `${r.permissions.length}/${total}`}</td>
                <td>{r.user_count}</td>
                <td className="t-actcell">
                  <div className="t-act">
                    <button type="button" className="btn ghost sm" onClick={() => open(r)}>{r.editable ? 'Sửa' : 'Xem'}</button>
                    {r.editable && !r.is_system && (
                      <button type="button" className="btn danger sm" disabled={!r.deletable} onClick={() => remove(r)}
                        title={r.deletable ? undefined : 'Chuyển người dùng sang vai trò khác trước khi xóa'}>Xóa</button>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
