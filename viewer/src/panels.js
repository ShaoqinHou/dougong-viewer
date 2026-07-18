// panels.js — DOM panels: part list (with search filter), info panel (dims
// with an optional display-only mm column + support-path section), legend,
// about, verification chip, loading, error surface. No three.js here;
// main.js wires these to the scene.
import { FAMILIES, glossOf, fenToMm } from './glossary.js';
import { followLoad } from './educhain.js';

export const INFO_PROMPT =
  '<h3>斗拱 Dougong</h3><small>点击构件查看详情 · click a part for details</small>';

function el(id) {
  return document.getElementById(id);
}

// ---- part list (search filter) --------------------------------------------

let listParts = [];        // parts of the current dataset, for filtering

// One row per part, install order, with data-part-id for tests/deep links.
// Rows live in #listRows (the fixed sheet head holds the search input).
export function buildPartList(parts, onSelect) {
  listParts = parts;
  const rows = el('listRows');
  rows.innerHTML = '';
  parts.forEach((p, i) => {
    const d = document.createElement('div');
    d.dataset.partId = p.id;
    d.dataset.index = i;
    d.textContent = `${String(p.step).padStart(2, '0')} ${p.name}`;
    d.title = glossOf(p.type);
    d.addEventListener('click', () => onSelect(p.id));
    rows.appendChild(d);
  });
  const q = el('partsearch');
  if (q) q.value = '';                       // new dataset: reset the filter
  applyListFilter('');
}

// View-only filter over the ledger rows: matches hanzi, pinyin (in p.name),
// EN gloss, type and id. Install-order numbering/greying is untouched.
// Returns the match count.
export function applyListFilter(query) {
  const q = String(query || '').trim().toLowerCase();
  const rows = el('listRows');
  let hit = 0;
  for (const d of rows.children) {
    if (d.classList.contains('nomatch')) continue;   // managed below
    const p = listParts[+d.dataset.index];
    const hay = p
      ? `${p.name} ${p.hanzi} ${p.type} ${p.id} ${glossOf(p.type)}`.toLowerCase()
      : d.textContent.toLowerCase();
    const on = !q || hay.includes(q);
    d.style.display = on ? '' : 'none';
    if (on) hit++;
  }
  const cnt = el('partcount');
  if (cnt) cnt.textContent = q ? `${hit} / ${rows.children.length}` : `${rows.children.length}`;
  let empty = rows.querySelector('.nomatch');
  if (q && hit === 0) {
    if (!empty) {
      empty = document.createElement('div');
      empty.className = 'nomatch';
      empty.textContent = '无匹配 no match';
      rows.appendChild(empty);
    }
  } else if (empty) {
    empty.remove();
  }
  return hit;
}

// Highlight the selected row in BOTH directions of sync (list <-> scene).
export function syncListSelection(id) {
  const rows = el('listRows');
  let hit = null;
  for (const d of rows.children) {
    const on = d.dataset.partId === id;
    d.classList.toggle('sel', on);
    if (on) hit = d;
  }
  if (hit) hit.scrollIntoView({ block: 'nearest' });
}

export function setPending(flags) {
  const rows = el('listRows');
  let i = 0;
  for (const d of rows.children) {
    if (d.classList.contains('nomatch')) continue;
    if (i < flags.length) d.classList.toggle('pending', flags[i]);
    i++;
  }
}

// ---- info panel ----------------------------------------------------------

let infoPayload = null;    // current dataset payload (support path, grade)
let mmOn = false;          // display-only mm column toggle
let lastPart = null;       // last rendered part (for re-render on toggle)

export function setInfoPayload(payload) {
  infoPayload = payload;
}

export function getMmMode() {
  return mmOn;
}

export function setMmMode(on) {
  mmOn = !!on;
  el('info').classList.toggle('mm-on', mmOn);
  if (lastPart) renderInfo(lastPart);
}

