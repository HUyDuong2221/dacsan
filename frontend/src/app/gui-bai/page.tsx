import type { Metadata } from 'next';
import { pageMeta } from '@/lib/seo';
import { get } from '@/lib/api';
import SubmitForm from '@/components/site/SubmitForm';

export const generateMetadata = (): Promise<Metadata> => pageMeta({
  title: 'Gửi bài cho Đặc san', path: '/gui-bai', description: 'Gửi bản thảo cho Đặc san Khoa học và Phát triển thành phố Đà Nẵng, không cần tài khoản.',
});

export default async function GuiBai() {
  let fields: string[] = [];
  try {
    fields = (await get('/home')).fields || [];
  } catch {}
  return (
    <div className="wrap page">
      <div className="pagehead">
        <div className="kicker">Gửi bài</div>
        <h1>Gửi bài cho Đặc san</h1>
        <p style={{ color: 'var(--ink2)', fontSize: 16.5, maxWidth: '68ch', lineHeight: 1.65 }}>
          Bản thảo nhận liên tục. Điền thông tin và tải bản thảo lên, ban biên tập sẽ xem xét và phản hồi qua email.
          Bạn có thể tra cứu tình trạng bài bằng mã nhận được sau khi gửi.
        </p>
      </div>
      <SubmitForm fields={fields} />
    </div>
  );
}
