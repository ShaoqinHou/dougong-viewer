// Evidence-oriented DOM panels. Geometry and motion stay in scene3d/state;
// this module renders identity, joint contracts, provenance and strict proof.
import { FAMILIES, glossOf, fenToMm } from './glossary.js?v=20260719-solid3';
import { followLoad } from './educhain.js?v=20260719-solid3';

export const INFO_PROMPT =
  '<div class="eyebrow">selected timber</div><h3>选择一个构件</h3>' +
  '<p>从模型或账册选择。这里会显示真实装配路径、接触面积、相邻构件与来源。</p>';

const el = id => document.getElementById(id);
const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
}[c]));

let listParts = [];
let infoPayload = null;
let mmOn = false;
let lastPart = null;

function partLabel(part) {
  return `${part.hanzi} ${part.type}`;
}

// -------------------------------------------------------------------------
// Part ledger

export function buildPartList(parts, onSelect) {
  listParts = parts;
  const rows = el('listRows');
  rows.innerHTML = '';
  parts.forEach((part, index) => {
    const button = document.createElement('button');
    button.type = 'button';
    button.dataset.partId = part.id;
    button.dataset.index = index;
    button.setAttribute('aria-label',
      `Step ${part.step + 1}: ${part.hanzi} ${part.type}, ${glossOf(part.type)}`);
    button.innerHTML =
      `<span class="part-step">${String(part.step + 1).padStart(2, '0')}</span>` +
      `<span class="part-name"><b>${esc(part.hanzi)} · ${esc(part.type)}</b>` +
      `<small>${esc(glossOf(part.type))}</small></span>` +
      `<span class="part-motion">${esc(part.motion_kind || '')}</span>`;
    button.addEventListener('click', () => onSelect(part.id));
    rows.appendChild(button);
  });
  const search = el('partsearch');
  if (search) search.value = '';
  applyListFilter('');
}

export function applyListFilter(query) {
  const q = String(query || '').trim().toLowerCase();
  const rows = el('listRows');
  let hits = 0;
  for (const row of [...rows.querySelectorAll('button[data-part-id]')]) {
    const part = listParts[+row.dataset.index];
    const hay = `${part.name} ${part.hanzi} ${part.type} ${part.id} ` +
      `${part.role} ${glossOf(part.type)}`.toLowerCase();
    const visible = !q || hay.includes(q);
    row.hidden = !visible;
    if (visible) hits += 1;
  }
  el('partcount').textContent = q ? `${hits} / ${listParts.length}` : `${listParts.length}`;
  let empty = rows.querySelector('.nomatch');
  if (q && !hits) {
    if (!empty) {
      empty = document.createElement('div');
      empty.className = 'nomatch';
      empty.textContent = '无匹配 · no matching component';
      rows.appendChild(empty);
    }
  } else if (empty) empty.remove();
  return hits;
}

export function syncListSelection(id) {
  let selected = null;
  for (const row of el('listRows').querySelectorAll('button[data-part-id]')) {
    const on = row.dataset.partId === id;
    row.classList.toggle('sel', on);
    row.setAttribute('aria-current', on ? 'true' : 'false');
    if (on) selected = row;
  }
  if (selected) selected.scrollIntoView({ block: 'nearest' });
}

export function setPending(flags) {
  el('listRows').querySelectorAll('button[data-part-id]').forEach((row, index) => {
    row.classList.toggle('pending', !!flags[index]);
  });
}

// -------------------------------------------------------------------------
// Selected-part evidence

export function setInfoPayload(payload) { infoPayload = payload; }
export function getMmMode() { return mmOn; }
export function setMmMode(on) {
  mmOn = !!on;
  el('info').classList.toggle('mm-on', mmOn);
  if (lastPart) renderInfo(lastPart);
}

const NON_DIM_KEYS = new Set(['jumps', 'slope', 'support_flat']);
const COUNT_FIRST_KEYS = new Set(['juansha']);

function mmText(key, value, grade) {
  if (NON_DIM_KEYS.has(key)) return null;
  if (typeof value === 'number') return String(Math.round(fenToMm(value, grade) * 10) / 10);
  if (Array.isArray(value) && !value.some(Array.isArray)) {
    const skip0 = COUNT_FIRST_KEYS.has(key);
    return '[' + value.map((entry, index) =>
      typeof entry === 'number' && !(skip0 && index === 0)
        ? Math.round(fenToMm(entry, grade) * 10) / 10 : entry).join(', ') + ']';
  }
  return null;
}

