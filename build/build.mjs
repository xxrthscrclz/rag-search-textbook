// 교재 md → HTML → PDF (장마다 PDF 하나)
//   node build.mjs            모든 장
//   node build.mjs 01 03      지정한 장만
import fs from 'fs';
import path from 'path';
import { fileURLToPath, pathToFileURL } from 'url';
import { Marked } from 'marked';
import hljs from 'highlight.js';
import { load as yamlLoad } from 'js-yaml';
import puppeteer from 'puppeteer-core';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, '..');
const CH_DIR = path.join(ROOT, 'chapters');
const OUT_PDF = path.join(ROOT, 'pdf');
const OUT_HTML = path.join(HERE, 'html');
const CHROME = process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const BOOK = 'Elasticsearch로 배우는 RAG 검색';
const REPO = 'https://github.com/xxrthscrclz/rag-search-textbook';

// 부(part)마다 색
const PARTS = {
  1: { name: '1부 · 기초', color: '#2459c7' },
  2: { name: '2부 · 검색', color: '#0d7c6e' },
  3: { name: '3부 · 생성', color: '#7646d8' },
  A: { name: '부록', color: '#5b6474' },
};

const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

// ───────── 장 파일 읽기 ─────────
function readChapter(file) {
  const src = fs.readFileSync(path.join(CH_DIR, file), 'utf8');
  const m = src.match(/^---\n([\s\S]*?)\n---\n/);
  if (!m) throw new Error(`${file}: 맨 앞에 front matter(---)가 없습니다`);
  const meta = yamlLoad(m[1]);
  return { file, meta, body: src.slice(m[0].length) };
}

// ───────── 마크다운 변환 ─────────
const ALERTS = {
  NOTE: ['note', '참고'], TIP: ['tip', '팁'], IMPORTANT: ['important', '중요'],
  WARNING: ['warning', '주의'], CAUTION: ['caution', '위험'],
};

