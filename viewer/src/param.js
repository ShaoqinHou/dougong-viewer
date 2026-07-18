// param.js — 参数 parametric panel: a form that calls the local build API
// (tools/serve.py, GET /api/build) and hands the returned viewer payload to
// main.js. Degrades gracefully when the API server is not running: static
// datasets keep working and only this panel shows the hint.
//
// PRESETS mirrors dougong/assembly.py PUZUO_PRESETS (plus the 偷心 variant
// from scripts/export_all.py) — keep the two in sync.

const PRESETS = {
  4:       { miao: 1, ang: 0, runs: '30',              jixin: 1 },
  5:       { miao: 1, ang: 1, runs: '30,30',           jixin: 1 },
  6:       { miao: 1, ang: 2, runs: '30,30,30',        jixin: 1 },
  7:       { miao: 2, ang: 2, runs: '30,26,26,26',     jixin: 1 },
  8:       { miao: 2, ang: 3, runs: '30,26,26,26,26',  jixin: 1 },
  touxin:  { miao: 1, ang: 1, runs: '30,30',           jixin: 0 },
};

const IDEAL_SLOPE = 3 / 11;   // 理想斜率 (dougong/components/ang.py)
const $ = id => document.getElementById(id);

// Sensible per-jump spacing prefill: mirrors the preset pattern (first jump
// 30 分, upper jumps 26 分 once four or more jumps).
function defaultRuns(jumps) {
  const out = [];
  for (let i = 0; i < jumps; i++) out.push(i === 0 || jumps < 4 ? 30 : 26);
  return out.join(',');
}

function escapeHtml(s) {
  return String(s).replace(/[&<>"]/g, c =>
    ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
}

// Render the verifier report (fit / paths / contacts) readably, bilingual.
function reportHtml(report, errors, heading) {
  let html = `<div class="p-rep-head">${heading}</div>`;
  const rule = (label, ok, items, fmt) => {
    const mark = ok ? '<span class="p-ok">✓</span>' : '<span class="p-bad">✗</span>';
    let rows = '';
    if (!ok && items) {
      const shown = items.slice(0, 6).map(fmt)
        .map(s => `<div class="p-item">${escapeHtml(s)}</div>`).join('');
      const more = items.length > 6
        ? `<div class="p-item">… ${items.length - 6} more 更多</div>` : '';
      rows = shown + more;
    }
    return `<div class="p-rule">${mark} ${label}</div>${rows}`;
  };
  if (report) {
    html += rule('最终贴合 final fit', report.fit.ok, report.fit.clips,
      c => `${c.a} × ${c.b} — ${c.volume} fen³`);
    html += rule('拆装路径 disassembly paths', report.paths.ok, report.paths.issues,
      i => `${i.moving} × ${i.other} @ ${i.distance} fen — ${i.volume} fen³`);
    html += rule('支承接触 support contacts', report.contacts.ok,
      report.contacts.floating, f => `悬空 floating: ${f}`);
  }
  if (errors && errors.length && !report) {
    html += errors.slice(0, 6)
      .map(e => `<div class="p-item">${escapeHtml(e)}</div>`).join('');
  }
  return html;
}

export function initParamPanel({ onPayload } = {}) {
  const status = $('pStatus');

  function setStatus(html, kind) {
    status.dataset.kind = kind || '';
    status.innerHTML = html;
  }

  function serverDown() {
    setStatus(
      `<div class="p-rep-head">⚠ API 服务器未运行 build API unavailable</div>
       <div class="p-item">静态数据集不受影响 · static datasets keep working.<br>
       从项目根目录启动 · start from the project root:<br>
       <code>python tools/serve.py</code></div>`, 'err');
  }

  function fillForm(p) {
    $('pMiao').value = p.miao;
    $('pAng').value = p.ang;
    $('pRuns').value = p.runs;
    $('pJixin').value = String(p.jixin);
    $('pSlope').value = IDEAL_SLOPE.toFixed(4);
    $('pGrade').value = '3';
    $('pFang').value = '150';
  }

  function jumps() {
    return (+$('pMiao').value || 0) + (+$('pAng').value || 0);
  }

  // keep the runs list length in step with 杪+昂 unless the user is editing it
  function syncRuns() {
    const j = jumps();
    if (j >= 1 && j <= 5) $('pRuns').value = defaultRuns(j);
  }

  async function build() {
    const q = new URLSearchParams({
      miao: $('pMiao').value,
      ang: $('pAng').value,
      runs: $('pRuns').value.replace(/\s+/g, ''),
      jixin: $('pJixin').value,
      slope: $('pSlope').value,
      grade: $('pGrade').value,
      fang_length: $('pFang').value,
    });
    if ($('pAllow').checked) q.set('allow_illegal', '1');
    setStatus('生成中 building …', 'busy');
    let res;
    try {
      res = await fetch('/api/build?' + q.toString());
    } catch {
      serverDown();                       // connection refused — no serve.py
      return;
    }
    let data;
    try {
      data = await res.json();
    } catch {
      serverDown();                       // e.g. plain http.server's 404 HTML
      return;
    }
    if (res.status === 400) {
      const vs = (data.violations || [data.error || 'bad parameters'])
        .map(v => `<div class="p-item">${escapeHtml(v)}</div>`).join('');
      setStatus(`<div class="p-rep-head">⚠ 参数无效 invalid parameters (HTTP 400)</div>${vs}`,
        'err');
      return;
    }
    if (!data.ok) {
      setStatus(reportHtml(data.report, data.errors,
        '⚠ 校验未通过，已拒绝 verification failed — rejected (strict mode). ' +
        '勾选 允许非法 allow illegal 以强制加载。'), 'err');
      return;
    }
    if (data.errors && data.errors.length) {
      setStatus(reportHtml(data.report, null,
        `⚠ 已加载，但校验有警告 loaded with ${data.errors.length} verifier warning(s)`),
        'warn');
    } else {
      setStatus(`<div class="p-rep-head"><span class="p-ok">✓</span> 生成成功 built: ` +
        `${escapeHtml(data.payload.meta.name)} — ${data.payload.meta.n_parts} 构件 parts, ` +
        `校验全部通过 all checks clean</div>`, 'ok');
    }
    if (onPayload) onPayload(data.payload, data.report);
  }

  // ---- wiring ---------------------------------------------------------------
  document.querySelectorAll('#param [data-preset]').forEach(b =>
    b.addEventListener('click', () => fillForm(PRESETS[b.dataset.preset])));
  $('pMiao').addEventListener('change', syncRuns);
  $('pMiao').addEventListener('input', syncRuns);
  $('pAng').addEventListener('change', syncRuns);
  $('pAng').addEventListener('input', syncRuns);
  $('pBuild').addEventListener('click', build);
  fillForm(PRESETS[5]);           // default form = 五铺作 preset
}