function supportPathHtml(part) {
  if (!infoPayload) return '';
  const route = followLoad(infoPayload, part.id);
  if (!route.nodes.length) return '';
  const byId = new Map(infoPayload.parts.map(candidate => [candidate.id, candidate]));
  const name = node => {
    if (node.ctx === 'lane') return "阑额 lan'e · external interface";
    if (node.ctx === 'roof') return '屋面 roof · external interface';
    const candidate = byId.get(node.id);
    return candidate ? `${candidate.hanzi} ${candidate.type}` : node.id;
  };
  let html = '<div class="spath-title">传力路径 · support to base</div><div class="spath">';
  route.nodes.forEach((node, index) => {
    html += `<div class="sp-node${node.ctx ? ' ctx' : ''}">${esc(name(node))}</div>`;
    const link = route.links[index];
    if (link) {
      const inferred = link.kind !== 'graph';
      html += `<div class="sp-link${inferred ? ' inf' : ''}">↓ ` +
        `${inferred ? 'external / explicit context' : 'measured contract'}</div>`;
    }
  });
  return html + '</div>';
}

function axisLabel(joint) {
  const prefix = joint.relation === 'fitted-clearance' ? 'fitted clearance · ' : '';
  if (joint.contact_dimension === -1) return `${prefix}clear gap`;
  if (joint.contact_dimension === 0) return `${prefix}point / lower-dimensional boundary`;
  if (joint.contact_dimension === 1) return `${prefix}line contact`;
  if (joint.axis === 2) return `${prefix}${joint.load_bearing ? 'horizontal bearing face' : 'horizontal registration face'}`;
  if (joint.axis === 3) return `${prefix}${joint.load_bearing ? 'inclined bearing face' : 'inclined worked face'}`;
  return `${prefix}${joint.axis === 0 ? 'X-normal face' : 'Y-normal face'}`;
}

export function featureFrameLabel(joint) {
  const feature = joint && joint.feature_alignment;
  if (!feature) return '';
  if (!feature.checks || feature.checks.definition === false) {
    return `MATING FRAME FAIL · ${feature.reason || 'feature definition missing'}`;
  }
  const status = joint.feature_ok && feature.ok ? 'PASS' : 'FAIL';
  const mouth = feature.receiver_feature || `${feature.mouth_axis_local || '?'}-mouth`;
  return `MATING FRAME ${status} · ${mouth} ∥ timber grain · ` +
    `axis Δ ${feature.axis_error_degrees}° · ` +
    `centre Δ ${feature.centerline_offset_fen} fen · ` +
    `width ${feature.mouth_width_fen}/${feature.member_width_fen} fen · ` +
    `gap ${feature.width_gap_fen} (required ${feature.expected_width_gap_fen}) fen`;
}

function jointsHtml(part) {
  const audit = infoPayload && infoPayload.audit;
  if (!audit || !Array.isArray(audit.joints)) return '';
  const byId = new Map(infoPayload.parts.map(candidate => [candidate.id, candidate]));
  const joints = audit.joints.filter(joint => joint.part === part.id || joint.mate === part.id);
  if (!joints.length) return '<div class="joint-title">接口 · joints</div><p>没有声明接口。</p>';
  const rows = joints.map(joint => {
    const mateId = joint.part === part.id ? joint.mate : joint.part;
    const mate = byId.get(mateId);
    const measured = joint.contact_dimension === -1
      ? 'measured: clear gap'
      : `measured: ${joint.measure} ${joint.unit}`;
    const required = joint.relation === 'fitted-clearance'
      ? 'required: no material overlap'
      : joint.required_contact_dimension === 0
        ? 'required: declared boundary registration'
        : `required: ≥ ${joint.minimum} ${joint.unit}`;
    const feature = featureFrameLabel(joint);
    return `<button type="button" class="joint-row" data-mate-id="${esc(mateId)}">` +
      `<b>${esc(joint.kind)} ↔ ${esc(mate ? partLabel(mate) : mateId)}</b>` +
      `<small><span class="${joint.ok ? 'pass' : 'fail'}">${joint.ok ? 'PASS' : 'FAIL'}</span> · ` +
      `${joint.load_bearing ? 'LOAD' : 'NON-LOAD'} · ${esc(measured)} · ${esc(required)}</small>` +
      `<small>${esc(axisLabel(joint))}</small>` +
      (feature ? `<small><span class="${joint.feature_ok ? 'pass' : 'fail'}">${esc(feature)}</span></small>` : '') +
      `<small>${esc(joint.evidence)} · ${esc(joint.source_ids.join(', '))}</small></button>`;
  }).join('');
  return `<div class="joint-title">接口 · joints (${joints.length})</div>${rows}`;
}