function makeMarked(ctx) {
  const marked = new Marked({
    gfm: true,
    renderer: {
      heading({ tokens, depth }) {
        let inner = this.parser.parseInline(tokens);
        const id = `h${++ctx.hid}`;
        if (depth === 2) {
          const n = inner.match(/^(\d+)\.\s+/);
          if (n) return `<h2 id="${id}" class="sec"><span class="no">${n[1]}</span><span>${inner.slice(n[0].length)}</span></h2>\n`;
          return `<h2 id="${id}" class="sec plain">${inner}</h2>\n`;
        }
        return `<h${depth} id="${id}">${inner}</h${depth}>\n`;
      },
      code({ text, lang }) {
        const [l, ...rest] = (lang || '').trim().split(/\s+/);
        const label = rest.join(' ');
        if (l === 'mermaid') return `<figure class="diagram"><pre class="mermaid">${esc(text)}</pre></figure>\n`;
        const known = l && hljs.getLanguage(l === 'bat' ? 'dos' : l);
        const body = known ? hljs.highlight(text, { language: l === 'bat' ? 'dos' : l, ignoreIllegals: true }).value : esc(text);
        const tag = label ? `<span class="os os-${label.toLowerCase().replace(/[^a-z]/g, '')}">${esc(label)}</span>` : '';
        const kind = l === 'text' || !l ? 'out' : 'src';
        return `<div class="code ${kind}">${tag}<pre><code>${body}</code></pre></div>\n`;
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
      image({ href, text }) {
        const abs = pathToFileURL(path.join(CH_DIR, href)).href;
        return `<figure class="img"><img src="${abs}" alt="${esc(text)}"><figcaption>${esc(text)}</figcaption></figure>`;
      },
      link({ href, tokens }) {
        const inner = this.parser.parseInline(tokens);
        let url = href;
        if (!/^[a-z]+:/i.test(href) && !href.startsWith('#')) {
          // 레포 안 파일 링크 → GitHub 주소로
          url = `${REPO}/blob/main/${path.relative(ROOT, path.resolve(CH_DIR, href.split('#')[0]))}`;
        }
        return `<a href="${esc(url)}">${inner}</a>`;
      },
      listitem(item) {
        let inner = this.parser.parse(item.tokens, !!item.loose);
        if (item.task) {
          inner = inner.replace(/^<input[^>]*>\s*/, '');
          return `<li class="task"><span class="box"></span>${inner}</li>\n`;
        }
        return `<li>${inner}</li>\n`;
      },
      html({ text }) {
        // <details><summary>정답</summary> … </details> → PDF에서는 펼친 정답 상자
        return text
          .replace(/<details>\s*<summary>(.*?)<\/summary>/g, '<div class="answer"><div class="answer-t">$1</div>')
          .replace(/<\/details>/g, '</div>');
      },
    },
  });
  return marked;
}

// 한글 바로 앞뒤의 **굵게**는 CommonMark가 닫지 못하는 경우가 있어 직접 바꾼다
function fixBold(src) {
  return src.split(/(```[\s\S]*?```|`[^`\n]+`)/g)
    .map((p, i) => (i % 2 ? p : p.replace(/\*\*(?=\S)([^*\n]+?)(?<=\S)\*\*/g, '<strong>$1</strong>')))
    .join('');
}

// ───────── 쪽 만들기 ─────────
function opener(meta) {
  const part = PARTS[meta.part] || PARTS[1];
  const goals = (meta.goals || []).map((g) => `<li>${esc(g)}</li>`).join('');
  const chips = [
    meta.prereq && `<div><b>먼저 볼 장</b><span>${esc(meta.prereq)}</span></div>`,
    meta.lab && `<div><b>실습 폴더</b><span><code>${esc(meta.lab)}</code></span></div>`,
    meta.data && `<div><b>사용 데이터</b><span>${esc(meta.data)}</span></div>`,
  ].filter(Boolean).join('');
  return `
<section class="opener">
  <div class="op-band">
    <div class="op-kicker">${esc(part.name)} · ${esc(BOOK)}</div>
    <div class="op-num">${String(meta.chapter).padStart(2, '0')}</div>
    <h1 class="op-title">${esc(meta.title)}</h1>
    <p class="op-sub">${esc(meta.subtitle || '')}</p>
  </div>
  <div class="op-label">이 장에서 배우는 것</div>
  <ol class="op-goals">${goals}</ol>
  ${chips ? `<div class="op-info">${chips}</div>` : ''}
  <div class="op-label">차례</div>
  <ol class="op-toc">%%TOC%%</ol>
</section>`;
}

function page(meta, body) {
  const part = PARTS[meta.part] || PARTS[1];
  const runHead = `${meta.chapter}장 · ${meta.title}`;
  const css = fs.readFileSync(path.join(HERE, 'textbook.css'), 'utf8')
    .replaceAll('url(\'fonts/', `url('${pathToFileURL(path.join(HERE, 'assets/fonts')).href}/`)
    .replace('%%RUNHEAD%%', runHead.replace(/"/g, '\\"'))
    .replace('%%BOOK%%', BOOK);
  const hlcss = fs.readFileSync(path.join(HERE, 'node_modules/highlight.js/styles/github.css'), 'utf8');
  const mermaid = pathToFileURL(path.join(HERE, 'node_modules/mermaid/dist/mermaid.min.js')).href;
  return `<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8"><title>${esc(runHead)}</title>
<style>${hlcss}</style><style>${css}</style>
<style>:root{--c:${part.color}}</style>
<script src="${mermaid}"></script>
</head><body>
${body}
<script>
  document.fonts.ready.then(async () => {
    mermaid.initialize({ startOnLoad: false, theme: 'base', fontFamily: 'Pretendard',
      themeVariables: { fontFamily: 'Pretendard', fontSize: '15px', primaryColor: '#eef3fc', primaryBorderColor: '${part.color}',
        lineColor: '#7d8595', primaryTextColor: '#1a1e26', clusterBkg: '#f6f7f9', clusterBorder: '#cfd5df' },
      flowchart: { htmlLabels: true, curve: 'basis', padding: 10 } });
    try { await mermaid.run({ querySelector: '.mermaid' }); } catch (e) { document.title = 'MERMAID-ERROR ' + e.message; }
    window.__ready = true;
  });
</script>
</body></html>`;
}

async function buildOne(browser, ch) {
  const ctx = { hid: 0 };
  const marked = makeMarked(ctx);
  let html = marked.parse(fixBold(ch.body.replace(/^\s*# .*\n/, '')));  // 첫 H1은 장 첫 쪽과 겹치므로 뺀다
  // 차례: 번호 붙은 h2
  const toc = [...html.matchAll(/<h2 id="(h\d+)" class="sec"><span class="no">(\d+)<\/span><span>(.*?)<\/span><\/h2>/g)]
    .map((m) => `<li><span class="n">${m[2]}</span><a href="#${m[1]}">${m[3].replace(/<[^>]+>/g, '')}</a></li>`).join('');
  const body = opener(ch.meta).replace('%%TOC%%', toc) + `<main class="chap">${html}</main>`;
  const doc = page(ch.meta, body);
  const name = ch.meta.pdf || path.basename(ch.file, '.md');
  fs.mkdirSync(OUT_HTML, { recursive: true });
  const htmlPath = path.join(OUT_HTML, `${name}.html`);
  fs.writeFileSync(htmlPath, doc);

  const tab = await browser.newPage();
  await tab.goto(pathToFileURL(htmlPath).href, { waitUntil: 'load' });
  await tab.waitForFunction('window.__ready === true', { timeout: 60000 });
  const title = await tab.title();
  if (title.startsWith('MERMAID-ERROR')) throw new Error(`${ch.file}: ${title}`);
  const out = path.join(OUT_PDF, `${name}.pdf`);
  await tab.pdf({ path: out, preferCSSPageSize: true, printBackground: true, outline: true, tagged: true });
  await tab.close();
  console.log(`✓ ${path.relative(ROOT, out)}`);
}

const want = process.argv.slice(2);
const files = fs.readdirSync(CH_DIR).filter((f) => /^\d\d_.*\.md$|^A\d_.*\.md$/.test(f)).sort()
  .filter((f) => !want.length || want.some((w) => f.startsWith(w)));
if (!files.length) { console.error('만들 장이 없습니다'); process.exit(1); }
fs.mkdirSync(OUT_PDF, { recursive: true });
const browser = await puppeteer.launch({ executablePath: CHROME, args: ['--allow-file-access-from-files'] });
try {
  for (const f of files) await buildOne(browser, readChapter(f));
} finally {
  await browser.close();
}
