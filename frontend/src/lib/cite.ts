// Trích dẫn BibTeX và RIS (nhập vào Zotero, EndNote, Mendeley).
import { SITE_NAME } from './seo';

const page = (a: any) => /\d+/.exec(a.page_label || '')?.[0] || '';
const names = (a: any): string[] => (a.authors || []).map((x: any) => x.bare);
const tex = (s: string) => s.replace(/[\\{}]/g, '').replace(/([&%$#_])/g, '\\$1');

export function bibtex(a: any, url: string): string {
  const f: [string, string][] = [
    ['title', `{${tex(a.title)}}`], ['author', names(a).map((n) => `{${tex(n)}}`).join(' and ')], ['journal', tex(SITE_NAME)],
    ['year', String(a.year || '')], ['number', String(a.issue_number || '')], ['pages', page(a)], ['url', url],
  ];
  return `@article{${a.slug.slice(0, 40).replace(/-+$/, '')},\n${f.filter(([, v]) => v).map(([k, v]) => `  ${k} = {${v}}`).join(',\n')}\n}`;
}

export function ris(a: any, url: string): string {
  const one = (s: string) => s.replace(/\s+/g, ' ').trim();
  const rows: [string, string][] = [
    ['TY', 'JOUR'], ['TI', a.title], ...names(a).map((n) => ['AU', n] as [string, string]), ['JO', SITE_NAME],
    ['PY', String(a.year || '')], ['IS', String(a.issue_number || '')], ['SP', page(a)], ['LA', 'vi'], ['UR', url],
  ];
  return [...rows.filter(([, v]) => v).map(([k, v]) => `${k}  - ${one(v)}`), 'ER  - '].join('\r\n');
}
