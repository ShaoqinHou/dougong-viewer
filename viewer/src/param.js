// Parametric build panel. The browser never decides that a proposal is safe:
// /api/build runs the same full audit as release exports, then either rejects
// it or returns an explicitly unsafe payload when the user opts in.

export const PRESETS = {
  4: { miao: 0, ang: 1, runs: '30', innerRuns: '30', slope: 3 / 5 },
  5: { miao: 1, ang: 1, runs: '30,30', innerRuns: '30,30', slope: 3 / 8 },
  6: { miao: 1, ang: 2, runs: '30,30,30', innerRuns: '30,30', slope: 3 / 8 },
  7: { miao: 2, ang: 2, runs: '30,26,26,26', innerRuns: '28,26,26', slope: 3 / 11 },
  8: { miao: 2, ang: 3, runs: '30,26,26,26,26', innerRuns: '28,26,26,26', slope: 3 / 11 },
};

const $ = id => document.getElementById(id);
const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
}[c]));

function issueRows(report) {
  const issues = report && Array.isArray(report.issues) ? report.issues : [];
  if (!issues.length) return '';
  return issues.slice(0, 8).map(issue =>
    `<div class="p-item"><b>${esc(issue.code)}</b> — ${esc(issue.message)}</div>`).join('') +
    (issues.length > 8 ? `<div class="p-item">… ${issues.length - 8} more</div>` : '');
}

function proofLine(report) {
  if (!report) return '';
  const counts = report.counts || {};
  const proof = report.proof || {};
  return `<div class="p-item">${counts.joints || 0} joints · ` +
    `${proof.solid_pairs_checked || 0} solid pairs · ` +
    `${proof.motion_segments_checked || 0} swept segments</div>`;
}

export function initParamPanel({ onPayload } = {}) {
  const status = $('pStatus');
  const buildButton = $('pBuild');

  const setStatus = (html, kind) => {
    status.dataset.kind = kind || '';
    status.innerHTML = html;
  };

  function fill(puzuo) {
    const preset = PRESETS[+puzuo];
    $('pPuzuo').value = String(puzuo);
    $('pMiao').value = preset.miao;
    $('pAng').value = preset.ang;
    $('pRuns').value = preset.runs;
    $('pInnerRuns').value = preset.innerRuns;
    $('pSlope').value = preset.slope.toFixed(4);
  }

  async function build() {
    const query = new URLSearchParams({
      miao: $('pMiao').value,
      ang: $('pAng').value,
      runs: $('pRuns').value.replace(/\s+/g, ''),
      inner_runs: $('pInnerRuns').value.replace(/\s+/g, ''),
      jixin: '1',
      slope: $('pSlope').value,
      grade: $('pGrade').value,
      fang_length: $('pFang').value,
    });
    if ($('pAllow').checked) query.set('allow_illegal', '1');
    setStatus('<b>Generating solids and proving continuous paths…</b>', 'busy');

    let response;
    try {
      response = await fetch('/api/build?' + query.toString());
    } catch {
      setStatus('<b>Build API unavailable.</b><div class="p-item">Start with <code>python tools/serve.py</code>.</div>', 'err');
      return;
    }
    let data;
    try { data = await response.json(); }
    catch {
      setStatus('<b>Build API returned unreadable data.</b>', 'err');
      return;
    }
    if (response.status === 400) {
      const rows = (data.violations || [data.error]).map(item =>
        `<div class="p-item">${esc(item)}</div>`).join('');
      setStatus(`<b>Invalid or unsupported topology.</b>${rows}`, 'err');
      return;
    }
    if (!data.ok) {
      setStatus(`<b>Strict gate rejected this proposal.</b>${proofLine(data.report)}` +
        `${issueRows(data.report)}<div class="p-item">Enable Unsafe inspection only to diagnose it; it will carry a red blocking state.</div>`, 'err');
      return;
    }
    if (data.unsafe) {
      setStatus(`<b>UNSAFE proposal loaded with ${data.report.counts.errors} error(s).</b>` +
        `${proofLine(data.report)}${issueRows(data.report)}`, 'warn');
    } else {
      setStatus(`<b>Strict pass.</b>${proofLine(data.report)}` +
        `<div class="p-item">${esc(data.payload.meta.n_parts)} named parts loaded.</div>`, 'ok');
    }
    if (onPayload) onPayload(data.payload, data.report);
  }

  async function probeApi() {
    buildButton.disabled = true;
    buildButton.textContent = '检查生成服务 Checking generator…';
    try {
      const response = await fetch('/api/health', {
        headers: { Accept: 'application/json' },
      });
      const contentType = response.headers.get('content-type') || '';
      if (!response.ok || !contentType.includes('application/json')) throw new Error('not-json');
      const data = await response.json();
      if (!data.ok) throw new Error('offline');
      buildButton.disabled = false;
      buildButton.textContent = '生成并严格审计 Build + audit';
      return;
    } catch {
      buildButton.textContent = '静态展示 · Generator offline';
      setStatus(
        '<b>Canonical audited sets remain fully interactive.</b>' +
        '<div class="p-item">Live custom generation runs with the project Python API; ' +
        'see <code>README.md</code> for local use.</div>',
        'warn',
      );
    }
  }

  document.querySelectorAll('#param [data-preset]').forEach(button =>
    button.addEventListener('click', () => fill(button.dataset.preset)));
  $('pPuzuo').addEventListener('change', event => fill(event.target.value));
  buildButton.addEventListener('click', build);
  fill(5);
  probeApi();
}