// Dim keys that are counts/ratios, not lengths — never mm-converted. (JSON
// floats like 30.0 parse as integers in JS, so "is it a count" cannot be told
// from the number type — it must be told from the key.)
const NON_DIM_KEYS = new Set(['jumps', 'slope']);
// Array dim keys whose FIRST element is a count, not a length (卷杀花瓣数).
const COUNT_FIRST_KEYS = new Set(['juansha']);

// mm display for one dims value: lengths convert, counts/ratios stay
// unitless; arrays convert element-wise by the same rule.
function mmText(key, v, grade) {
  if (NON_DIM_KEYS.has(key)) return null;
  if (typeof v === 'number') {
    return String(Math.round(fenToMm(v, grade) * 10) / 10);
  }
  if (Array.isArray(v)) {
    if (v.some(e => Array.isArray(e))) return null;   // nested (notches): skip
    const skip0 = COUNT_FIRST_KEYS.has(key);
    return '[' + v.map((e, i) =>
      (typeof e === 'number' && !(skip0 && i === 0))
        ? Math.round(fenToMm(e, grade) * 10) / 10 : e).join(', ') + ']';
  }
  return null;
}

// Compact bilingual support-path list: follow the load from the part down
// to 栌斗 → 柱 (context). Inferred links dashed/muted, recorded solid —
// the same marking as the edu-mode arcs.
function supportPathHtml(p) {
  if (!infoPayload) return '';
  const r = followLoad(infoPayload, p.id);
  if (!r.nodes.length) return '';
  const byId = new Map(infoPayload.parts.map(q => [q.id, q]));
  const nameOf = n => {
    if (n.ctx === 'column') return '柱 column · 示意';
    if (n.ctx === 'roof') return '屋面 roof · 示意';
    const q = byId.get(n.id);
    return q ? `${q.hanzi} ${q.type} · ${glossOf(q.type)}` : n.id;
  };
  let html = `<div class="spath-title">传力路径 support path ↓</div><div class="spath">`;
  r.nodes.forEach((n, i) => {
    html += `<div class="sp-node${n.ctx ? ' ctx' : ''}">${nameOf(n)}</div>`;
    const l = r.links[i];   // link leaving this node
    if (l) {
      const cls = l.kind === 'graph' ? 'sp-link' : 'sp-link inf';
      const txt = l.kind === 'graph' ? '实测 recorded'
        : l.kind === 'ctx' ? '示意 context' : '推断 inferred';
      html += `<div class="${cls}">↓ ${txt}</div>`;
    }
  });
  html += '</div>';
  return html;
}

export function resetInfo() {
  lastPart = null;
  const info = el('info');
  info.dataset.state = 'empty';
  info.innerHTML = INFO_PROMPT;
}

export function renderInfo(p) {
  lastPart = p;
  const info = el('info');
  info.dataset.state = 'part';
  info.dataset.partId = p.id;
  const en = glossOf(p.type);
  const grade = infoPayload && infoPayload.meta ? infoPayload.meta.grade : 3;
  const dims = Object.entries(p.dims || {})
    .map(([k, v]) => {
      const mm = mmText(k, v, grade);
      return `<tr><td>${k}</td><td>${typeof v === 'number' ? v : JSON.stringify(v)}</td>` +
        `<td class="mm">${mm == null ? '—' : mm}</td></tr>`;
    })
    .join('');
  const src = (p.sources || [])
    .map(s => `<a href="${s.url}" target="_blank">${s.label}</a>`).join('<br>');
  info.innerHTML =
    `<div class="info-head"><h3>${p.hanzi} <span class="en">${p.type}${en ? ` · ${en}` : ''}</span></h3>
       <button id="mmToggle" class="mini${mmOn ? ' on' : ''}"
         title="显示换算 mm display ruler — 分°为准 fen authoritative">分°⇄mm</button></div>
     <div><small>id: ${p.id} · 安装次序 install step ${p.step}${p.note ? ' · ' + p.note : ''}</small></div>
     <div style="margin:6px 0">${p.role}</div>
     ${dims ? `<table><tr><th></th><th>分° fen</th><th class="mm">mm ≈</th></tr>${dims}</table>` : ''}
     <div><small>尺寸单位 dimensions: 分° (fen, 15分 = 1材)<span class="mm-note"> ·
       mm ≈ 显示换算 display ruler — 分°为准 fen authoritative</span></small></div>
     ${supportPathHtml(p)}
     ${src ? `<div style="margin-top:6px">${src}</div>` : ''}`;
}

