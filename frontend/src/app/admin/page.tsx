'use client';
import { useEffect, useState } from 'react';
import ResourceManager, { ResourceDef, adm } from '@/components/admin/ResourceManager';
import { Can, GROUPS, ICONS, RESOURCES, SUB_KEYS, SUBMENUS, TAB_PERMS, limitResource } from '@/components/admin/resources';
import RoleAdmin from '@/components/admin/RoleAdmin';
import IssueToc from '@/components/admin/IssueToc';
import SubmissionsManager from '@/components/admin/SubmissionsManager';
import ImageSetting from '@/components/admin/ImageSetting';
import { LOGO_HINT } from '@/components/admin/imageHints';
import AuditLogView from '@/components/admin/AuditLogView';
import NavMenuEditor from '@/components/admin/NavMenuEditor';
import HomeLayoutEditor from '@/components/admin/HomeLayoutEditor';
import BannerAdmin from '@/components/admin/BannerAdmin';
import StatsView from '@/components/admin/StatsView';
import PdfArticleImport from '@/components/admin/PdfArticleImport';
import AuthorSuggest from '@/components/admin/AuthorSuggest';
import OutboxView from '@/components/admin/OutboxView';
import BackupView from '@/components/admin/BackupView';
import AuthScreen from '@/components/admin/AuthScreen';
import IssuePreviewButton from '@/components/admin/IssuePreviewButton';
import SpotlightAdmin from '@/components/admin/SpotlightAdmin';
import SiteInfo from '@/components/admin/SiteInfo';
import UserResetButton from '@/components/admin/UserResetButton';
import TotpResetButton from '@/components/admin/TotpResetButton';
import TwoFactor from '@/components/admin/TwoFactor';
import Sessions from '@/components/admin/Sessions';
import Portal from '@/components/ui/Portal';
import { PASSWORD_HINT } from '@/components/admin/password';
import Dashboard from '@/components/admin/Dashboard';
import { pushTab, readParam } from '@/components/admin/adminUrl';
import { clearDrafts, setDraftOwner } from '@/components/admin/drafts';
import { get } from '@/lib/api';
import useCardTables from '@/components/admin/useCardTables';
import './admin.css';

const SESSION = 'session'; // dấu hiệu đã đăng nhập; token thật nằm trong cookie HttpOnly

