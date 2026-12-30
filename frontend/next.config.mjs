const API = process.env.API_INTERNAL_URL || 'http://localhost:8000';

const dev = process.env.NODE_ENV !== 'production';

// Content-Security-Policy. Next.js sinh script inline nên cần 'unsafe-inline'; chế độ dev cần thêm 'unsafe-eval'.
// Phông chữ lấy từ Google Fonts (layout.tsx); ảnh cho phép https: vì bài viết có thể dẫn ảnh ngoài.
const csp = [
  "default-src 'self'",
  `script-src 'self' 'unsafe-inline'${dev ? " 'unsafe-eval'" : ''}`,
  "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
  "font-src 'self' data: https://fonts.gstatic.com",
  "img-src 'self' data: blob: https:",
  "connect-src 'self'",
  "worker-src 'self' blob:",
  "frame-src 'self'",
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "frame-ancestors 'self'",
].join('; ');

// X-Frame-Options là SAMEORIGIN (không phải DENY) vì nút "In" của PdfReader nạp PDF cùng origin vào iframe ẩn.
const securityHeaders = [
  { key: 'Strict-Transport-Security', value: 'max-age=31536000; includeSubDomains' },
  { key: 'X-Content-Type-Options', value: 'nosniff' },
  { key: 'X-Frame-Options', value: 'SAMEORIGIN' },
  { key: 'Referrer-Policy', value: 'strict-origin-when-cross-origin' },
  { key: 'Permissions-Policy', value: 'camera=(), microphone=(), geolocation=()' },
  { key: 'Content-Security-Policy', value: csp },
];

/** @type {import('next').NextConfig} */
const nextConfig = {
  output: 'standalone',
  poweredByHeader: false,
  // Luôn đặt thẻ meta trong <head> như trước: từ Next 15.2 thẻ có thể bị đẩy xuống thân trang, trình thu thập
  // không chạy JS (Zalo...) sẽ không thấy thẻ chia sẻ.
  htmlLimitedBots: /.*/,
  // pdf.js (đọc PDF trên điện thoại) có nhánh Node đòi gói "canvas"; trên trình duyệt không cần.
  webpack: (config) => {
    config.resolve.alias.canvas = false;
    return config;
  },
  async headers() {
    return [{ source: '/:path*', headers: securityHeaders }];
  },
  // Trình duyệt chỉ nói chuyện với Next (same-origin); Next chuyển tiếp /api và /media sang FastAPI.
  async rewrites() {
    return [
      { source: '/api/:path*', destination: `${API}/api/:path*` },
      { source: '/media/:path*', destination: `${API}/media/:path*` },
    ];
  },
};

export default nextConfig;
