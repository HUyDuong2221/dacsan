/** Dữ liệu có cấu trúc cho máy tìm kiếm. "<" được mã hóa để nội dung nhập tay không đóng được thẻ script. */
export default function JsonLd({ graph }: { graph: object[] }) {
  const json = JSON.stringify({ '@context': 'https://schema.org', '@graph': graph }).replace(/</g, '\\u003c');
  return <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: json }} />;
}