// ---- verification chip -----------------------------------------------------

// Pure state computation (also used by the e2e hook): meta.verification of a
// static payload, or the build report of an API-built (参数 custom) one.
// Returns { status: 'clean'|'warnings'|'unverified', text, title }.
export function chipState(verification, report) {
  if (verification) {
    const title =
      `fit: ${verification.fit} · paths: ${verification.paths} · contacts: ${verification.contacts}\n` +
      `checked: ${verification.checked} · n=${verification.n_parts}\nscope: ${verification.scope}`;
    return verification.ok
      ? { status: 'clean', text: '校验 CLEAN ✓', title }
      : { status: 'warnings', text: '校验 WARN ⚠', title };
  }
  if (report) {
    const ok = report.fit.ok && report.paths.ok && report.contacts.ok;
    const title =
      `fit: ${report.fit.ok ? 'CLEAN' : report.fit.clips.length + ' clips'} · ` +
      `paths: ${report.paths.ok ? 'CLEAN' : report.paths.issues.length + ' issues'} · ` +
      `contacts: ${report.contacts.ok ? 'supported' : report.contacts.floating.length + ' floating'}\n` +
      `API 参数生成 build report · checked: just now`;
    return ok
      ? { status: 'clean', text: '校验 CLEAN ✓', title }
      : { status: 'warnings', text: '警告 warnings ⚠', title };
  }
  return { status: 'unverified', text: '未校验 unverified',
           title: '无校验信息 no verification data (legacy payload)' };
}

export function setVerification(verification, report) {
  const s = chipState(verification, report);
  const chip = el('vchip');
  chip.textContent = s.text;
  chip.title = s.title;
  chip.dataset.state = s.status;
  return s.status;
}

// ---- legend ---------------------------------------------------------------

export function renderLegend(counts, total) {
  const rows = Object.entries(FAMILIES).map(([k, f]) =>
    `<div class="row${counts[k] ? '' : ' zero'}" data-family="${k}" data-count="${counts[k]}">
       <span class="sw" style="background:${f.css}"></span>${f.zh} ${f.en} ×${counts[k]}
     </div>`).join('');
  el('legend').innerHTML =
    `<div class="legend-title">图例 legend · 共 ${total} 构件</div>${rows}`;
}

// ---- about / edu note ------------------------------------------------------

export function renderAbout(meta) {
  el('about').innerHTML =
    `<h3>${meta.name}</h3><div>${meta.about || ''}</div>
     <div style="margin-top:6px"><small>
     铺作数 = 出跳数 + 3 ｜ ${meta.n_parts} 个独立构件 ｜ 单位：分°（15分 = 1材）<br>
     <a href="../references/REFERENCES.md" target="_blank">全部尺寸来源 references/REFERENCES.md</a><br>
     <a href="https://www.youtube.com/watch?v=n2KIW1PO3DM" target="_blank">灵感来源: 《故宫100》第19集 巧夺天工</a></small></div>`;
}

// ---- loading / error -------------------------------------------------------

export function showLoading(name) {
  const l = el('loading');
  l.querySelector('.msg').textContent = `加载中 loading ${name} …`;
  l.style.display = 'flex';
}

export function hideLoading() {
  el('loading').style.display = 'none';
}

export function showError(key, file) {
  const e = el('error');
  e.innerHTML =
    `<h3>⚠ 数据缺失 dataset missing</h3>
     <p>找不到数据集 <b>${key}</b>（<code>viewer/${file}</code>）。<br>
     Dataset <b>${key}</b> (<code>viewer/${file}</code>) was not found.</p>
     <p>请先在项目根目录运行 · generate it from the project root:<br>
     <code>python scripts/export_all.py</code></p>`;
  e.style.display = 'block';
}

export function hideError() {
  el('error').style.display = 'none';
}
