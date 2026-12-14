// 교재 안내서 원고 → PDF (세로 A4)
//   guide/교재_안내.md  →  pdf/00_교재_안내.pdf
//
//   node guide.mjs
//
// build.mjs와 같은 글꼴·색·표 모양(textbook.css)을 쓴다. 안내서에만 필요한 스타일은 아래 GUIDE_CSS에 있다.
// 「구성 한눈에」 표는 PDF를 만들기 전에 검사한다 — 제목·핵심 내용은 chapters/*/chapter.yml과,
// 쪽수는 pdf/ 폴더의 실제 PDF와 같아야 한다 (장 PDF를 다시 만들었으면 node build.mjs 다음에 이것을 실행).
import fs from 'fs';
import path from 'path';
import { fileURLToPath, pathToFileURL } from 'url';
import { Marked } from 'marked';
import { load as yamlLoad } from 'js-yaml';
import puppeteer from 'puppeteer-core';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, '..');
const SRC = path.join(ROOT, 'guide', '교재_안내.md');
const OUT_PDF = path.join(ROOT, 'pdf', '00_교재_안내.pdf');
const OUT_HTML = path.join(HERE, 'html', '00_교재_안내.html');
const CHROME = process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const BOOK = 'Elasticsearch로 배우는 RAG 검색';
const REPO = 'https://github.com/xxrthscrclz/rag-search-textbook';
const COLOR = '#34405a';   // 안내서 색: 세 부의 색(파랑·주황·청록)과 어울리는 짙은 남회색
const PARTS = { 1: '#2459c7', 2: '#b4531a', 3: '#0d7c6e', A: '#5b6474' };   // build.mjs의 부별 색과 같게
const PDF_DIRS = ['개념정리', '실습', '실습과_개념정리'];

const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const stripTags = (s) => s.replace(/<[^>]+>/g, '').replace(/&amp;/g, '&').trim();
const fail = (msg) => { throw new Error(msg); };

// ───────── 장 정보와 PDF 쪽수 ─────────
const chapters = new Map();
for (const d of fs.readdirSync(path.join(ROOT, 'chapters')).sort()) {
  const yml = path.join(ROOT, 'chapters', d, 'chapter.yml');
  if (!/^\d\d_/.test(d) || !fs.existsSync(yml)) continue;
  const meta = yamlLoad(fs.readFileSync(yml, 'utf8'));
  chapters.set(String(meta.chapter), meta);
}

// 크롬이 만든 PDF는 쪽마다 「/Type /Page」 사전이 하나씩 있다 (pypdfium2로 센 값과 54개 모두 같음을 확인)
function pdfPages(file) {
  return (fs.readFileSync(file).toString('latin1').match(/\/Type\s*\/Page(?![A-Za-z])/g) || []).length;
}
function chapterPages(meta) {
  return PDF_DIRS.map((dir) => {
    const name = `${String(meta.chapter).padStart(2, '0')}_${meta.name}_${dir}.pdf`;
    const file = path.join(ROOT, 'pdf', dir, name);
    if (!fs.existsSync(file)) fail(`pdf/${dir}/${name} 이 없습니다 (먼저 node build.mjs)`);
    return pdfPages(file);
  });
}

// ───────── 마크다운 → HTML (build.mjs와 같은 규칙) ─────────
const ALERTS = {
  NOTE: ['note', '참고'], TIP: ['tip', '팁'], IMPORTANT: ['important', '중요'],
  WARNING: ['warning', '주의'], CAUTION: ['caution', '위험'],
};

function makeMarked() {
  let hid = 0;
  return new Marked({
    gfm: true,
    renderer: {
      heading({ tokens, depth }) {
        const inner = this.parser.parseInline(tokens);
        const id = `g${++hid}`;
        if (depth === 2) {
          const n = inner.match(/^(\d+)\.\s+/);
          if (n) return `<h2 id="${id}" class="sec"><span class="no">${n[1]}</span><span class="sr">. </span><span>${inner.slice(n[0].length)}</span></h2>\n`;
          return `<h2 id="${id}" class="sec plain">${inner}</h2>\n`;
        }
        return `<h${depth} id="${id}">${inner}</h${depth}>\n`;
      },
      blockquote({ tokens }) {
        const inner = this.parser.parse(tokens);
        const m = inner.match(/^<p>\[!(\w+)\]\s*(?:<br>)?\s*/);
        if (m && ALERTS[m[1].toUpperCase()]) {
          const [cls, title] = ALERTS[m[1].toUpperCase()];
          const rest = ('<p>' + inner.slice(m[0].length)).replace(/^<p><\/p>\s*/, '');
          return `<aside class="alert ${cls}"><div class="alert-t">${title}</div>${rest}</aside>\n`;
        }
        return `<blockquote>${inner}</blockquote>\n`;
      },
      link({ href, tokens }) {
        const inner = this.parser.parseInline(tokens);
        let url = href;
        if (!/^[a-z]+:/i.test(href) && !href.startsWith('#')) {   // 레포 안 파일 → GitHub 주소
          const rel = path.relative(ROOT, path.resolve(path.dirname(SRC), href.split('#')[0]));
          const isDir = fs.existsSync(path.join(ROOT, rel)) && fs.statSync(path.join(ROOT, rel)).isDirectory();
          url = `${REPO}/${isDir ? 'tree' : 'blob'}/main/${rel}`;
        }
        return `<a href="${esc(url)}">${inner}</a>`;
      },
    },
  });
}

