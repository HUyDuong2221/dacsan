// Chép worker của pdf.js sang public/ trước khi chạy dev/build (npm predev, prebuild).
// Không để webpack xử lý tệp này: bản build của Next 14 không nén được worker dạng ES module.
import { copyFileSync, mkdirSync } from 'node:fs';
import { createRequire } from 'node:module';

const worker = createRequire(import.meta.url).resolve('pdfjs-dist/legacy/build/pdf.worker.min.mjs');
const target = new URL('../public/', import.meta.url);
mkdirSync(target, { recursive: true });
copyFileSync(worker, new URL('pdf.worker.min.mjs', target));