function sourcesHtml(part) {
  if (!part.sources || !part.sources.length) return '';
  return '<div class="source-title">依据 · evidence</div><ul class="source-list">' +
    part.sources.map(source => `<li><span class="evidence-badge">${esc(source.kind)}</span> ` +
      `<a href="${esc(source.url)}" target="_blank" rel="noopener">${esc(source.title)}</a>` +
      `<br><small>${esc(source.id)} · ${esc(source.location)}</small></li>`).join('') +
    '</ul>';
}

function fitVerdictHtml(part) {
  const audit = infoPayload && infoPayload.audit;
  if (!audit) {
    return '<div class="fit-verdict unverified"><b>UNVERIFIED</b> · no attached fit audit</div>';
  }
  const proof = audit.proof || {};
  const issues = (audit.issues || []).filter(issue => (issue.parts || []).includes(part.id));
  const pathIssues = (audit.paths || []).filter(row =>
    row.moving === part.id || row.other === part.id);
  const finalIssues = issues.filter(issue =>
    issue.code !== 'path-collision' && issue.code !== 'unresolved-path-clearance');
  const fitOk = finalIssues.length === 0;
  const pathOk = pathIssues.length === 0;
  const tol = proof.volume_tolerance_fen3 ?? 0.01;
  const joints = (audit.joints || []).filter(joint =>
    joint.part === part.id || joint.mate === part.id).length;
  return `<div class="fit-verdict ${fitOk && pathOk ? 'pass' : 'fail'}">` +
    `<b>${fitOk ? 'SEATED FIT PASS' : 'SEATED FIT FAIL'}</b> · ${joints} declared interface(s)<br>` +
    `<span>${fitOk
      ? `No material overlap above ${esc(tol)} fen³; contact and mating-frame rows below report the real face, axis, centreline, and width proof.`
      : `${finalIssues.length} blocking seated issue(s); open Full proof for exact diagnostics.`}</span><br>` +
    `<b>${pathOk ? 'PATH PASS' : 'PATH FAIL'}</b> · continuous swept bounds + dynamic SAT<br>` +
    '<span>Fit view: selected solid opaque, direct mates translucent, unrelated timbers ghosted.</span></div>';
}

export function resetInfo() {
  lastPart = null;
  const info = el('info');
  info.dataset.state = 'empty';
  info.innerHTML = INFO_PROMPT;
}

export function renderInfo(part) {
  lastPart = part;
  const info = el('info');
  info.dataset.state = 'part';
  info.dataset.partId = part.id;
  const grade = infoPayload && infoPayload.meta ? infoPayload.meta.grade : 3;
  const dims = Object.entries(part.dims || {}).map(([key, value]) => {
    const mm = mmText(key, value, grade);
    const fen = typeof value === 'number' ? value : JSON.stringify(value);
    return `<tr><th>${esc(key)}</th><td>${esc(fen)}</td><td class="mm">${esc(mm ?? '—')}</td></tr>`;
  }).join('');
  const path = Array.isArray(part.assembly_path) ? part.assembly_path : [];
  const limitation = (part.limitations || []).length
    ? `<p class="identity">Limitations: ${esc(part.limitations.join(' · '))}</p>` : '';
  info.innerHTML =
    `<div class="eyebrow">selected timber · ${esc(part.evidence)}</div>` +
    `<div class="info-head"><h3>${esc(part.hanzi)} <span class="en">${esc(part.type)} · ${esc(glossOf(part.type))}</span></h3>` +
    `<button id="mmToggle" class="mini${mmOn ? ' on' : ''}" type="button">fen ⇄ mm</button></div>` +
    `<div class="identity">${esc(part.id)} · install ${part.step + 1} / ${infoPayload.parts.length} · ` +
    `inventory ${esc(part.inventory?.type || part.type)} × ${esc(part.inventory?.units ?? 1)}</div>` +
    `<p class="role">${esc(part.role)}</p>${limitation}` + fitVerdictHtml(part) +
    `<div class="motion-readout"><b>${esc(part.motion_kind || 'path')}</b> · ` +
    `${Math.max(0, path.length - 1)} verified segment(s)<br>` +
    `seated → ${esc(path.map(point => `[${point.map(value => +value.toFixed(2)).join(', ')}]`).join(' → '))}</div>` +
    jointsHtml(part) + supportPathHtml(part) + sourcesHtml(part) +
    `<details><summary>生成尺寸 · generated dimensions (fen)</summary>` +
    `<table><thead><tr><th>parameter</th><th>fen</th><th class="mm">mm ≈</th></tr></thead><tbody>${dims}</tbody></table></details>`;
}