export default function Admin() {
  const [token, setToken] = useState<string | null>(null);
  const [ready, setReady] = useState(false);
  const [tab, setTabRaw] = useState(() => readParam('muc') || 'dashboard'); // địa chỉ /admin?muc=..., 'password' = Tài khoản của tôi
  const setTab = (k: string, extra?: Record<string, string>) => { pushTab(k, extra); setTabRaw(k); };
  useEffect(() => {
    const onPop = () => setTabRaw(readParam('muc') || 'dashboard');
    window.addEventListener('popstate', onPop);
    return () => window.removeEventListener('popstate', onPop);
  }, []);
  const [menuOpen, setMenuOpen] = useState<Record<string, boolean>>({});
  const [me, setMe] = useState<Me | null>(null);
  const [q, setQ] = useState('');
  const [newSubs, setNewSubs] = useState(0); // số bài gửi "Mới nhận", hiện cạnh mục Bài gửi
  const [pendingUsers, setPendingUsers] = useState(0); // tài khoản tự đăng ký chờ duyệt, cạnh mục Người dùng
  // Phiên hết hạn giữa chừng (lâu không thao tác, bị đăng xuất từ thiết bị khác): hiện ô đăng nhập lại đè lên trang,
  // KHÔNG gỡ trang đang mở, để bài đang soạn dở không mất. Nút "Đăng xuất" mới về màn hình đăng nhập.
  const [expired, setExpired] = useState(false);
  const sessionLost = () => setExpired(true);

  useEffect(() => {
    try { localStorage.removeItem('dacsan_token'); } catch {} // token cũ trong localStorage (trước khi chuyển sang cookie HttpOnly)
    // khôi phục phiên từ cookie HttpOnly: JS không đọc được token, chỉ hỏi máy chủ xem còn đăng nhập không
    adm('/auth/me', '').then(() => setToken(SESSION)).catch(() => {}).finally(() => setReady(true));
  }, []);

  useEffect(() => {
    if (!token) { setMe(null); return; }
    adm('/auth/me', token).then(setMe).catch(() => logout());
  }, [token]); // eslint-disable-line react-hooks/exhaustive-deps

  // Đếm bài gửi mới (cần quyền xem bài gửi); tải lại khi đổi mục
  // để số giảm ngay sau khi xử lý bài trong mục Bài gửi.
  useEffect(() => {
    if (!token || !me?.permissions.includes('submissions.view')) return;
    adm('/submissions/count?status=new', token).then((d) => setNewSubs(d.count || 0)).catch(() => {});
  }, [token, me, tab]);

  useEffect(() => {
    if (!token || !me?.permissions.includes('users.manage')) return;
    adm('/users', token).then((us: any[]) => setPendingUsers(us.filter((u) => u.pending).length)).catch(() => {});
  }, [token, me, tab]);

  // Logo ở đầu menu trái: cùng ảnh với website (logo tải lên ở Giao diện › Logo, nếu không có thì mặc định).
  const [logo, setLogo] = useState('/logo.png');
  useEffect(() => { get('/site').then((s: any) => setLogo(s.logo_url || '/logo.png')).catch(() => {}); }, [tab]);

  // Điện thoại: menu trái là ngăn kéo, mở bằng nút ở thanh trên cùng.
  const [navOpen, setNavOpen] = useState(false);
  const go = (k: string, extra?: Record<string, string>) => { setTab(k, extra); setNavOpen(false); window.scrollTo({ top: 0 }); };
  useEffect(() => {
    if (!navOpen) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') setNavOpen(false); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [navOpen]);
  useCardTables();

  // Máy chủ chỉ thấy request, không thấy gõ phím: khi người dùng còn thao tác (đang gõ bài chưa lưu...) thì định kỳ
  // gọi /auth/me để phiên không hết hạn. Rời máy lâu hơn idle_minutes thì phiên hết hạn như bình thường.
  const idleMin = me?.idle_minutes || 60;
  useEffect(() => {
    if (!token || !me || expired) return;
    let last = Date.now();
    const mark = () => { last = Date.now(); };
    const evs = ['keydown', 'pointerdown', 'wheel', 'touchstart'];
    evs.forEach((e) => window.addEventListener(e, mark, { capture: true, passive: true }));
    const every = Math.max(60, Math.min(300, (idleMin * 60) / 3)) * 1000;
    const t = window.setInterval(() => {
      if (Date.now() - last < every) adm('/auth/me', '')
        .then((m: Me) => { if (m.totp_required && !m.totp_enabled) setMe(m); }) // vừa được cấp quyền nhạy cảm
        .catch((e) => { if (e.status === 401) setExpired(true); });
    }, every);
    return () => { evs.forEach((e) => window.removeEventListener(e, mark, { capture: true })); window.clearInterval(t); };
  }, [token, me?.email, idleMin, expired]); // eslint-disable-line react-hooks/exhaustive-deps

  async function relogged() {
    try {
      const m = await adm('/auth/me', '');
      if (m.email !== me?.email) return window.location.reload(); // người khác đăng nhập: tải lại toàn bộ trang
      setMe(m); setExpired(false);
    } catch { window.location.reload(); }
  }

  function logout() {
    adm('/auth/logout', '', { method: 'POST' }).catch(() => {}); // thu hồi phiên ở máy chủ và xóa cookie
    clearDrafts();
    setToken(null); setMe(null); setExpired(false);
  }


  setDraftOwner(token && me ? me.email : '');
  if (!ready) return null;
  if (!token)
    return (
      <AuthScreen onLogin={() => setToken(SESSION)} />
    );

  if (!me) return <div className="wrap page"><p className="muted">Đang tải…</p></div>;

  // Tài khoản có quyền nhạy cảm chưa bật 2FA: máy chủ chặn mọi chức năng (403 totp_required), chỉ còn bước cài 2FA.
  if (me.totp_required && !me.totp_enabled)
    return <TotpGate me={me} token={token} onDone={() => adm('/auth/me', '').then(setMe).catch(() => logout())} onLogout={logout} />;

  const can: Can = (...p) => p.some((x) => me.permissions.includes(x));
  const tabs = RESOURCES.filter((r) => can(...(TAB_PERMS[r.key] || [])));
  const views = tabs.filter((r) => !SUBMENUS[r.key]); // mục có trang riêng (mục cha chỉ để mở menu con)
  // vai trò chưa được cấp chức năng nào: chỉ còn trang tài khoản
  const cur: ResourceDef = tab === 'password' || !views.length ? { key: 'password', title: 'Tài khoản của tôi', fields: [] } : views.find((r) => r.key === tab) || views[0];
  // thiếu quyền thì bớt nút thêm/sửa/xóa và khóa ô Công bố (ví dụ chỉ có quyền mục lục: xem danh sách số, vào "Mục lục")
  const res = limitResource(cur, can);

  // Nhóm và mục cha của mục đang mở (cho thanh đường dẫn)
  const parentKey = Object.keys(SUBMENUS).find((k) => SUBMENUS[k].includes(cur.key));
  const parent = parentKey ? RESOURCES.find((r) => r.key === parentKey) : undefined;
  const group = GROUPS.find((g) => g.keys.includes(parentKey || cur.key));
  // Lọc menu theo ô "Tìm mục quản trị" (không phân biệt dấu, hoa/thường)
  const needle = fold(q.trim());
  const match = (r: ResourceDef) => !needle || fold(r.title).includes(needle);
  const subsOf = (key: string) => (SUBMENUS[key] || []).map((k) => tabs.find((t) => t.key === k)).filter(Boolean) as ResourceDef[];
  const who = me.full_name || me.email;
  // Số đếm cạnh mục menu; mục cha "Người dùng" mang số của mục con khi đang đóng
  const countOf = (key: string) => (key === 'submissions' ? newSubs : key === 'users' || key === 'people' ? pendingUsers : 0);
  const countText = (key: string) => (key === 'submissions' ? 'bài gửi mới nhận' : 'tài khoản chờ duyệt');
  const badge = (key: string) => {
    const n = countOf(key);
    return n > 0 ? <span className="cnt warn" aria-hidden="true" title={`${n} ${countText(key)}`}>{n > 99 ? '99+' : n}</span> : null;
  };
  const countLabel = (r: ResourceDef) => (countOf(r.key) ? `${r.title}, ${countOf(r.key)} ${countText(r.key)}` : undefined);

  return (
    <div className="wrap page adm-root adm-app">
      {expired && (
        <Portal>
          <div className="adm-relogin" role="dialog" aria-modal="true" aria-label="Đăng nhập lại">
            <div className="adm-relogin-card">
              <AuthScreen initialEmail={me.email} onLogin={relogged}
                notice="Phiên đăng nhập đã hết hạn. Đăng nhập lại để tiếp tục, nội dung đang soạn trên trang vẫn được giữ nguyên." />
            </div>
          </div>
        </Portal>
      )}
      <div className="adm-top">
        <button type="button" className="adm-burger" aria-label="Mở menu quản trị" aria-expanded={navOpen} onClick={() => setNavOpen(true)}>
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16" /></svg>
          {newSubs + pendingUsers > 0 && <i aria-hidden="true" />}
        </button>
        <b>{cur.title}</b>
        <button type="button" className="adm-top-av" aria-label="Tài khoản của tôi" onClick={() => { setTab('password'); window.scrollTo({ top: 0 }); }}>{initials(who)}</button>
      </div>
      <div className="adm-shell">
        {navOpen && <div className="adm-scrim" onClick={() => setNavOpen(false)} />}
        <aside className={'adm-side' + (navOpen ? ' open' : '')} aria-label="Menu quản trị">
          <button type="button" className="adm-close" aria-label="Đóng menu" onClick={() => setNavOpen(false)}>✕</button>
          <a href="/" className="adm-logo" aria-label="Về trang chủ">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={logo} alt="Đặc san Khoa học & Phát triển thành phố Đà Nẵng" />
          </a>
          <label className="adm-search">
            <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7" /><path d="M20 20l-4-4" /></svg>
            <input type="search" aria-label="Tìm mục quản trị" placeholder="Tìm mục quản trị…" value={q} onChange={(e) => setQ(e.target.value)} />
          </label>
          <nav className="adm-nav" aria-label="Các nhóm quản trị">
            {GROUPS.map((g) => {
              const items = tabs
                .filter((r) => g.keys.includes(r.key) && !SUB_KEYS.includes(r.key))
                .filter((r) => match(r) || subsOf(r.key).some(match));
              if (!items.length) return null;
              return (
                <div className="adm-grp" key={g.title}>
                  <h4>{g.title}</h4>
                  {items.map((r) => {
                    const subs = subsOf(r.key);
                    if (!subs.length)
                      return (
                        <button key={r.key} type="button" className={'adm-item' + (cur.key === r.key ? ' on' : '')} aria-current={cur.key === r.key ? 'page' : undefined} onClick={() => go(r.key)}
                          aria-label={countLabel(r)}>
                          <svg viewBox="0 0 24 24" aria-hidden="true"><path d={ICONS[r.key]} /></svg><span className="lbl">{r.title}</span>
                          {badge(r.key)}
                        </button>
                      );
                    const active = subs.some((x) => x.key === cur.key);
                    const open = needle ? true : menuOpen[r.key] ?? active;
                    return (
                      <div key={r.key} className="adm-drop">
                        <button type="button" className={'adm-item adm-parent' + (active ? ' in' : '')} aria-expanded={open} aria-controls={`adm-sub-${r.key}`}
                          onClick={() => { setMenuOpen({ ...menuOpen, [r.key]: !open }); if (!active && !open) setTab(subs[0].key); }}
                          aria-label={open ? undefined : countLabel(r)}>
                          <svg viewBox="0 0 24 24" aria-hidden="true"><path d={ICONS[r.key]} /></svg><span className="lbl">{r.title}</span>
                          {!open && badge(r.key)}
                          <svg className="adm-caret" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 9l6 6 6-6" /></svg>
                        </button>
                        {open && (
                          <div className="adm-sub" id={`adm-sub-${r.key}`}>
                            {subs.map((x) => (
                              <button key={x.key} type="button" className={'adm-subitem' + (cur.key === x.key ? ' on' : '')} aria-current={cur.key === x.key ? 'page' : undefined} onClick={() => go(x.key)} aria-label={countLabel(x)}><span className="lbl">{x.title}</span>{badge(x.key)}</button>
                            ))}
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              );
            })}
            {needle && !tabs.some(match) && <p className="adm-nomatch">Không có mục nào khớp.</p>}
          </nav>
          <div className="adm-acts">
            <div className="adm-user">
              <span className="adm-avatar" aria-hidden="true">{initials(who)}</span>
              <div><b>{who}</b><span>{me.role_name}</span></div>
            </div>
            <div className="adm-row2">
              <button type="button" className={'adm-gbtn' + (cur.key === 'password' ? ' on' : '')} aria-current={cur.key === 'password' ? 'page' : undefined} onClick={() => { setTab('password'); setNavOpen(false); window.scrollTo({ top: 0 }); }}>Tài khoản</button>
              <button type="button" className="adm-gbtn" onClick={logout}>Đăng xuất</button>
            </div>
          </div>
        </aside>
        <main className="adm-main">
          <nav className="adm-crumb" aria-label="Đường dẫn">
            <span>Quản trị</span>
            {group && <><span aria-hidden="true">›</span><span>{group.title}</span></>}
            {parent && <><span aria-hidden="true">›</span><span>{parent.title}</span></>}
            <span aria-hidden="true">›</span><b aria-current="page">{cur.title}</b>
          </nav>
          <div className="adm-head" key={cur.key}><h1 className="serif">{cur.title}</h1></div>
          {me.weak_password && (
            <div className="adm-weakpw" role="status">
              <span>Mật khẩu của bạn chưa đạt chính sách mật khẩu hiện hành. Hãy đổi mật khẩu mới: {PASSWORD_HINT.charAt(0).toLowerCase() + PASSWORD_HINT.slice(1)}</span>
              {cur.key !== 'password' && <button type="button" className="btn sm" onClick={() => { setTab('password'); window.scrollTo({ top: 0 }); }}>Đổi mật khẩu</button>}
            </div>
          )}
          <div className="adm-body" key={'b-' + cur.key}>
            {cur.key === 'users' && (
              <p className="muted" style={{ marginTop: 0, lineHeight: 1.7 }}>
                Mỗi người dùng giữ một vai trò; vai trò quyết định các chức năng được dùng.
                {can('roles.manage') && <> Xem và thiết lập tại <button type="button" className="role-link" onClick={() => go('roles')}>Quản lý vai trò</button>.</>}
              </p>
            )}
            {!tabs.length && <p className="muted" style={{ marginTop: 0 }}>Vai trò của bạn chưa được cấp chức năng nào. Hãy liên hệ quản trị viên.</p>}
            {cur.key === 'password' ? (
              <AccountPage me={me} token={token} onSaved={(p) => setMe({ ...me, ...p })} onAuthError={sessionLost} />
            ) : cur.key === 'dashboard' ? (
              <Dashboard token={token} go={go} onAuthError={sessionLost} />
            ) : cur.key === 'roles' ? (
              <RoleAdmin token={token} onAuthError={sessionLost} />
            ) : cur.key === 'spotlights' ? (
              <SpotlightAdmin token={token} onAuthError={sessionLost} />
            ) : cur.key === 'settings' ? (
              <SiteInfo token={token} onAuthError={sessionLost} />
            ) : cur.key === 'logo' ? (
              <ImageSetting token={token} onAuthError={sessionLost} settingKey="logo_url" kind="logo"
                label="Logo đặc san"
                hint={LOGO_HINT}
                doneText="Đã lưu. Logo mới sẽ hiện trên website." resetLabel="Dùng logo mặc định" />
            ) : cur.key === 'banner' ? (
              <BannerAdmin token={token} onAuthError={sessionLost} />
            ) : cur.key === 'menu' ? (
              <NavMenuEditor token={token} onAuthError={sessionLost} />
            ) : cur.key === 'home' ? (
              <HomeLayoutEditor token={token} onAuthError={sessionLost} />
            ) : cur.key === 'backups' ? (
              <BackupView token={token} onAuthError={sessionLost} />
            ) : cur.key === 'outbox' ? (
              <OutboxView token={token} can={can} onAuthError={sessionLost} />
            ) : cur.key === 'stats' ? (
              <StatsView token={token} onAuthError={sessionLost} />
            ) : cur.key === 'audit' ? (
              <AuditLogView token={token} onAuthError={sessionLost} />
            ) : cur.key === 'submissions' ? (
              <SubmissionsManager token={token} can={can} onAuthError={sessionLost} />
            ) : (
              <ResourceManager
                key={cur.key} res={res} token={token} onAuthError={sessionLost}
                rowExtra={cur.key === 'issues' ? (row) => (
                  <>
                    {can('toc.edit') && <IssueToc issue={row} token={token} can={can} onAuthError={sessionLost} />}
                    <IssuePreviewButton issue={row} token={token} onAuthError={sessionLost} />
                  </>
                ) : cur.key === 'users' ? (row) => (
                  <>
                    <UserResetButton user={row} token={token} onAuthError={sessionLost} />
                    <TotpResetButton user={row} token={token} onAuthError={sessionLost} />
                  </>
                ) : cur.key === 'posts' ? (row) => (
                  row.published ? <a className="btn ghost sm" href={`/bai-viet/${row.slug}`} target="_blank" rel="noreferrer">Xem bài</a> : null
                ) : undefined}
                top={cur.key === 'authors' ? (openNew, version) => <AuthorSuggest token={token} version={version} onPick={openNew} onAuthError={sessionLost} /> : undefined}
                formExtra={cur.key === 'posts' ? (edit, setEdit, remountEditor) => (
                  <PdfArticleImport token={token} edit={edit} setEdit={setEdit} remountEditor={remountEditor} onAuthError={sessionLost} />
                ) : undefined}
              />
            )}
          </div>
        </main>
      </div>
    </div>
  );
}

// Bỏ dấu tiếng Việt + chữ thường, để gõ "giao dien" cũng ra "Giao diện".
function fold(s: string) {
  return s.normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[đĐ]/g, 'd').toLowerCase();
}

// Chữ viết tắt cho ô avatar: chữ đầu của hai từ cuối trong họ tên, hoặc 2 ký tự đầu của email.
function initials(name: string) {
  const w = name.includes('@') ? [name] : name.trim().split(/\s+/);
  const t = w.length >= 2 ? w[w.length - 2][0] + w[w.length - 1][0] : w[0].slice(0, 2);
  return t.toUpperCase();
}

function ChangePassword({ token, onAuthError, onDone }: { token: string; onAuthError: () => void; onDone: () => void }) {
  const [oldP, setOld] = useState('');
  const [newP, setNew] = useState('');
  const [again, setAgain] = useState('');
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setErr(''); setMsg('');
    if (newP !== again) { setErr('Mật khẩu nhập lại không khớp'); return; }
    setBusy(true);
    try {
      await adm('/auth/change-password', token, { method: 'POST', body: JSON.stringify({ old_password: oldP, new_password: newP }) });
      setMsg('Đã đổi mật khẩu. Các thiết bị khác đã bị đăng xuất.'); setOld(''); setNew(''); setAgain('');
      onDone();
    } catch (e: any) { e.status === 401 ? onAuthError() : setErr(e.message); }
    setBusy(false);
  }
  return (
    <form className="acc-card" onSubmit={submit}>
      <div className="acc-ch"><h2>Đổi mật khẩu</h2><p>{PASSWORD_HINT} Phải khác mật khẩu hiện tại.</p></div>
      <div className="acc-grid one">
        <label className="acc-f">Mật khẩu hiện tại<input className="input" type="password" required value={oldP} onChange={(e) => setOld(e.target.value)} autoComplete="current-password" /></label>
        <label className="acc-f">Mật khẩu mới<input className="input" type="password" required minLength={8} value={newP} onChange={(e) => setNew(e.target.value)} autoComplete="new-password" /></label>
        <label className="acc-f">Nhập lại mật khẩu mới<input className="input" type="password" required minLength={8} value={again} onChange={(e) => setAgain(e.target.value)} autoComplete="new-password" /></label>
      </div>
      {err && <div className="err" role="alert">{err}</div>}
      {msg && <div className="ok" role="status">{msg}</div>}
      <div className="acc-act"><button className="btn" disabled={busy}>{busy ? 'Đang lưu…' : 'Đổi mật khẩu'}</button></div>
    </form>
  );
}

function ProfileForm({ me, token, onSaved, onAuthError, pwOpen, onTogglePw }: { pwOpen: boolean; onTogglePw: () => void; me: Me; token: string; onSaved: (p: any) => void; onAuthError: () => void }) {
  const [name, setName] = useState(me.full_name || '');
  const [phone, setPhone] = useState(me.phone || '');
  const [position, setPosition] = useState(me.position || '');
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setErr(''); setMsg(''); setBusy(true);
    try {
      const d = await adm('/auth/me', token, { method: 'PUT', body: JSON.stringify({ full_name: name, phone, position }) });
      onSaved(d); setMsg('Đã lưu thông tin');
    } catch (e: any) { e.status === 401 ? onAuthError() : setErr(e.message); }
    setBusy(false);
  }
  return (
    <form className="acc-card" onSubmit={submit}>
      <div className="acc-ch"><h2>Thông tin cá nhân</h2><p>Tên hiển thị trong menu và nhật ký hoạt động.</p></div>
      <div className="acc-grid">
        <label className="acc-f">Họ và tên<input className="input" required maxLength={200} value={name} onChange={(e) => setName(e.target.value)} autoComplete="name" /></label>
        <label className="acc-f">Số điện thoại<input className="input" type="tel" maxLength={20} value={phone} onChange={(e) => setPhone(e.target.value)} autoComplete="tel" /></label>
        <label className="acc-f wide">Đơn vị / chức danh<input className="input" maxLength={200} value={position} onChange={(e) => setPosition(e.target.value)} autoComplete="organization-title" /></label>
        <label className="acc-f wide">Email đăng nhập<input className="input" value={me.email} readOnly disabled /><small>Email không tự đổi được, hãy nhờ quản trị viên.</small></label>
      </div>
      {err && <div className="err" role="alert">{err}</div>}
      {msg && <div className="ok" role="status">{msg}</div>}
      <div className="acc-act">
        <button className="btn" disabled={busy}>{busy ? 'Đang lưu…' : 'Lưu thông tin'}</button>
        <button type="button" className="btn ghost" aria-expanded={pwOpen} aria-controls="acc-pw" onClick={onTogglePw}>{pwOpen ? 'Đóng đổi mật khẩu' : 'Đổi mật khẩu'}</button>
      </div>
    </form>
  );
}

type Me = { email: string; full_name: string; role: string; role_name: string; permissions: string[]; phone?: string; position?: string; created_at?: string | null; totp_enabled?: boolean; totp_backup_left?: number; totp_required?: boolean; idle_minutes?: number; weak_password?: boolean };

/** Màn hình duy nhất của tài khoản bắt buộc 2FA chưa bật. Giữ đến khi người dùng bấm "Đã lưu xong" mã dự phòng. */
function TotpGate({ me, token, onDone, onLogout }: { me: Me; token: string; onDone: () => void; onLogout: () => void }) {
  return (
    <div className="wrap page adm-root adm-gate">
      <main className="adm-main adm-gate-in">
        <h1 className="serif">Bật xác thực hai lớp để tiếp tục</h1>
        <p>
          Tài khoản <b>{me.email}</b> ({me.role_name}) có quyền quản trị nhạy cảm như quản lý người dùng, vai trò, sao lưu
          hoặc email, nên phải bật xác thực hai lớp trước khi dùng trang quản trị. Bạn cần một ứng dụng xác thực trên điện
          thoại, ví dụ Google Authenticator hoặc Microsoft Authenticator.
        </p>
        <TwoFactor enabled={false} backupLeft={0} token={token} required onChanged={() => {}} onFinished={onDone} onAuthError={onLogout} />
        <button type="button" className="btn ghost" onClick={onLogout}>Đăng xuất</button>
      </main>
    </div>
  );
}

function AccountPage({ me, token, onSaved, onAuthError }: { me: Me; token: string; onSaved: (p: any) => void; onAuthError: () => void }) {
  const [pwOpen, setPwOpen] = useState(!!me.weak_password); // mật khẩu chưa đạt chính sách: mở sẵn ô đổi mật khẩu
  const refresh = () => adm('/auth/me', token).then(onSaved).catch(() => {});
  const since = me.created_at ? new Date(me.created_at).toLocaleDateString('vi-VN') : '';
  return (
    <div className="acc">
      <header className="acc-hero">
        <span className="acc-av" aria-hidden="true">{initials(me.full_name || me.email)}</span>
        <div className="acc-id">
          <h2 className="serif">{me.full_name || me.email}</h2>
          <p>{me.email}</p>
        </div>
        <dl className="acc-meta">
          <div><dt>Vai trò</dt><dd><span className="acc-role">{me.role_name}</span></dd></div>
          {since && <div><dt>Tham gia từ</dt><dd>{since}</dd></div>}
          {me.phone ? <div><dt>Điện thoại</dt><dd>{me.phone}</dd></div> : null}
        </dl>
      </header>
      <div className="acc-cols">
        <ProfileForm me={me} token={token} onSaved={onSaved} onAuthError={onAuthError} pwOpen={pwOpen} onTogglePw={() => setPwOpen(!pwOpen)} />
        {pwOpen && <div id="acc-pw"><ChangePassword token={token} onAuthError={onAuthError} onDone={refresh} /></div>}
        <TwoFactor enabled={!!me.totp_enabled} backupLeft={me.totp_backup_left || 0} token={token} onAuthError={onAuthError} required={!!me.totp_required}
          onChanged={refresh} />
        <Sessions token={token} idleMinutes={me.idle_minutes || 60} onAuthError={onAuthError} />
      </div>
    </div>
  );
}
