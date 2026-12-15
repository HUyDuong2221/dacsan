'use client';
import { adm } from './ResourceManager';

/** Nút "Tắt 2FA" ở dòng người dùng đã bật xác thực hai lớp: dùng khi họ mất điện thoại và mã dự phòng. */
export default function TotpResetButton({ user, token, onAuthError, onDone }: { user: any; token: string; onAuthError: () => void; onDone?: () => void }) {
  if (!user.totp_enabled) return null;
  async function run() {
    if (!confirm(`Tắt xác thực hai lớp của ${user.email}?\n\nChỉ làm khi đã xác minh đúng người (ví dụ gọi điện), vì sau đó tài khoản chỉ cần mật khẩu để đăng nhập.`)) return;
    try {
      const d = await adm(`/users/${user.id}/totp-reset`, token, { method: 'POST' });
      alert(d.message);
      onDone?.();
    } catch (e: any) {
      if (e.status === 401) onAuthError(); else alert(e.message || 'Không tắt được');
    }
  }
  return <button className="btn ghost sm" onClick={run} title="Tắt xác thực hai lớp cho người dùng này">Tắt 2FA</button>;
}
