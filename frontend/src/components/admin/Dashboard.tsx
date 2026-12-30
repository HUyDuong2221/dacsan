'use client';
import { useEffect, useState } from 'react';
import { adm } from './ResourceManager';
import { fmtDT } from './datetime';
import './workflow.css';

type Go = (tab: string, extra?: Record<string, string>) => void;

/** Trang mở đầu của quản trị: việc đang chờ, lịch công bố, bản nháp. Nội dung theo quyền của người xem. */
export default function Dashboard({ token, go, onAuthError }: { token: string; go: Go; onAuthError: () => void }) {
  const [d, setD] = useState<any>(null);
  const [err, setErr] = useState('');
  useEffect(() => {
    adm('/dashboard', token).then(setD).catch((e) => (e.status === 401 ? onAuthError() : setErr(e.message)));
  }, [token]); // eslint-disable-line react-hooks/exhaustive-deps

  if (err) return <div className="err" role="alert">{err}</div>;
  if (!d) return <p className="muted">Đang tải…</p>;
  const openDoc = (x: any) => go(x.tab, { sua: String(x.id) });
  return (
    <div className="db">
      <section>
        <h2>Cần xử lý</h2>
        {!d.tasks.length && <p className="db-none">Không có việc nào đang chờ.</p>}
        <div className="db-tasks">
          {d.tasks.map((t: any) => (
            <button type="button" key={t.key} className={'db-task' + (t.urgent ? ' urgent' : '')} onClick={() => go(t.tab, t.filter ? { loc: t.filter } : {})}>
              <b>{t.count}</b><span>{t.label}</span>
            </button>
          ))}
        </div>
      </section>
      {d.pipeline && d.pipeline.some((p: any) => p.count) && (
        <section>
          <h2>Bài gửi theo trạng thái</h2>
          <div className="db-pipe">
            {d.pipeline.filter((p: any) => p.count).map((p: any) => (
              <button type="button" key={p.status} onClick={() => go('submissions', { loc: p.status })}>{p.label} <b>{p.count}</b></button>
            ))}
          </div>
        </section>
      )}
      {d.scheduled.length > 0 && (
        <section>
          <h2>Đã hẹn giờ công bố</h2>
          <ul className="db-list">
            {d.scheduled.map((x: any) => (
              <li key={x.tab + x.id}><button type="button" onClick={() => openDoc(x)}>{x.title}</button><span>{fmtDT(x.publish_at)}</span></li>
            ))}
          </ul>
        </section>
      )}
      {d.drafts.length > 0 && (
        <section>
          <h2>Chưa công bố</h2>
          <ul className="db-list">
            {d.drafts.map((x: any) => (
              <li key={x.tab + x.id}>
                <button type="button" onClick={() => openDoc(x)}>{x.title}</button>
                <span>{x.missing?.length ? <em>Thiếu {x.missing.join(', ')}</em> : x.tab === 'issues' ? `${x.entries} mục lục` : 'Bài viết'} · sửa {fmtDT(x.updated_at)}</span>
              </li>
            ))}
          </ul>
        </section>
      )}
      {!d.mail_ready && <p className="muted">Máy chủ chưa cấu hình gửi email: thư phản hồi, thư mời và nhắc hạn phản biện chỉ được lưu ở Hộp thư đi.</p>}
    </div>
  );
}
