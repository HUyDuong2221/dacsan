import { NextRequest, NextResponse } from 'next/server';

// Đang sao lưu hoặc khôi phục dữ liệu: mọi trang hiện trang "đang bảo trì" (/bao-tri). Dùng rewrite nên địa chỉ giữ
// nguyên, xong việc thì trang tự tải lại đúng chỗ đang xem. Tab đã mở sẵn do components/site/Maintenance.tsx lo.
const API = process.env.API_INTERNAL_URL || 'http://localhost:8000';
const FRESH_MS = 2000; // hỏi backend tối đa 2 giây một lần
const LOST_MS = 60000; // không hỏi được backend quá lâu thì thôi chặn
let seen = { asked: 0, answered: 0, active: false };

async function underMaintenance() {
  const now = Date.now();
  if (now - seen.asked >= FRESH_MS) {
    seen.asked = now;
    try {
      const r = await fetch(`${API}/api/v1/public/maintenance`, { cache: 'no-store', signal: AbortSignal.timeout(1500) });
      if (r.ok) seen = { asked: now, answered: now, active: !!(await r.json()).active };
    } catch {
      if (now - seen.answered > LOST_MS) seen.active = false;
    }
  }
  return seen.active;
}

export async function middleware(req: NextRequest) {
  if (req.nextUrl.pathname === '/bao-tri' || !(await underMaintenance())) return NextResponse.next();
  const url = req.nextUrl.clone();
  url.pathname = '/bao-tri';
  url.search = '';
  return NextResponse.rewrite(url);
}

// chỉ chặn trang: API, tệp media và tài nguyên tĩnh đi qua
export const config = { matcher: ['/((?!api/|media/|_next/|.*\\.[a-zA-Z0-9]+$).*)'] };