// 한글 바로 앞뒤의 **굵게**와 1~6장 같은 범위 표시 (build.mjs의 fixBold와 같음)
function fixBold(src) {
  return src.split(/(```[\s\S]*?```)/g).map((p, i) => {
    if (i % 2) return p;
    const codes = [];
    const held = p.replace(/`[^`\n]+`/g, (m) => `\u0000${codes.push(m) - 1}\u0000`);
    return held.replace(/\*\*(?=\S)([^*\n]+?)(?<=\S)\*\*/g, '<strong>$1</strong>')
      .replace(/(?<!~)~(?!~)/g, '\\~')
      .replace(/\u0000(\d+)\u0000/g, (_, n) => codes[n]);
  }).join('');
}

const render = (md) => makeMarked().parse(fixBold(md));

// ───────── 「구성 한눈에」 표: 검사하고 꾸미기 ─────────
const cellsOf = (tr) => [...tr.matchAll(/<t([hd])([^>]*)>([\s\S]*?)<\/t\1>/g)].map((m) => m[3]);

// 원고에서는 표 하나지만, PDF에서는 부마다 표를 나눈다 (표 하나가 쪽을 넘지 않게). 머리 줄은 표마다 다시 붙인다.
function chapterTable(html) {
  return html.replace(/<table>(\s*<thead>\s*<tr>\s*<th[^>]*>장<\/th>[\s\S]*?)<\/table>/, (_, inner) => {
    const seen = new Set();
    const sum = [0, 0, 0];
    let part = null;
    let thead = '';
    const body = inner.replace(/<\/?t(?:head|body)>/g, '').replace(/<tr>([\s\S]*?)<\/tr>/g, (tr, row) => {
      const c = cellsOf(row);
      if (/<th/.test(row)) {
        thead = `<thead><tr>${c.map((x, i) => `<th class="c${i + 1}">${x.replace(/_/g, '_<wbr>')}</th>`).join('')}</tr></thead>`;
        return '';
      }
      const label = stripTags(c[0]);
      // 부 머리 줄: 첫 칸만 있음 → 새 표를 시작한다
      if (label && c.slice(1).every((x) => !stripTags(x))) {
        part = (label.match(/^(\d+|[A-Z])부/) || [])[1] || fail(`구성 표: 부 줄을 읽을 수 없습니다 — ${label}`);
        return `${seen.size ? '</tbody></table>' : ''}<table class="chapters">${thead}<tbody><tr class="part"><td colspan="${c.length}" style="--pc:${PARTS[part]}">${c[0]}</td></tr>`;
      }
      const nums = c.slice(4).map((x) => Number(stripTags(x)));
      // 합계 줄
      if (!label) {
        nums.forEach((n, i) => n === sum[i] || fail(`구성 표: 합계가 다릅니다 — ${PDF_DIRS[i]} ${n} → ${sum[i]}`));
        return `<tr class="total"><td colspan="4">${c[1]}<span class="total-n">${seen.size}장 · PDF ${seen.size * 3}개</span></td>${nums.map((n) => `<td class="num">${n}</td>`).join('')}</tr>`;
      }
      // 장 줄: chapter.yml·실제 PDF와 맞춰 본다
      const meta = chapters.get(label) || fail(`구성 표: ${label}장의 chapter.yml이 없습니다`);
      if (String(meta.part) !== part) fail(`구성 표: ${label}장이 ${part}부 아래에 있지만 chapter.yml은 ${meta.part}부입니다`);
      if (stripTags(c[1]) !== meta.title) fail(`구성 표: ${label}장 제목이 다릅니다 — 「${stripTags(c[1])}」 / chapter.yml 「${meta.title}」`);
      if (stripTags(c[2]) !== meta.subtitle) fail(`구성 표: ${label}장 핵심 내용이 chapter.yml의 subtitle과 다릅니다`);
      const real = chapterPages(meta);
      real.forEach((n, i) => n === nums[i] || fail(`구성 표: ${label}장 ${PDF_DIRS[i]} 쪽수가 다릅니다 — 표 ${nums[i]} / 실제 PDF ${n}`));
      real.forEach((n, i) => (sum[i] += n));
      seen.add(label);
      return `<tr><td class="c1"><span class="chn" style="background:${PARTS[part]}">${label}</span></td><td class="c2">${c[1]}</td><td class="c3">${c[2]}</td>`
        + `<td class="c4">${c[3].replace(/_/g, '_<wbr>')}</td>${nums.map((n) => `<td class="num">${n}</td>`).join('')}</tr>`;
    });
    const missing = [...chapters.keys()].filter((k) => !seen.has(k));
    if (missing.length) fail(`구성 표에 빠진 장이 있습니다: ${missing.join(', ')}장`);
    if (!body.trimStart().startsWith('<table')) fail('구성 표: 첫 줄은 「| **1부 · …** | | … |」 같은 부 줄이어야 합니다');
    return `${body}</tbody></table>`;
  });
}

// ───────── 쪽 ─────────
const GUIDE_CSS = `
@page :first { @top-left { content: none; } @top-right { content: none; } }
.cover .op-band { padding: 18px 28px 19px; }
.cover .op-num { top: -6px; font-size: 80pt; }
.cover .op-kind { margin-top: 12px; }
.cover .op-title { font-size: 25pt; margin-bottom: 6px; }
.cover .op-sub { font-size: 10.2pt; }
.lead { margin: 11px 0 0; padding: 9px 14px; border-radius: 10px; background: var(--soft); border: 1px solid var(--line); color: var(--ink2); font-size: 9.3pt; line-height: 1.62; }
.lead p { margin: 0; }
.lead a { color: inherit; }
main.guide > section:first-child > h2.sec { margin-top: 18px; }
section.gsec + section.gsec { break-inside: avoid; }   /* 2절부터는 절 하나가 두 쪽에 걸치지 않게 */
h2.sec { margin: 24px 0 11px; font-size: 15pt; }
h2.sec + p { margin-top: 0; }
main.guide p, main.guide li { font-size: 9.6pt; }
main.guide ul > li { margin: 3px 0; }

/* 구성 한눈에: 부마다 표 하나 */
table.chapters { table-layout: fixed; font-size: 7.7pt; line-height: 1.36; margin: 0 0 7px; }
table.chapters th, table.chapters td { padding: 3px 6px; vertical-align: middle; }
table.chapters thead th { font-size: 7.3pt; line-height: 1.2; padding: 4px 6px; vertical-align: bottom; }
table.chapters th.c1 { width: 8mm; } table.chapters th.c2 { width: 36mm; } table.chapters th.c4 { width: 32mm; }
table.chapters th.c5 { width: 13.5mm; } table.chapters th.c6 { width: 10mm; } table.chapters th.c7 { width: 13mm; }
table.chapters th.c5, table.chapters th.c6 { white-space: nowrap; padding-left: 4px; padding-right: 5px; }
table.chapters th.c5, table.chapters th.c6, table.chapters th.c7 { text-align: right; }
table.chapters td.c1 { text-align: center; padding-left: 3px; padding-right: 3px; }
.chn { display: inline-grid; place-items: center; min-width: 19px; height: 16px; padding: 0 4px; border-radius: 5px; color: #fff; font-size: 7.4pt; font-weight: 850; }
table.chapters td.c2 { font-weight: 700; color: var(--ink); }
table.chapters td.c3 { color: var(--ink2); }
table.chapters td.c4 { font-size: 7pt; color: var(--mute); line-height: 1.3; }
table.chapters td.c4 strong { color: var(--ink2); font-weight: 700; }
table.chapters td.num { padding-left: 4px; padding-right: 5px; white-space: nowrap; text-align: right; font-variant-numeric: tabular-nums; font-weight: 600; }
table.chapters tbody tr:nth-child(even) > td { background: none; }
table.chapters tr.part > td { background: color-mix(in srgb, var(--pc) 7%, #fff) !important; color: color-mix(in srgb, var(--pc) 80%, #000); padding: 3px 8px; border-left: 3px solid var(--pc); }
table.chapters tr.part > td strong { color: inherit; font-size: 8pt; font-weight: 800; letter-spacing: .02em; }
table.chapters tr.total > td { background: var(--c-soft2) !important; border-top: 1.5px solid var(--c-line); font-weight: 800; color: var(--c-ink); }
table.chapters tr.total strong { color: inherit; }
.total-n { margin-left: 10px; font-weight: 600; font-size: 7.4pt; color: var(--mute); }
table.chapters + p, table.chapters + ul { margin-top: 8px; }
table.chapters + ul li { font-size: 8.8pt; color: var(--ink2); margin: 1px 0; }

/* PDF 세 가지·실습 환경 표 */
main.guide table { font-size: 8.8pt; }
table.kinds th:first-child { width: 22%; } table.kinds th:last-child { width: 27%; }
table.env th:first-child { width: 16%; }
table.env td:first-child { font-weight: 700; color: var(--ink); white-space: nowrap; }
.alert p { font-size: 9.4pt; }

main.guide h3 { font-size: 10.6pt; margin: 14px 0 7px; padding: 4px 12px; }
`;

function page(cover, main) {
  const css = fs.readFileSync(path.join(HERE, 'textbook.css'), 'utf8')
    .replaceAll('url(\'fonts/', `url('${pathToFileURL(path.join(HERE, 'assets/fonts')).href}/`)
    .replaceAll('%%RUNHEAD%%', '교재 안내')
    .replaceAll('%%BOOK%%', BOOK);
  return `<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8"><title>${esc(BOOK)} · 교재 안내</title>
<style>${css}</style>
<style>:root{--c:${COLOR}}${GUIDE_CSS}</style>
</head><body class="k-guide">
${cover}
<main class="guide">${main}</main>
<script>document.fonts.ready.then(() => { window.__ready = true; });</script>
</body></html>`;
}

// 원고: 「# 제목 · 종류」, 「> 한 줄 소개」, 머리말 문단, 그 뒤로 「## 1. …」 절
const src = fs.readFileSync(SRC, 'utf8');
const firstH2 = src.search(/^## /m);
const head = src.slice(0, firstH2);
const h1 = (head.match(/^# (.+)$/m) || fail('guide/교재_안내.md: 맨 위에 # 제목이 없습니다'))[1].trim();
const [title, kind] = h1.split(/\s+·\s+(?=[^·]+$)/);
if (title !== BOOK || !kind) fail(`guide/교재_안내.md: 제목은 「# ${BOOK} · 교재 안내」 꼴이어야 합니다`);
const subMd = (head.match(/^> (.+)$/m) || fail('guide/교재_안내.md: 제목 아래에 「> 한 줄 소개」가 없습니다'))[1];
const leadMd = head.replace(/^# .*$/m, '').replace(/^> .*$/m, '').trim();
const partCount = new Set([...chapters.values()].map((m) => m.part)).size;

const cover = `
<header class="cover">
  <div class="op-band">
    <div class="op-kicker">${partCount}부 ${chapters.size}장 · PDF ${chapters.size * 3}개</div>
    <div class="op-num">00</div>
    <div class="op-kind">${esc(kind)}</div>
    <h1 class="op-title">${esc(title)}</h1>
    <p class="op-sub">${makeMarked().parseInline(fixBold(subMd))}</p>
  </div>
  <div class="lead">${render(leadMd)}</div>
</header>`;

const main = chapterTable(render(src.slice(firstH2)))
  .split(/(?=<h2 )/).map((x) => `<section class="gsec">${x}</section>`).join('\n')   // 절마다 묶는다 (쪽 나눔용)
  .replace(/<table>(\s*<thead>\s*<tr>\s*<th[^>]*>PDF)/, '<table class="kinds">$1')
  .replace(/<table>(\s*<thead>\s*<tr>\s*<th[^>]*>항목)/, '<table class="env">$1');
if (!main.includes('<table class="chapters">')) fail('guide/교재_안내.md: 「장 | 제목 | …」로 시작하는 구성 표가 없습니다');

fs.mkdirSync(path.dirname(OUT_HTML), { recursive: true });
fs.writeFileSync(OUT_HTML, page(cover, main));
const browser = await puppeteer.launch({ executablePath: CHROME, args: ['--allow-file-access-from-files'] });
try {
  const tab = await browser.newPage();
  await tab.goto(pathToFileURL(OUT_HTML).href, { waitUntil: 'load' });
  await tab.waitForFunction('window.__ready === true', { timeout: 60000 });
  await tab.pdf({ path: OUT_PDF, preferCSSPageSize: true, printBackground: true, outline: true, tagged: true });
  await tab.close();
  console.log(`✓ ${path.relative(ROOT, OUT_PDF)}`);
} finally {
  await browser.close();
}
