// 교재 원고 → PDF 세 종류 (장마다)
//   chapters/NN_이름/chapter.yml  장 정보
//   chapters/NN_이름/concept.md   개념 정리  (## C1. 제목)
//   chapters/NN_이름/lab.md       실습       (## 1. 제목, 「> 📘 개념 [C1. 제목](concept.md#…)」 표시)
//
//   pdf/개념정리/       개념 정리만
//   pdf/실습/           실습만 (개념은 번호로 가리킴)
//   pdf/실습과_개념정리/ 가로 A4, 왼쪽 실습 · 오른쪽 그 단계의 개념
//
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

const PARTS = {
  1: { name: '1부 · 기초', color: '#2459c7' },
  2: { name: '2부 · 로그와 보안 관제', color: '#b4531a' },
  3: { name: '3부 · RAG 검색', color: '#0d7c6e' },
  A: { name: '부록', color: '#5b6474' },
};

export const KINDS = {
  concept: { dir: '개념정리', suffix: '개념정리', label: '개념 정리' },
  lab: { dir: '실습', suffix: '실습', label: '실습' },
  side: { dir: '실습과_개념정리', suffix: '실습과_개념정리', label: '실습 + 개념 정리' },
};

const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const stripTags = (s) => s.replace(/<[^>]+>/g, '');
// 코드 글꼴(D2Coding)에서 한 줄이 차지하는 칸 수: 한글·한자·전각·그림 문자는 2칸, 나머지는 1칸 (크롬에서 잰 값)
const WIDE = /[ᄀ-ᅟ①-⓿☀-➿⺀-〾぀-꓏가-힣豈-﫿︰-﹏＀-｠￠-￦\u{1F000}-\u{1FAFF}]/u;
const cols = (s) => [...s].reduce((n, c) => n + (WIDE.test(c) ? 2 : 1), 0);
const fail = (msg) => { throw new Error(msg); };
// 첫 쪽 정보 상자의 하이픈 든 영문 이름(rag-miracl-ko-bm25, --all-extras 등)이 하이픈에서 갈리지 않게 묶는다
const keepWords = (s) => esc(s).replace(/[\w./]+(?:-[\w./]+)+/g, (m) => (m.length > 22 ? m : `<span class="nwt">${m}</span>`));   // 긴 이름은 좁은 상자에서 줄을 늘리므로 그대로

// 제목 속 `코드`는 본문 제목처럼 코드 글꼴로 (차례·개념 번호 표시·카드 제목에서 백틱이 그대로 보이지 않게)
const escTitle = (s) => esc(s).replace(/`([^`]+)`/g, '<code>$1</code>');

// 좁은 카드에서 긴 이름(kibana_sample_data_ecommerce, labs/…/파일)이 낱말 한가운데서 끊기지 않게 _ 와 / 뒤에서 줄을 바꿀 수 있게 한다
const softBreaks = (html) => html.replace(/[A-Za-z0-9_./-]{20,}/g, (m) => m.replace(/([_/])/g, '$1<wbr>'));

// GitHub이 제목에 붙이는 앵커 규칙 (github-slugger 와 같음)
export function ghSlug(text) {
  return text.trim().toLowerCase().replace(/[^\p{L}\p{M}\p{N}\- _]/gu, '').replace(/ /g, '-');
}

// ───────── 원고 읽기 ─────────

// 코드 상자 밖의 「## 」 줄에서 나눈다
function splitH2(md) {
  const lines = md.split('\n');
  const parts = [{ head: null, lines: [] }];
  let fence = null;
  for (const line of lines) {
    const f = line.match(/^(```+|~~~+)/);
    if (f) fence = fence ? (line.startsWith(fence) ? null : fence) : f[1];
    if (!fence && /^## /.test(line)) parts.push({ head: line.slice(3).trim(), lines: [] });
    parts[parts.length - 1].lines.push(line);
  }
  return parts.map((p) => ({ head: p.head, md: p.lines.join('\n') }));
}

const MARK = /^> 📘 개념 (.+)$/;