// -------------------------------------------------------------------------
// Assembly summary and strict proof

export function chipState(verification, report) {
  const audit = report && report.counts ? report : null;
  const ok = audit ? audit.ok : verification && verification.ok;
  const errors = audit ? audit.counts.errors : verification?.errors;
  const paths = audit ? audit.counts.paths_checked : verification?.motion_paths;
  const joints = audit ? audit.counts.joints : verification?.joints;
  const unsafe = infoPayload && infoPayload.meta && infoPayload.meta.unsafe_loaded;
  if (unsafe || (ok === false && errors > 0)) {
    return { status: unsafe ? 'blocked' : 'warnings',
      text: unsafe ? 'UNSAFE 已强制加载' : `BLOCKED ${errors} errors`,
      detail: `${joints || 0} joints · ${paths || 0} paths` };
  }
  if (ok) return { status: 'clean', text: 'STRICT PASS', detail: `${joints || 0} joints · ${paths || 0} paths` };
  return { status: 'unverified', text: 'UNVERIFIED', detail: 'no strict audit attached' };
}

export function setVerification(verification, report) {
  const state = chipState(verification, report);
  const chip = el('vchip');
  chip.dataset.state = state.status;
  chip.innerHTML = `<strong>${esc(state.text)}</strong><small>${esc(state.detail)}</small>`;
  return state.status;
}

export function renderModelSummary(meta, audit) {
  el('modelName').textContent = meta.name || `${meta.puzuo}-puzuo`;
  el('modelScope').textContent = audit?.inventory?.scope || meta.scope || '';
  const joints = audit?.counts?.joints || 0;
  el('modelStats').innerHTML = [
    [meta.n_parts || 0, 'named parts'], [meta.jumps || 0, 'jumps'], [joints, 'joint contracts'],
  ].map(([value, label]) => `<div class="model-stat"><b>${esc(value)}</b><span>${esc(label)}</span></div>`).join('');
}

