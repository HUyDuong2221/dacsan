import Link from 'next/link';
import './footer.css';

const ORG = 'Liên hiệp các Hội Khoa học và Kỹ thuật thành phố Đà Nẵng';

// Footer dùng chung mọi trang (kiểu trang chủ v7). Nội dung lấy từ Cài đặt trang trong admin.
export default function Footer({ site, pages = [], hasAuthors = false }: { site: Record<string, string>; pages?: { slug: string; title: string }[]; hasAuthors?: boolean }) {
  const org = site.org_name || ORG;
  const publisher = site.publisher ?? 'VÕ CÔNG TRÍ';
  const editors = site.editors ?? 'MAI ĐỨC LỘC – LÊ MINH HÙNG';
  // Chỉ hiện dòng có dữ liệu thật: chữ mẫu trong ngoặc vuông bị bỏ (khung xem trước ở quản trị dùng chung cách này).
  const real = (v?: string) => (v || '').split('\n').filter((l) => l.trim() && !/\[[^\]]*\]/.test(l));
  const one = (k: string) => real(site[k]).join(' ');
  const [address, phone, email, no, authority, date] = ['address', 'phone', 'email', 'license_no', 'license_authority', 'license_date'].map(one);
  let contact = [address, phone && `Điện thoại: ${phone}`, email && `Email: ${email}`].filter(Boolean) as string[];
  if (!contact.length) contact = real(site.contact); // ô nhập tự do cũ
  const license = no || authority || date
    ? [`Giấy phép xuất bản${no ? ` số ${no}` : ''}${authority ? ` do ${authority} cấp` : ''}${date ? `${authority ? '' : ' cấp'} ngày ${date}` : ''}`]
    : real(site.license);
  return (
    <footer className="v7-foot">
      <div className="v7f-w">
        <div className="v7-foot-row">
          <div className="v7-foot-brand">
            <div className="v7-foot-logo" aria-label="Đặc san Khoa học & Phát triển thành phố Đà Nẵng">
              <span className="a">ĐẶC SAN</span>
              <span className="b">Khoa học &amp; Phát triển</span>
              <span className="c">THÀNH PHỐ ĐÀ NẴNG</span>
            </div>
            <p>Cơ quan chủ quản: {org}.</p>
          </div>
          {(publisher || editors) && (
            <div className="v7-foot-staff">
              {publisher && (
                <>
                  <h4>CHỊU TRÁCH NHIỆM XUẤT BẢN</h4>
                  {publisher.split('\n').map((l, i) => <div key={i} className="nm">{l}</div>)}
                </>
              )}
              {editors && (
                <>
                  <h4>BIÊN TẬP</h4>
                  {editors.split('\n').map((l, i) => <div key={i} className="nm">{l}</div>)}
                </>
              )}
            </div>
          )}
          {contact.length > 0 && (
            <div>
              <h4>LIÊN HỆ</h4>
              {contact.map((l, i) => <div key={i}>{l}</div>)}
            </div>
          )}
          {(pages.length > 0 || hasAuthors) && (
            <div className="v7-foot-pages">
              <h4>THÔNG TIN</h4>
              <ul>
                {pages.map((p) => <li key={p.slug}><Link href={`/trang/${p.slug}`}>{p.title}</Link></li>)}
                {hasAuthors && <li><Link href="/tac-gia">Tác giả</Link></li>}
                <li><a href="/rss.xml">Nguồn tin RSS</a></li>
              </ul>
            </div>
          )}
          {(license.length > 0 || site.issn) && (
            <div>
              <h4>GIẤY PHÉP</h4>
              {license.map((l, i) => <div key={i}>{l}</div>)}
              {site.issn && <div>ISSN {site.issn}</div>}
            </div>
          )}
        </div>
        <div className="v7-foot-bot">
          <span>© {new Date().getFullYear()} {org}</span>
          {site.copyright && <span>{site.copyright}</span>}
        </div>
      </div>
    </footer>
  );
}