function readChapter(dir) {
  const base = path.join(CH_DIR, dir);
  const meta = yamlLoad(fs.readFileSync(path.join(base, 'chapter.yml'), 'utf8'));
  const dropH1 = (md) => md.replace(/^\s*# .*\n/, '');
  const conceptMd = dropH1(fs.readFileSync(path.join(base, 'concept.md'), 'utf8'));
  const labMd = dropH1(fs.readFileSync(path.join(base, 'lab.md'), 'utf8'));

  // 개념 절
  const concepts = new Map();
  const cParts = splitH2(conceptMd);
  const cOrder = [];   // 개념 절과, 번호 없는 맺음 절(핵심 정리·확인 질문 등)의 순서
  for (const p of cParts.slice(1)) {
    const m = p.head.match(/^(C\d+)\.\s+(.+)$/);
    if (!m) { cOrder.push({ plain: true, title: p.head, md: p.md }); continue; }
    if (concepts.has(m[1])) fail(`${dir}/concept.md: ${m[1]} 이 두 번 나옵니다`);
    concepts.set(m[1], { id: m[1], title: m[2], slug: ghSlug(p.head), md: p.md, usedIn: [] });
    cOrder.push(concepts.get(m[1]));
  }

  // 실습 절과 개념 표시
  const labs = splitH2(labMd).map((p, i) => {
    const refs = [];
    let fence = null;
    for (const line of p.md.split('\n')) {
      const f = line.match(/^(```+|~~~+)/);
      if (f) fence = fence ? (line.startsWith(fence) ? null : fence) : f[1];
      const m = !fence && line.match(MARK);
      if (!m) continue;
      for (const r of m[1].matchAll(/\[(C\d+)\.\s+([^\]]+)\]\(concept\.md#([^)]+)\)/g)) {
        const c = concepts.get(r[1]) || fail(`${dir}/lab.md: 없는 개념 ${r[1]}`);
        if (r[2].trim() !== c.title) fail(`${dir}/lab.md: ${r[1]} 제목이 다릅니다 — 「${r[2]}」 / concept.md 「${c.title}」`);
        if (r[3] !== c.slug) fail(`${dir}/lab.md: ${r[1]} 링크 앵커가 GitHub과 다릅니다 — #${r[3]} → #${c.slug}`);
        refs.push(r[1]);
      }
    }
    // 나란히 PDF용 조각: 개념 표시 줄마다 새 조각을 시작한다 (바로 앞의 제목 줄은 새 조각으로 옮긴다)
    const chunks = [{ lines: [], refs: [] }];
    fence = null;
    for (const line of p.md.split('\n')) {
      const f = line.match(/^(```+|~~~+)/);
      if (f) fence = fence ? (line.startsWith(fence) ? null : fence) : f[1];
      const m = !fence && line.match(MARK);
      if (m) {
        let cur = chunks[chunks.length - 1];
        const hasBody = cur.lines.some((l) => l.trim() && !/^#{1,6} /.test(l));
        if (hasBody) {
          const carry = [];
          while (cur.lines.length && (!cur.lines[cur.lines.length - 1].trim() || /^#{3,6} /.test(cur.lines[cur.lines.length - 1]))) carry.unshift(cur.lines.pop());
          cur = { lines: carry, refs: [] };
          chunks.push(cur);
        }
        cur.refs.push(...[...m[1].matchAll(/\[(C\d+)\./g)].map((x) => x[1]));
      }
      chunks[chunks.length - 1].lines.push(line);
    }
    const num = p.head && (p.head.match(/^(\d+)\.\s/) || [])[1];
    const label = p.head ? (num ? `${num}절` : p.head) : '첫머리';
    const title = p.head ? p.head.replace(/^\d+\.\s+/, '') : '첫머리(1절 앞)';
    for (const r of refs) concepts.get(r).usedIn.push({ label, title, num, idx: i });
    return { ...p, idx: i, num, label, title, refs, chunks: chunks.map((c) => ({ md: c.lines.join('\n'), refs: c.refs })) };
  });
  for (const c of concepts.values()) if (!c.usedIn.length) fail(`${dir}: 개념 ${c.id} 를 가리키는 실습 절이 없습니다`);

  checkIncludedFiles(dir, conceptMd + '\n' + labMd);
  return { dir, base, meta, concepts, cOrder, labs, conceptIntro: cParts[0].md };
}

// ```python file=labs/… 로 표시한 코드 상자는 레포의 실제 파일과 똑같아야 한다
function checkIncludedFiles(dir, md) {
  for (const m of md.matchAll(/^```\S*[^\n]*\bfile=(\S+)[^\n]*\n([\s\S]*?)^```$/gm)) {
    const fp = path.join(ROOT, m[1]);
    if (!fs.existsSync(fp)) fail(`${dir}: file=${m[1]} 파일이 없습니다`);
    const want = fs.readFileSync(fp, 'utf8').replace(/\n+$/, '');
    const got = m[2].replace(/\n+$/, '');
    if (want !== got) fail(`${dir}: file=${m[1]} 코드 상자 내용이 실제 파일과 다릅니다`);
  }
}

// ───────── 마크다운 → HTML ─────────
const ALERTS = {
  NOTE: ['note', '참고'], TIP: ['tip', '팁'], IMPORTANT: ['important', '중요'],
  WARNING: ['warning', '주의'], CAUTION: ['caution', '위험'],
};

function makeMarked(ctx) {
  return new Marked({
    gfm: true,
    renderer: {
      heading({ tokens, depth }) {
        const inner = this.parser.parseInline(tokens);
        const id = `${ctx.prefix}h${++ctx.hid}`;
        if (depth === 2) {
          const n = inner.match(/^(C?\d+)\.\s+/);
          if (n) return `<h2 id="${id}" class="sec"><span class="no">${n[1]}</span><span class="sr">. </span><span>${inner.slice(n[0].length)}</span></h2>\n`;
          return `<h2 id="${id}" class="sec plain">${inner}</h2>\n`;
        }
        return `<h${depth} id="${id}">${inner}</h${depth}>\n`;
      },
      codespan({ text }) {   // 코드 속 낱말(인덱스 이름·옵션 등)은 하이픈에서 줄이 갈리지 않게 낱말마다 한 덩어리로 묶는다 (빈칸에서만 줄을 나눔)
        return `<code>${text.split(/( +)/).map((w) => (/^ +$/.test(w) || w.length > 40 || !/-/.test(w) ? esc(w) : `<span class="nw${w.length > 22 ? ' l' : ''}">${esc(w)}</span>`)).join('')}</code>`;
      },
      code({ text, lang }) {
        const info = (lang || '').trim();
        const [l, ...rest] = info.split(/\s+/);
        const file = (info.match(/\bfile=(\S+)/) || [])[1];
        const label = rest.filter((w) => !w.startsWith('file=')).join(' ');
        if (l === 'mermaid') return `<figure class="diagram"><pre class="mermaid">${esc(text)}</pre></figure>\n`;
        const hl = { bat: 'dos', dotenv: 'ini', env: 'ini' }[l] || l;
        const known = hl && !['dos', 'bash', 'sh'].includes(hl) && hljs.getLanguage(hl);   // 셸 명령은 단색 (OS끼리 같게)
        const body = known ? hljs.highlight(text, { language: hl, ignoreIllegals: true }).value : esc(text);
        const tag = label ? `<span class="os os-${label.toLowerCase().replace(/[^a-z]/g, '')}">${esc(label)}</span>` : '';
        const head = file ? `<div class="file"><span>파일</span>${esc(file)}</div>` : '';
        const kind = l === 'text' || !l ? 'out' : 'src';
        const long = text.split('\n').length > 24 ? ' long' : '';   // 긴 상자는 쪽을 넘겨 이어지게 (앞 쪽에 큰 빈칸이 남지 않게)
        // PDF에서 복사해 붙이는 상자(file= 없는 명령·요청·코드 조각)는 한 줄이 접히면 복사했을 때 깨진다.
        // 가장 긴 줄의 칸 수를 --cols로 넘기면 CSS가 상자 너비에 맞춰 글자를 줄인다.
        // Dev Tools 요청은 JSON 본문이 띄어쓰기 자리에서 접혀도 그대로 동작하므로, 요청 줄(GET·PUT …)과
        // 띄어쓰기가 든 문자열 값이 있는 줄(문자열 안에서 접히면 요청이 깨짐)만 센다.
        // 첫 줄은 오른쪽 위 꼬리표(Windows·macOS·Kibana)에 가리지 않도록 꼬리표 자리만큼 더 센다.
        let fit = 0;
        if (!file && kind === 'src') {
          const lines = text.split('\n');
          const risky = (s) => /^(GET|POST|PUT|DELETE|HEAD|PATCH) /.test(s) || /"[^"\n]* [^"\n]*"/.test(s);
          const tagCols = label ? Math.ceil(cols(label) * 1.1) + 5 : 0;
          fit = Math.max(0, ...lines.map((s, i) => (['http', 'json'].includes(l) && !risky(s) ? 0 : cols(s)) + (i === 0 ? tagCols : 0)));
        }
        const style = fit > 60 ? ` style="--cols:${fit}"` : '';
        return `<div class="code ${kind}${file ? ' has-file' : ''}${long}"${style}>${head}${tag}<pre><code>${hangLines(body, text)}</code></pre></div>\n`;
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
      image({ href, text, title }) {
        const abs = pathToFileURL(path.join(ctx.base, href)).href;
        const w = /^\d+%$/.test(title || '') ? ` style="max-width:${title}"` : '';   // ![설명](그림.png "55%") → 너비 제한
        return `<figure class="img"><img src="${abs}" alt="${esc(text)}"${w}><figcaption>${esc(text)}</figcaption></figure>`;
      },
      link({ href, tokens }) {
        const inner = this.parser.parseInline(tokens);
        let url = href;
        if (!/^[a-z]+:/i.test(href) && !href.startsWith('#')) {
          const rel = path.relative(ROOT, path.resolve(ctx.base, href.split('#')[0]));
          url = `${REPO}/${fs.existsSync(path.join(ROOT, rel)) && fs.statSync(path.join(ROOT, rel)).isDirectory() ? 'tree' : 'blob'}/main/${rel}`;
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
        return text
          .replace(/<details>\s*<summary>(.*?)<\/summary>/g, '<div class="answer"><div class="answer-t">$1</div>')
          .replace(/<\/details>/g, '</div>');
      },
    },
  });
}

// 한글 바로 앞뒤의 **굵게**는 CommonMark가 닫지 못하는 경우가 있어 직접 바꾼다
function fixBold(src) {
  return src.split(/(```[\s\S]*?```)/g).map((p, i) => {
    if (i % 2) return p;
    const codes = [];
    const held = p.replace(/`[^`\n]+`/g, (m) => `\u0000${codes.push(m) - 1}\u0000`);   // 코드 표시는 잠시 빼 두고
    return held.replace(/^(?!\s*<).*$/gm, (ln) => ln.replace(/(?<!~)~(?!~)/g, '\\~'))   // 1~6장 같은 범위가 취소선이 되지 않게 (날 HTML 줄은 그대로: 거기선 \~가 그대로 찍힘)
      .replace(/\*\*(?=\S)([^*\n]+?)(?<=\S)\*\*/g, '<strong>$1</strong>')                // **…`코드`…** 도 굵게
      .replace(/\u0000(\d+)\u0000/g, (_, n) => codes[n]);
  }).join('');
}

// HTML 조각을 맨 위 단계의 요소들로 나눈다 (요소 사이의 빈칸은 버림)
const VOID = new Set(['br', 'img', 'input', 'hr', 'wbr', 'meta', 'link', 'col', 'source']);
function topBlocks(html) {
  const out = []; let depth = 0, start = -1;
  for (const m of html.matchAll(/<(\/?)([a-zA-Z][a-zA-Z0-9]*)\b[^>]*?(\/?)>/g)) {
    const [tag, close, name, self] = m; const n = name.toLowerCase();
    if (VOID.has(n) || self) { if (depth === 0) out.push(tag); continue; }
    if (!close) { if (depth === 0) start = m.index; depth++; }
    else { depth--; if (depth === 0) out.push(html.slice(start, m.index + tag.length)); }
  }
  return out;
}
const isLong = (b) => /^<(div class="code[^"]*\blong|table class="[^"]*\blong)/.test(b);
// 머리(카드 제목·풀이 제목)와 첫 덩어리를 쪽 경계에서 나뉘지 않는 한 덩어리로 묶는다.
// 첫 덩어리가 문단이면 그다음 덩어리(표·코드·그림)까지 묶어, 머리와 한두 줄만 쪽 끝에 남지 않게 한다. 한 쪽에 들어가지 않는 긴 상자·표는 묶지 않는다.
const shortCode = (b) => /^<div class="code/.test(b) && !isLong(b) && (b.match(/class="ln"/g) || []).length <= 3;
// 목록이면 첫 항목만 떼어 머리와 묶고, 나머지 항목은 이어지는 번호로 새 목록에 둔다 (두 자리 번호의 들여쓰기는 원래 목록 기준)
const simpleItem = (li) => !/<(div|pre|table|figure|ol|ul)\b/.test(li.replace(/^<li[^>]*>/, ''));
const simpleList = (b) => topBlocks(b.replace(/^<(ol|ul)[^>]*>|<\/(ol|ul)>$/g, '')).every(simpleItem);
function splitFirstItem(list) {
  // 항목이 셋 이상이면 앞의 두 항목을, 아니면 첫 항목을 뗀다
  const m = list.match(/^<(ol|ul)((?:\s[^>]*)?)>([\s\S]*)<\/\1>$/);
  if (!m) return null;
  const [, tag, attrs, inner] = m;
  const items = topBlocks(inner);
  if (items.length < 2 || items.some((x) => !x.startsWith('<li'))) return null;
  if (!simpleItem(items[0])) return null;   // 안에 상자·표가 든 항목은 떼어 끌어오지 않는다
  const start = Number((attrs.match(/start="(\d+)"/) || [])[1] || 1);
  const wide = tag === 'ol' && start + items.length - 1 >= 10 ? ' style="padding-left: 26px"' : '';
  const base = attrs.replace(/\s*start="\d+"/, '');
  const startA = tag === 'ol' && start !== 1 ? ` start="${start}"` : '';
  const n = items.length >= 3 && simpleItem(items[1]) ? 2 : 1;
  const startB = tag === 'ol' ? ` start="${start + n}"` : '';
  return [`<${tag}${base}${startA} class="split-a"${wide}>${items.slice(0, n).join('\n')}</${tag}>`, `<${tag}${base}${startB} class="split-b"${wide}>${items.slice(n).join('\n')}</${tag}>`];
}
// 코드 상자가 화면에서 차지할 줄 수(넘쳐 접히는 줄 포함)
function codeRows(b) {
  const cols = Number((b.match(/--cols:(\d+)/) || [])[1] || 0);
  const lines = b.split('<span class="ln"').slice(1);
  let rows = 0;
  for (const l of lines) {
    const ind = Number((l.match(/^ style="--i:(\d+)"/) || [])[1] || 0);
    const t = l.replace(/<[^>]+>/g, '').replace(/&(amp|lt|gt|quot|#39);/g, '_');
    const w = [...t].reduce((n, c) => n + (/[\u1100-\u11ff\u3000-\u9fff\uac00-\ud7af\uff00-\uffef]/.test(c) ? 2 : 1), 0);
    rows += cols && w > cols ? 1 + Math.ceil((w - cols) / Math.max(10, cols - ind - 6)) : 1;
  }
  return rows;
}
// 긴 상자라도 머리·문단과 함께 한 쪽(단)에 들어갈 만하면 묶는다
// 쪽을 넘겨 이어지는 긴 코드 상자·긴 표는 통째로 끌어오지 않는다(통째로 넘어가면 앞 쪽이 크게 빈다)
const fitsKeep = (b) => !isLong(b);
// 그 대신 긴 상자·표의 첫 몇 줄이 들어갈 자리를 묶음 끝에 잡아 둔다: 자리가 없으면 제목·문단도 다음 쪽으로 함께 간다
const reserveFor = (b) => (b && !fitsKeep(b) ? (/^<table/.test(b) ? 150 : 100) : 0);
const isList = (b) => /^<(ol|ul)\b/.test(b);
// 제목과 함께 끌어올 수 있는 덩어리: 문단·목록·코드·표·그림·짧은 알림 (풀이 상자처럼 큰 덩어리는 끌어오지 않는다)
const smallBlock = (b) => /^<(p|ol|ul|div class="code|table|figure)\b/.test(b) || (/^<(blockquote|aside)\b/.test(b) && b.replace(/<[^>]+>/g, '').length < 600);
function keepHead(head, body, strict = false) {
  const bl = topBlocks(body);
  // 맨 앞의 소제목은 그 아래 내용과 떨어지지 않게 함께 묶는다
  let k = 0;
  while (k < bl.length - 1 && /^<h[2-6]\b/.test(bl[k])) k++;
  if (k >= bl.length || !fitsKeep(bl[k]) || (strict && !smallBlock(bl[k]))) return k || reserveFor(bl[k]) ? keepWrap(head, bl, k, body) : head + body;
  if (isList(bl[k])) {
    const sp = splitFirstItem(bl[k]);
    if (sp) bl.splice(k, 1, ...sp);
    else if (!simpleList(bl[k])) return k ? keepWrap(head, bl, k, body) : head + body;   // 상자가 든 목록은 끌어오지 않는다
  }
  const first = bl[k++];
  // 문단 다음이 목록이면 목록의 앞 항목까지 묶는다
  if (first.startsWith('<p') && k < bl.length && isList(bl[k])) {
    const sp = splitFirstItem(bl[k]);
    if (sp) { bl.splice(k, 1, ...sp); return keepWrap(head, bl, k + 1, body); }
  }
  // 첫 덩어리가 문단·짧은 명령 상자·목록 앞 항목이면 그다음 덩어리(결과·표·코드)까지 묶는다
  if ((first.startsWith('<p') || shortCode(first) || isList(first)) && k < bl.length && fitsKeep(bl[k]) && !isList(bl[k]) && (!strict || smallBlock(bl[k]))) k++;
  return keepWrap(head, bl, k, body);
}
function keepWrap(head, bl, k, body) {
  // 묶음이 문단·제목으로 끝날 때만 다음 긴 덩어리의 첫 조각 자리를 잡는다 (상자·표로 끝나면 이미 덩어리가 끝난 것)
  const last = k ? bl[k - 1] : topBlocks(head).pop() || '';
  const r = /^<(p|h[2-6]|ol|ul|div class="(cref|answer-t|ccard-h))\b/.test(last) ? reserveFor(bl[k]) : 0;
  const spacer = r ? `<div class="reserve" style="height:${r}px;margin-bottom:-${r}px"></div>` : '';
  const out = `<div class="keep">${head}${bl.slice(0, k).join('')}${spacer}</div>${bl.slice(k).join('\n')}`;
  const text = (h) => h.replace(/<[^>]+>/g, '').replace(/\s+/g, '');
  if (text(out) !== text(head + body)) throw new Error('머리 묶기에서 글자가 빠졌습니다: ' + text(head).slice(0, 30));   // 요소 밖 글자가 있으면 멈춘다
  return out;
}
// 제목만(또는 제목과 한두 줄만) 쪽 끝에 남지 않게, 제목마다 그 아래 첫 덩어리(문단이면 그다음 상자·표까지)와 묶는다
// 한 문단 전체가 굵은 글씨인 짧은 줄(원고의 **소제목**)도 제목처럼 아래 덩어리와 묶는다
const isHeading = (b) => /^<h[2-5]\b/.test(b) || /^<p><strong>[^<]{1,40}<\/strong><\/p>$/.test(b);
const headPart = (b) => isHeading(b) || /^<div class="cref"/.test(b) || /^<p class="used-in"/.test(b);
function keepHeadings(html) {
  const bl = topBlocks(html), out = [];
  let i = 0;
  while (i < bl.length) {
    if (!isHeading(bl[i])) { out.push(bl[i++]); continue; }
    let j = i;
    while (j < bl.length && headPart(bl[j])) j++;
    let e = j;
    while (e < bl.length && !isHeading(bl[e])) e++;
    out.push(j < e ? keepHead(bl.slice(i, j).join('\n'), bl.slice(j, e).join('\n'), true) : bl.slice(i, j).join('\n'));
    i = e;
  }
  const text = (h) => h.replace(/<[^>]+>/g, '').replace(/\s+/g, '');
  if (text(out.join('')) !== text(html)) throw new Error('제목 묶기에서 글자가 빠졌습니다');
  return out.join('\n');
}
function keepAnswers(html) {
  // 풀이 상자는 여는 줄과 닫는 줄이 따로 나오므로, 완성된 HTML에서 상자마다 안쪽을 찾아 묶는다
  return html.replace(/<div class="answer"><div class="answer-t">([\s\S]*?)<\/div>/g, '\u0001$1\u0002').split('\u0001').map((part, i) => {
    if (i === 0) return part;
    const [title, after] = part.split('\u0002');
    // 상자 안쪽 = 상자를 닫는 </div>까지 (안쪽의 div 짝을 맞춰 찾는다)
    let depth = 1, end = -1;
    for (const m of after.matchAll(/<(\/?)div\b[^>]*>/g)) {
      depth += m[1] ? -1 : 1;
      if (depth === 0) { end = m.index; break; }
    }
    const inner = after.slice(0, end), rest = after.slice(end);
    return `<div class="answer">${keepHead(`<div class="answer-t">${title}</div>`, keepHeadings(inner))}${rest}`;
  }).join('');
}

function render(md, ctx) {
  return keepAnswers(makeMarked(ctx).parse(fixBold(md)))
    .replace(/<table>(\s*<thead>\s*<tr>\s*<th[^>]*>(?:증상|명령)<\/th>)/g, '<table class="wide1">$1')   // 첫 칸이 긴 표
    .replace(/<table( class="[^"]*")?>([\s\S]*?<\/table>)/g, (m, cls, rest) =>              // 줄이 많은 표는 쪽을 넘겨 이어지게
      (rest.match(/<tr>/g) || []).length > 5 ? `<table class="${((cls || '').replace(/ class="|"/g, '') + ' long').trim()}">${rest}` : m);
}

// 개념 표시 줄을 바꾼다. mode: 'chip' (실습 PDF) | 'drop' (나란히 PDF)
function replaceMarks(md, ch, mode) {
  let fence = null;
  return md.split('\n').map((line) => {
    const f = line.match(/^(```+|~~~+)/);
    if (f) fence = fence ? (line.startsWith(fence) ? null : fence) : f[1];
    if (fence || !MARK.test(line)) return line;
    if (mode === 'drop') return '';
    const ids = [...line.matchAll(/\[(C\d+)\./g)].map((m) => m[1]);
    const chips = ids.map((id) => `<span class="cchip"><b>${id}</b>${escTitle(ch.concepts.get(id).title)}</span>`).join('');
    return `<div class="cref"><span class="cref-t">📘 개념 정리</span>${chips}</div>`;
  }).join('\n');
}

// ───────── 쪽 ─────────
function opener(ch, kind, tocItems) {
  const { meta } = ch;
  const part = PARTS[meta.part] || PARTS[1];
  const k = KINDS[kind];
  const goalList = (g) => `<ol class="op-goals">${(g || []).map((x) => `<li>${esc(x)}</li>`).join('')}</ol>`;
  const goalsHtml = kind === 'concept' ? `<div class="op-label">이 장에서 이해할 것</div>${goalList(meta.concept_goals)}`
    : kind === 'lab' ? `<div class="op-label">이 장에서 할 것</div>${goalList(meta.lab_goals)}`
    : `<div class="op-goals2"><div><div class="op-label">이 장에서 할 것</div>${goalList(meta.lab_goals)}</div><div><div class="op-label">이 장에서 이해할 것</div>${goalList(meta.concept_goals)}</div></div>`;
  const chips = [
    meta.prereq && `<div><b>먼저 볼 장</b><span>${keepWords(meta.prereq)}</span></div>`,
    kind !== 'concept' && meta.lab && `<div><b>실습 코드</b><span><code>${esc(meta.lab)}</code></span></div>`,
    meta.data && `<div><b>사용 데이터</b><span>${softBreaks(keepWords(meta.data))}</span></div>`,
  ].filter(Boolean).join('');
  const how = {
    concept: '실습에서 하는 일의 「왜」와 「무엇」을 모았습니다. 각 절 제목 아래에 이 개념을 쓰는 실습 단계가 적혀 있습니다.',
    lab: '따라 할 순서만 모았습니다. 📘 표시는 그 단계와 관련된 개념 정리 번호입니다. 개념 정리 PDF나 「실습 + 개념 정리」 PDF에서 찾아볼 수 있습니다.',
    side: '왼쪽은 따라 할 실습, 오른쪽은 그 부분에서 알아 둘 개념입니다. 앞에서 이미 나온 개념은 번호·제목과 처음 설명한 절만 다시 적었습니다.',
  }[kind];
  const toc = tocItems.map((t) => `<li><span class="n">${esc(t.no)}</span><a href="#${t.id}">${escTitle(t.title)}</a></li>`).join('');
  return `
<section class="opener">
  <div class="op-band">
    <div class="op-kicker">${esc(part.name)} · ${esc(BOOK)}</div>
    <div class="op-num">${String(meta.chapter).padStart(2, '0')}</div>
    <div class="op-kind">${esc(k.label)}</div>
    <h1 class="op-title">${esc(meta.title)}</h1>
    <p class="op-sub">${esc(meta.subtitle || '')}</p>
  </div>
  <p class="op-how">${esc(how)}</p>
  ${goalsHtml}
  ${chips ? `<div class="op-info">${chips}</div>` : ''}
  <div class="op-label">차례</div>
  <ol class="op-toc">${toc}</ol>
</section>`;
}

function page(ch, kind, body) {
  const part = PARTS[ch.meta.part] || PARTS[1];
  const runHead = `${ch.meta.chapter}장 · ${ch.meta.title} · ${KINDS[kind].label}`;
  const css = fs.readFileSync(path.join(HERE, 'textbook.css'), 'utf8')
    .replaceAll('url(\'fonts/', `url('${pathToFileURL(path.join(HERE, 'assets/fonts')).href}/`)
    .replaceAll('%%RUNHEAD%%', runHead.replace(/"/g, '\\"'))
    .replaceAll('%%BOOK%%', BOOK);
  const hlcss = fs.readFileSync(path.join(HERE, 'node_modules/highlight.js/styles/github.css'), 'utf8');
  const mermaid = pathToFileURL(path.join(HERE, 'node_modules/mermaid/dist/mermaid.min.js')).href;
  return `<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8"><title>${esc(runHead)}</title>
<style>${hlcss}</style><style>${css}</style>
<style>:root{--c:${part.color}}</style>
<script src="${mermaid}"></script>
<script>mermaid.initialize({ startOnLoad: false });   // 곧바로 끈다: 켜 두면 mermaid가 load 때 기본 테마로 첫 그림을 먼저 그려 버린다</script>
</head><body class="k-${kind}">
${body}
<script>
  document.fonts.ready.then(async () => {
    const cfg = { startOnLoad: false, theme: 'base', fontFamily: 'Pretendard',
      themeVariables: { fontFamily: 'Pretendard', fontSize: '15px', primaryColor: '#eef3fc', primaryBorderColor: '${part.color}',
        lineColor: '#7d8595', primaryTextColor: '#1a1e26', clusterBkg: '#f6f7f9', clusterBorder: '#cfd5df' },
      flowchart: { htmlLabels: true, curve: 'basis', padding: 10 } };
    try {
      mermaid.initialize(cfg);
      // 그림을 하나씩 그린다 (순서도 sequenceDiagram은 맨 나중에)
      const els = [...document.querySelectorAll('.mermaid')];
      const seq = (el) => /^\s*sequenceDiagram/.test(el.textContent);
      for (const el of [...els.filter((e) => !seq(e)), ...els.filter(seq)]) await mermaid.run({ nodes: [el] });
      // mermaid가 점선 선의 무늬를 「실선 + 끝 2단위 틈」으로 잘못 계산하는 때가 있어, 무늬가 짧은 점선은 2단위 점선으로 맞춘다
      document.querySelectorAll('path.edge-pattern-dotted').forEach((p) => { if (getComputedStyle(p).strokeDasharray.split(',').length < 6) p.style.strokeDasharray = '2 2'; });
      const isBad = (f) => { const g = f.querySelector('svg'); return !g || !g.getAttribute('viewBox'); };
      for (let i = 0; i < 30 && [...document.querySelectorAll('figure.diagram')].some(isBad); i++) await new Promise((r) => setTimeout(r, 100));   // 크기 계산이 늦게 끝나는 그림을 기다린다
      const bad = [...document.querySelectorAll('figure.diagram')].filter(isBad);
      if (bad.length) document.title = 'MERMAID-ERROR 그림이 제대로 그려지지 않았습니다: ' + bad.map((f) => f.textContent.trim().slice(0, 50) + ' / ' + (f.querySelector('svg')?.outerHTML.slice(0, 80) || 'svg 없음')).join(' | ');
    } catch (e) { document.title = 'MERMAID-ERROR ' + e.message; }
    window.__ready = true;
  });
</script>
</body></html>`;
}

const usedLine = (c) => `<p class="used-in">실습에서 쓰는 곳 · ${c.usedIn.map((u) => esc(u.label === '첫머리' ? u.title : u.num ? `${u.label} ${u.title}` : u.label)).join(' · ')}</p>`;

function conceptBody(ch) {
  const ctx = { hid: 0, prefix: 'c', base: ch.base };
  const toc = [];
  let html = render(ch.conceptIntro, ctx);
  for (const c of ch.cOrder) {
    const h = render(c.md, ctx);
    const id = h.match(/id="([^"]+)"/)[1];
    toc.push({ no: c.plain ? '·' : c.id, title: c.title, id });
    html += c.plain ? h : h.replace(/(<\/h2>\n)/, `$1${usedLine(c)}`);
  }
  return opener(ch, 'concept', toc) + `<main class="chap">${keepHeadings(html)}</main>`;
}

function labBody(ch) {
  const ctx = { hid: 0, prefix: 'l', base: ch.base };
  const toc = [];
  let html = '';
  for (const s of ch.labs) {
    const h = render(replaceMarks(s.md, ch, 'chip'), ctx);
    if (s.head) toc.push({ no: s.num || '·', title: s.title, id: h.match(/id="([^"]+)"/)[1] });
    html += h;
  }
  return opener(ch, 'lab', toc) + `<main class="chap">${keepHeadings(html)}</main>`;
}

function sideBody(ch) {
  const ctx = { hid: 0, prefix: 's', base: ch.base };
  const toc = [];
  const shown = new Map();
  let html = '';
  for (const s of ch.labs) {
    s.chunks.forEach((k, ki) => {
      const left = keepHeadings(render(replaceMarks(k.md, ch, 'drop'), ctx));
      if (ki === 0 && s.head) toc.push({ no: s.num || '·', title: s.title, id: left.match(/id="([^"]+)"/)[1] });
      const figs = [];
      const cards = k.refs.map((id) => {
        const c = ch.concepts.get(id);
        if (shown.has(id)) {
          return `<div class="ccard again"><div class="ccard-h"><b>${id}</b>${escTitle(c.title)}</div><p>앞의 ${esc(shown.get(id))} 오른쪽에서 이미 설명했습니다.</p></div>`;
        }
        shown.set(id, s.label);
        let body = render(c.md.replace(/^## .*\n/, ''), ctx);
        // 그림은 좁은 칸에서 글자가 너무 작아지므로, 카드에는 안내만 두고 이 줄 아래 전체 너비로 옮긴다
        body = body.replace(/<figure class="diagram">[\s\S]*?<\/figure>/g, (fig) => {
          figs.push(fig.replace('<figure class="diagram">', `<figure class="diagram wide"><figcaption class="fig-from"><b>${id}</b>${escTitle(c.title)} 그림</figcaption>`));
          return `<p class="fig-note">▼ 그림은 왼쪽 실습의 이 부분이 끝나는 곳에 크게 실었습니다.</p>`;
        });
        return `<div class="ccard">${keepHead(`<div class="ccard-h"><b>${id}</b>${escTitle(c.title)}</div>`, keepHeadings(body))}</div>`;
      }).join('');
      const cls = ['pair', k.refs.length ? '' : 'solo', ki ? 'cont' : ''].filter(Boolean).join(' ');
      html += `<section class="${cls}"><div class="lab-col">${left}</div>${k.refs.length ? `<aside class="concept-col"><div class="concept-col-t">📘 개념 정리</div>${cards}</aside>` : ''}</section>`;
      if (figs.length) html += `<div class="pair-figs">${figs.join('')}</div>`;
    });
  }
  return opener(ch, 'side', toc) + `<main class="chap">${html}</main>`;
}

async function toPdf(browser, ch, kind, body) {
  const k = KINDS[kind];
  const name = `${String(ch.meta.chapter).padStart(2, '0')}_${ch.meta.name}_${k.suffix}`;
  fs.mkdirSync(path.join(OUT_HTML, k.dir), { recursive: true });
  const htmlPath = path.join(OUT_HTML, k.dir, `${name}.html`);
  fs.writeFileSync(htmlPath, page(ch, kind, body));
  const tab = await browser.newPage();
  await tab.goto(pathToFileURL(htmlPath).href, { waitUntil: 'load' });
  await tab.waitForFunction('window.__ready === true', { timeout: 60000 });
  const title = await tab.title();
  if (title.startsWith('MERMAID-ERROR')) fail(`${ch.dir} ${kind}: ${title}`);
  fs.mkdirSync(path.join(OUT_PDF, k.dir), { recursive: true });
  const out = path.join(OUT_PDF, k.dir, `${name}.pdf`);
  // 묶음 끝에 잡아 둔 자리(.reserve)를, 인쇄 폭에서 잰 「다음 상자·표의 첫 조각」 높이로 맞춘다
  // (표는 머리행과 앞의 두 행, 코드 상자는 첫 세 줄까지 — 이만큼 자리가 없으면 제목·문단도 다음 쪽으로 함께 간다)
  await tab.setViewport({ width: Math.floor((kind === 'side' ? 271 : 176) * 96 / 25.4), height: 1000 });
  await tab.emulateMediaType('print');
  await tab.evaluate(() => document.querySelectorAll('.reserve').forEach((r) => {
    const next = r.parentElement.nextElementSibling;
    if (!next) return;
    const top = next.getBoundingClientRect().top;
    let bottom = top + 100;
    if (next.tagName === 'TABLE') {
      const rows = [...(next.tBodies[0]?.rows || [])].slice(0, 2);
      if (rows.length) bottom = rows[rows.length - 1].getBoundingClientRect().bottom;
    } else {
      const lg = next.querySelector('.lg');
      if (lg) bottom = lg.getBoundingClientRect().bottom;
    }
    const h = Math.ceil(bottom - top + parseFloat(getComputedStyle(next).marginTop || '0') + 14);
    r.style.height = `${h}px`; r.style.marginBottom = `-${h}px`;
  }));
  await tab.pdf({ path: out, preferCSSPageSize: true, printBackground: true, outline: true, tagged: true });
  // 쪽 폭을 넘는 표·상자가 있으면 크롬이 PDF 전체를 줄여 찍으므로(글자가 작아지고 잘림) 인쇄 폭으로 다시 재어 막는다
  const width = Math.floor((kind === 'side' ? 271 : 176) * 96 / 25.4);   // 쪽 폭 − 좌우 여백 (textbook.css @page)
  await tab.setViewport({ width, height: 1000 });
  await tab.emulateMediaType('print');
  const wide = await tab.evaluate((w) => [...document.querySelectorAll('main *')]
    .filter((el) => el.getBoundingClientRect().right > w + 1 && !(el.parentElement.getBoundingClientRect().right > w + 1))
    .map((el) => `${el.tagName.toLowerCase()} 「${el.textContent.trim().replace(/\s+/g, ' ').slice(0, 40)}」`), width);
  await tab.close();
  if (wide.length) { fs.rmSync(out); fail(`${ch.dir} ${kind}: 쪽 폭을 넘는 요소가 있어 PDF가 줄어듭니다 — ${wide.slice(0, 3).join(', ')}`); }
  console.log(`✓ ${path.relative(ROOT, out)}`);
}

// 코드 줄이 상자 폭을 넘어 접히면 넘어간 조각(주석·문자열)이 다음 줄 맨 앞에서 시작해 코드처럼 보인다.
// 줄마다 블록(.ln)으로 감싸고 그 줄의 들여쓰기 칸 수를 --i로 넘기면, CSS가 접힌 부분을 그 줄보다 여섯 칸 더 들여 이어 준다.
// 강조 표시(span)가 여러 줄에 걸치면(여러 줄 문자열 등) 줄 끝에서 닫고 다음 줄 앞에서 다시 연다.
function hangLines(html, raw) {
  const rawLines = raw.split('\n');
  const htmlLines = html.split('\n');
  if (rawLines.length !== htmlLines.length) throw new Error('코드 줄 수가 강조 결과와 다릅니다');
  const open = [];
  const out = htmlLines.map((h, i) => {
    const prefix = open.join('');
    for (const m of h.matchAll(/<span[^>]*>|<\/span>/g)) {
      if (m[0] === '</span>') open.pop(); else open.push(m[0]);
    }
    const indent = rawLines[i].match(/^ */)[0].length;
    return `<span class="ln" style="--i:${indent}">${prefix}${h}${'</span>'.repeat(open.length)}</span>`;
  });
  // 상자가 쪽을 넘을 때 앞뒤에 글자가 있는 줄이 세 줄 이상 남도록, 첫 세 줄과 끝 세 줄(빈 줄은 세지 않음)을 한 덩어리로 묶는다.
  // (줄마다 break-after를 거는 방식은 Chrome이 지키지 않는 곳이 있었다)
  const filled = rawLines.map((l) => l.trim() !== '');
  let head = 0, seen = 0;
  while (head < out.length && seen < 3) seen += filled[head++] ? 1 : 0;
  let tail = out.length; seen = 0;
  while (tail > head && seen < 3) seen += filled[--tail] ? 1 : 0;
  if (tail <= head) return `<span class="lg">${out.join('')}</span>`;
  return `<span class="lg">${out.slice(0, head).join('')}</span>${out.slice(head, tail).join('')}<span class="lg">${out.slice(tail).join('')}</span>`;
}

const want = process.argv.slice(2);
const dirs = fs.readdirSync(CH_DIR).filter((d) => /^(\d\d|A\d)_/.test(d) && fs.existsSync(path.join(CH_DIR, d, 'chapter.yml'))).sort()
  .filter((d) => !want.length || want.some((w) => d.startsWith(w)));
if (!dirs.length) { console.error('만들 장이 없습니다'); process.exit(1); }
const chapters = dirs.map(readChapter);   // 검사부터 모두 통과해야 PDF를 만든다
const browser = await puppeteer.launch({ executablePath: CHROME, args: ['--allow-file-access-from-files'] });
try {
  for (const ch of chapters) {
    await toPdf(browser, ch, 'concept', conceptBody(ch));
    await toPdf(browser, ch, 'lab', labBody(ch));
    await toPdf(browser, ch, 'side', sideBody(ch));
  }
} finally {
  await browser.close();
}