export function renderProof(payload) {
  const audit = payload.audit;
  const summary = el('proofSummary');
  const panel = el('proofPanel');
  if (!audit) {
    summary.innerHTML = '<div class="eyebrow">strict proof</div><div class="proof-result"><span class="proof-dot bad"></span>Audit missing</div>';
    panel.innerHTML = '<h2>Strict proof unavailable</h2>';
    return;
  }
  const proof = audit.proof || {};
  const unsafe = !!payload.meta.unsafe_loaded;
  summary.innerHTML =
    `<div class="eyebrow">strict proof</div><div class="proof-result"><span class="proof-dot ${audit.ok && !unsafe ? 'ok' : 'bad'}"></span>` +
    `<b>${audit.ok && !unsafe ? 'All contracts pass' : unsafe ? 'Unsafe proposal loaded' : 'Release blocked'}</b></div>` +
    `<div id="proofNumbers">${audit.counts.errors} errors · ${audit.counts.path_issues} path issues<br>` +
    `${proof.solid_pairs_checked || 0} solid pairs · ${proof.motion_segments_checked || 0} swept segments<br>` +
    `threshold ${proof.volume_tolerance_fen3 ?? 0.01} fen³</div>` +
    `<button id="proofBtn" type="button">查看完整证明 Full proof</button>`;

  const inventory = audit.inventory || {};
  const keys = [...new Set([
    ...Object.keys(inventory.expected || {}), ...Object.keys(inventory.actual || {}),
  ])].sort();
  const inventoryRows = keys.map(key => {
    const expected = inventory.expected?.[key] ?? 0;
    const actual = inventory.actual?.[key] ?? 0;
    return `<tr><th>${esc(key)}</th><td>${esc(expected)}</td><td>${esc(actual)}</td><td>${expected === actual ? '✓' : '✗'}</td></tr>`;
  }).join('');
  const issues = audit.issues?.length
    ? `<h3>Blocking diagnostics</h3>${audit.issues.map(issue => `<div class="proof-issue"><b>${esc(issue.code)}</b><br>${esc(issue.message)}</div>`).join('')}`
    : '<p><span class="evidence-badge">PASS</span> No overlap, contact, inventory, evidence, or path issue remains.</p>';
  panel.innerHTML =
    `<h2>${audit.ok && !unsafe ? '严格审计通过 · Strict proof passes' : '审计阻止发布 · Proof blocks release'}</h2>` +
    `<p>${esc(inventory.scope || payload.meta.scope || '')}</p>` +
    `<div class="proof-grid"><div><b>${proof.parts_checked || 0}</b><span>analytic component solids</span></div>` +
    `<div><b>${proof.joint_contracts_checked || 0}</b><span>measured joints</span></div>` +
    `<div><b>${proof.feature_contracts_checked || 0}</b><span>mating feature frames</span></div>` +
    `<div><b>${proof.motion_paths_checked || 0}</b><span>continuous paths</span></div></div>` +
    issues +
    `<h3>Juan 17 inventory</h3><table><thead><tr><th>type</th><th>required</th><th>generated</th><th></th></tr></thead><tbody>${inventoryRows}</tbody></table>` +
    `<div class="proof-kernel"><b>Solid kernel</b><br>${esc(proof.solid_kernel)}<br>` +
    `<b>Release threshold</b><br>${esc(proof.volume_tolerance_fen3 ?? 0.01)} fen³ overlap; ${esc(proof.contact_tolerance_fen ?? 0.05)} fen contact tolerance<br>` +
    `<b>Contacts</b><br>${esc(proof.contacts)}<br><b>Motion</b><br>${esc(proof.paths)}<br>` +
    `<b>Independent render-mesh cross-check</b><br>One connected positive-volume watertight B-rep per part; final CSG and sampled exported motion.<br><a href="../references/render_mesh_audit.json" target="_blank">Open checked topology/CSG/motion report</a><br>` +
    `<b>Policy</b><br>${esc(proof.unsafe_policy)}</div>`;
}

export function renderLegend(counts, total) {
  const rows = Object.entries(FAMILIES).map(([key, family]) =>
    `<div class="row${counts[key] ? '' : ' zero'}"><span class="sw" style="background:${family.css}"></span>` +
    `<span>${family.zh} ${family.en}</span><span style="margin-left:auto">${counts[key] || 0}</span></div>`).join('');
  el('legend').innerHTML = `<div class="legend-title">component families · ${total}</div>${rows}`;
}

export function renderAbout(meta) {
  el('about').innerHTML =
    `<h2>${esc(meta.name)}</h2><p>${esc(meta.about || '')}</p>` +
    `<p><b>Scope:</b> ${esc(meta.verification?.scope || meta.scope || '')}</p>` +
    '<p>Fen geometry is authoritative. The interface never promotes millimetre display conversions, comparison projects, or animation spacing into historical evidence.</p>' +
    '<p><a href="../references/REFERENCES.md" target="_blank">Research ledger and modeling decisions</a><br>' +
    '<a href="../references/sources.json" target="_blank">Machine-readable source catalog</a><br>' +
    '<a href="../docs/COMPONENT_COMPARISON_MATRIX.md" target="_blank">Every-component source/comparison matrix</a><br>' +
    '<a href="../references/render_mesh_audit.json" target="_blank">Independent render-mesh collision report</a><br>' +
    '<a href="../docs/PHYSICAL_VALIDATION.md" target="_blank">Physical-validation architecture and failure postmortem</a><br>' +
    '<a href="../docs/COMPETITOR_AUDIT.md" target="_blank">Independent implementation audit</a></p>';
}

// -------------------------------------------------------------------------
// Loading / failure surfaces

export function showLoading(name) {
  el('loading').querySelector('.msg').textContent = `加载 ${name}…`;
  el('loading').style.display = 'flex';
}
export function hideLoading() { el('loading').style.display = 'none'; }
export function showError(key, file) {
  el('error').innerHTML = `<h3>Dataset unavailable</h3><p>${esc(key)} · ${esc(file)}</p>` +
    '<p>Run <code>python scripts/export_all.py</code> from the project root.</p>';
  el('error').style.display = 'block';
}
export function hideError() { el('error').style.display = 'none'; }
