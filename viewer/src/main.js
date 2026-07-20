// main.js — bootstrap & wiring: dataset loading (plain script include so the
// viewer also works from file://), selection sync, HUD controls, edu-mode
// chain step-through + follow-load, labels toggle, guide mode, __viewer hook.
import { DATASETS, resolveDataset, pendingFlags } from './state.js?v=20260720-motion6';
import { familyCounts, glossOf } from './glossary.js?v=20260720-motion6';
import { Scene3D } from './scene3d.js?v=20260720-motion6';
import { CTX, followLoad, oneLine } from './educhain.js?v=20260720-motion6';
import * as panels from './panels.js?v=20260720-motion6';
import { initParamPanel } from './param.js?v=20260720-motion6';
import { advanceAssembly, advanceGuide } from './motion.js?v=20260720-motion6';

const $ = id => document.getElementById(id);

const view = new Scene3D();
let A = null;               // current dataset payload
let datasetKey = null;
let selectedId = null;
let playing = false;
let playDirection = 1;
let playSkipElapsed = false;  // first frame starts at the user's click
let loadToken = 0;          // guards against out-of-order script loads

let eduOn = false;
let labelsOn = false;
let gridOn = false;         // jump-lattice floor grid
let inspectionOn = true;
let eduReturnState = null;  // restore the user's labels/grid after Load mode
let chainStep = 0;          // node index into the primary chain
let follow = null;          // { sourceId, route } while a follow-load route is shown
let guide = null;           // { step, playing, acc, follow } while guide mode is on
let verState = 'unverified';  // verification chip state of the current dataset

// ---- selection: single path so list and scene can never go stale ---------
function selectPart(id) {
  const p = A && A.parts.find(p => p.id === id);
  if (!p) return;
  selectedId = id;
  view.setSelected(id);
  panels.syncListSelection(id);
  panels.renderInfo(p);
  if (innerWidth <= 760) {
    $('partlist').classList.remove('open');
    $('leftRail').classList.add('open');
    requestAnimationFrame(() => {
      $('leftRail').scrollTo({ top: Math.max(0, $('info').offsetTop - 8), behavior: 'smooth' });
    });
  }
}

function clearSelection() {
  selectedId = null;
  view.setSelected(null);
  panels.syncListSelection(null);
  panels.resetInfo();
}

// ---- explode progress -----------------------------------------------------
function applyT(t) {
  if (!A) return;
  t = Math.max(0, Math.min(1, t));
  $('t').value = t;
  view.applyT(t);
  $('tval').textContent = `${Math.round(t * 100)}%`;
  const seated = Math.max(0, Math.min(A.parts.length, Math.floor(t * A.parts.length + 1e-9)));
  $('motionCount').textContent = `${seated} / ${A.parts.length} seated`;
  $('motionLabel').textContent = t <= 0.0001 ? '已拆解 · Apart'
    : t >= 0.9999 ? '已组装 · Assembled' : '装配进行中 · In sequence';
  panels.setPending(pendingFlags(A.parts.length, t));
}

function startMotion(direction) {
  if (!A) return;
  playDirection = direction < 0 ? -1 : 1;
  const t = +$('t').value;
  if (playDirection < 0 && t <= 0.0001) applyT(1);
  if (playDirection > 0 && t >= 0.9999) applyT(0);
  playing = true;
  playSkipElapsed = true;
  $('play').textContent = 'Ⅱ';
  $('play').setAttribute('aria-label', 'Pause assembly motion');
}

function toggleProof() {
  const panel = $('proofPanel');
  panel.style.display = panel.style.display === 'block' ? 'none' : 'block';
}

// ---- edu mode: primary chain step-through ----------------------------------

function partOf(id) {
  return A ? A.parts.find(p => p.id === id) : null;
}

const KIND_TEXT = {
  graph: '实线 · 实测接触 recorded contact',
  inferred: '虚线 · 结构推断 inferred (sparse graph)',
  ctx: '示意 context hop',
};

function nodeName(node) {
  if (node.ctx === 'roof') return '屋面 roof';
  if (node.ctx === 'lane') return "阑额 lan'e";
  const p = partOf(node.id);
  return p ? `${p.hanzi} ${p.type}` : node.id;
}

function renderChainStep() {
  const chain = view.chain;
  if (!chain || !chain.nodes.length) return;
  chainStep = Math.max(0, Math.min(chain.nodes.length - 1, chainStep));
  view.setChainStep(chainStep);
  const node = chain.nodes[chainStep];
  const link = chainStep > 0 ? chain.links[chainStep - 1] : null;
  $('chainProg').textContent = `${chainStep + 1} / ${chain.nodes.length} · ${nodeName(node)}`;
  let cap;
  if (node.ctx === 'roof') {
    cap = '屋面 roof · 示意 context — 檐部荷载从这里进入铺作 where the eave load enters the set';
  } else if (node.ctx === 'lane') {
    cap = "阑额 lan'e · 外部承托 — 《营造法式》外檐补间铺作的栌斗坐于阑额";
  } else {
    const p = partOf(node.id);
    cap = `${p.hanzi} ${p.type} · ${glossOf(p.type)} — ${oneLine(p.role)}`;
  }
  if (link) cap = `[${KIND_TEXT[link.kind]}] ` + cap;
  if (chain.note) cap += `<br><small>${chain.note}</small>`;
  $('chainCap').innerHTML = cap;
}

function renderFollowCaption() {
  const r = follow.route;
  const p = partOf(follow.sourceId);
  const end = r.nodes[r.nodes.length - 1];
  $('chainProg').textContent = `荷载路径 load path · ${r.links.length} 环节 links`;
  let cap = `${p.hanzi} ${p.type} · ${glossOf(p.type)} — ${oneLine(p.role)}<br><small>` +
    `从该构件到 ${end.ctx === 'lane' ? "阑额 lan'e" : nodeName(end)} 的传力路径 · ` +
    `实线=实测 recorded，虚线=推断 inferred · 再点该构件或空白处返回主链 click again / empty space for the main chain`;
  if (r.note) cap += `<br>${r.note}`;
  cap += '</small>';
  $('chainCap').innerHTML = cap;
}

function followFlow(id) {
  if (follow && follow.sourceId === id) {   // same part again -> main chain
    exitFollow();
    return;
  }
  follow = { sourceId: id, route: followLoad(A, id) };
  view.setFollow(follow.route);
  selectPart(id);                            // info panel shows the part too
  renderFollowCaption();
}

function exitFollow() {
  if (!follow) return;
  follow = null;
  renderChainStep();                         // restores the primary-chain view
}

function setEdu(on) {
  const next = !!on;
  const entering = next && !eduOn;
  const leaving = !next && eduOn;
  if (next && guide) exitGuide({ reframe: false });  // edu ↔ guide mutually exclusive
  if (entering) eduReturnState = { labelsOn, gridOn };
  eduOn = next;
  follow = null;
  view.setEduMode(next);
  $('edu').classList.toggle('on', next);
  $('eduNote').style.display = next ? 'block' : 'none';
  $('chainBar').style.display = next ? 'block' : 'none';
  // declutter: legend + eduNote collapse into a floating "?" while the chain
  // step-through runs; clicking the "?" (body.peek) reopens them
  document.body.classList.toggle('declutter', next);
  document.body.classList.remove('peek');
  if (next) {
    setGrid(true);                           // lattice grid defaults ON in edu
    chainStep = Math.min(1, view.chain.nodes.length - 1);
    setLabels(true);                         // labels on by default in edu mode
    renderChainStep();
  } else if (leaving && eduReturnState) {
    const restore = eduReturnState;
    eduReturnState = null;
    setGrid(restore.gridOn);
    setLabels(restore.labelsOn);
  }
  view.frame();                              // re-frame to include/exclude context
}

// ---- jump-lattice grid toggle -------------------------------------------------

function setGrid(on) {
  gridOn = !!on;
  view.setGridVisible(gridOn);
  $('gridBtn').classList.toggle('on', gridOn);
}

// ---- labels toggle ------------------------------------------------------------

function setLabels(on) {
  labelsOn = on;
  view.setLabelsOn(on);
  $('labels').classList.toggle('on', on);
}

// ---- guide mode: quantized, captioned wrapper over applyT ----------------------
// Focus: parts installed after the current step are hidden, the active part
// is highlighted, and (with 跟随 follow on) the camera flies to it.

function renderGuideStep() {
  const N = A.parts.length;
  guide.step = Math.max(1, Math.min(N, guide.step));
  applyT(guide.step / N);
  const p = A.parts[guide.step - 1];
  view.setGuideFocus(guide.step, p.id);        // hide future parts, glow active
  if (guide.follow) view.framePart(p.id);      // camera follows the active part
  $('guideProg').textContent = `安装 install ${guide.step} / ${N} · ${p.hanzi} ${p.type}`;
  $('guideCap').innerHTML =
    `${p.hanzi} ${p.type} · ${glossOf(p.type)} — ${oneLine(p.role, 130)}`;
  $('guidePlay').textContent = guide.playing ? '⏸ 暂停 pause' : '▶ 播放 play';
}

function setGuideFollow(on) {
  if (!guide) return;
  guide.follow = !!on;
  $('guideFollow').classList.toggle('on', guide.follow);
  if (guide.follow) view.framePart(A.parts[guide.step - 1].id);
}

function enterGuide() {
  if (!A) return;
  if (playing) $('play').click();            // stop the free play-through
  if (eduOn) setEdu(false);                  // guide ↔ edu are mutually exclusive
  clearSelection();                          // guide owns the one active highlight
  guide = {
    step: 1, playing: false, acc: 0, follow: true, skipElapsed: false,
  };
  $('guide').classList.add('on');
  $('guideBar').style.display = 'block';
  $('guideFollow').classList.add('on');
  renderGuideStep();
}

function exitGuide(opts = {}) {
  if (!guide) return;
  const { reframe = true } = opts;
  guide = null;
  $('guide').classList.remove('on');
  $('guideBar').style.display = 'none';
  view.setGuideFocus(null);                    // show every part again
  view.setSelected(selectedId);                // drop the guide's highlight
  applyT(1);                                   // restore full assembly
  if (reframe) view.frame();                   // …and the construction overview
}

function guideTo(step) {
  if (!guide) return;
  guide.step = step;
  renderGuideStep();
}

// ---- dataset loading ------------------------------------------------------
const CUSTOM_KEY = 'custom';   // 参数 parametric (API-built) dataset registry key

function loadDataset(key) {
  const known = DATASETS[key] || null;
  const src = known ? known.file : `data_${key}.js`;
  const label = known ? known.label : key;
  const token = ++loadToken;
  panels.hideError();
  if (known && known.payload) {          // in-memory payload (API build)
    buildFrom(known.payload, key);
    return;
  }
  panels.showLoading(label);
  const s = document.createElement('script');
  s.src = `${src}?v=20260719-solid3`;
  s.onload = () => {
    if (token !== loadToken) return;
    if (!window.ASSEMBLY || !window.ASSEMBLY.parts) {
      panels.hideLoading();
      panels.showError(key, src);
      return;
    }
    buildFrom(window.ASSEMBLY, key);
    panels.hideLoading();
  };
  s.onerror = () => {
    if (token !== loadToken) return;
    panels.hideLoading();
    panels.showError(key, src);
  };
  document.body.appendChild(s);
}

// Register an API-built payload as the switchable "参数 custom" dataset and
// load it through the exact same path as a static one. The build report is
// kept for the HUD verification chip (API payloads have no meta.verification).
function loadCustomPayload(payload, report) {
  if (!DATASETS[CUSTOM_KEY]) {
    DATASETS[CUSTOM_KEY] = { label: '参数 custom', payload: null, report: null };
    const opt = document.createElement('option');
    opt.value = CUSTOM_KEY;
    opt.textContent = DATASETS[CUSTOM_KEY].label;
    $('setSel').appendChild(opt);
  }
  DATASETS[CUSTOM_KEY].payload = payload;
  DATASETS[CUSTOM_KEY].report = report || null;
  DATASETS[CUSTOM_KEY].label =
    `参数 custom — ${payload.meta.name}`;
  $('setSel').querySelector(`option[value="${CUSTOM_KEY}"]`).textContent =
    DATASETS[CUSTOM_KEY].label;
  $('setSel').value = CUSTOM_KEY;
  loadDataset(CUSTOM_KEY);
}

function buildFrom(data, key) {
  A = data;
  datasetKey = key;
  // reset selection & panels BEFORE building so nothing stale survives
  clearSelection();
  if (guide) exitGuide({ reframe: false });   // buildFrom frames once itself
  follow = null;
  view.build(data);
  if (eduOn) {                     // edu mode persists across dataset switches
    chainStep = Math.min(1, view.chain.nodes.length - 1);
    renderChainStep();
  }
  panels.setInfoPayload(data);
  // verification chip: static payloads carry meta.verification; the API-built
  // custom set uses its kept build report; legacy payloads fall back neutral
  const report = (key === CUSTOM_KEY && DATASETS[CUSTOM_KEY])
    ? DATASETS[CUSTOM_KEY].report : null;
  verState = panels.setVerification(
    (data.meta && data.meta.verification) || null, report || data.audit);
  panels.renderModelSummary(data.meta, data.audit);
  panels.renderProof(data);
  panels.buildPartList(data.parts, selectPart);
  panels.renderLegend(familyCounts(data.meta.parts_by_type), data.meta.n_parts);
  panels.renderAbout(data.meta);
  view.setInspectionMode(inspectionOn);
  applyT(1);            // assembled positions …
  view.frame();         // … THEN frame the camera, once per dataset load
}

// ---- HUD wiring -------------------------------------------------------------
// The HUD wraps to two rows on narrow desktops; keep --hud-h equal to its
// real height so every panel/chip top clears it at any width.
function syncHudH() {
  document.documentElement.style.setProperty('--hud-h', $('hud').offsetHeight + 'px');
}

function initHud() {
  const sel = $('setSel');
  sel.innerHTML = Object.entries(DATASETS)
    .map(([k, d]) => `<option value="${k}">${d.label}</option>`).join('');
  addEventListener('resize', syncHudH);
  syncHudH();

  sel.addEventListener('change', e => loadDataset(e.target.value));
  $('t').addEventListener('input', e => {
    if (guide) exitGuide({ reframe: false });  // manual slider takes over
    applyT(+e.target.value);
  });
  // A drag should not leave a fully parked gallery outside the old assembled
  // camera.  Reframe only at the two stable endpoints; intermediate scrubbing
  // deliberately preserves the user's camera.
  $('t').addEventListener('change', e => {
    const t = +e.target.value;
    if (t <= 0.0001 || t >= 0.9999) view.frame();
  });
  $('play').addEventListener('click', () => {
    if (guide) exitGuide({ reframe: false });
    if (playing) {
      playing = false;
      $('play').textContent = '▶';
      $('play').setAttribute('aria-label', 'Play assembly motion');
    } else {
      startMotion(+$('t').value >= 0.9999 ? -1 : 1);
    }
  });
  $('explodeBtn').addEventListener('click', () => {
    if (guide) exitGuide({ reframe: false });
    startMotion(-1);
  });
  $('assembleBtn').addEventListener('click', () => {
    if (guide) exitGuide({ reframe: false });
    startMotion(1);
  });
  $('reframe').addEventListener('click', () => view.frame());
  $('gridBtn').addEventListener('click', () => setGrid(!gridOn));
  $('inspectBtn').addEventListener('click', () => {
    inspectionOn = !inspectionOn;
    $('inspectBtn').classList.toggle('on', inspectionOn);
    $('inspectBtn').setAttribute('aria-pressed', String(inspectionOn));
    view.setInspectionMode(inspectionOn);
  });
  $('edu').addEventListener('click', () => setEdu(!eduOn));
  $('labels').addEventListener('click', () => setLabels(!labelsOn));
  $('guide').addEventListener('click', () => (guide ? exitGuide() : enterGuide()));
  $('chainPrev').addEventListener('click', () => { exitFollow(); chainStep--; renderChainStep(); });
  $('chainNext').addEventListener('click', () => { exitFollow(); chainStep++; renderChainStep(); });
  $('guidePrev').addEventListener('click', () => guide && guideTo(guide.step - 1));
  $('guideNext').addEventListener('click', () => guide && guideTo(guide.step + 1));
  $('guidePlay').addEventListener('click', () => {
    if (!guide) return;
    guide.playing = !guide.playing;
    guide.acc = 0;
    guide.skipElapsed = guide.playing;
    renderGuideStep();
  });
  $('guideFollow').addEventListener('click', () => guide && setGuideFollow(!guide.follow));
  $('guideExit').addEventListener('click', () => exitGuide());
  // ledger search: view-only filter, Esc (or clearing) restores all rows
  $('partsearch').addEventListener('input', e => panels.applyListFilter(e.target.value));
  $('partsearch').addEventListener('keydown', e => {
    if (e.key === 'Escape') {
      e.target.value = '';
      panels.applyListFilter('');
      e.target.blur();
      e.stopPropagation();
    }
  });
  // display-only mm column toggle (event delegation — #info re-renders)
  $('info').addEventListener('click', e => {
    if (e.target.closest('#mmToggle')) panels.setMmMode(!panels.getMmMode());
    const mate = e.target.closest('[data-mate-id]');
    if (mate) selectPart(mate.dataset.mateId);
  });
  // edu declutter: the collapsed eduNote (a floating "?") reopens on click
  $('eduNote').addEventListener('click', () => {
    if (eduOn) document.body.classList.toggle('peek');
  });
  $('aboutBtn').addEventListener('click', () => {
    const a = $('about');
    a.style.display = a.style.display === 'block' ? 'none' : 'block';
  });
  $('paramBtn').addEventListener('click', () => {
    const p = $('param');
    p.style.display = p.style.display === 'block' ? 'none' : 'block';
  });
  $('vchip').addEventListener('click', toggleProof);
  $('proofSummary').addEventListener('click', e => {
    if (e.target.closest('#proofBtn')) toggleProof();
  });
  $('listToggle').addEventListener('click', () => {
    $('partlist').classList.toggle('open');
    if ($('partlist').classList.contains('open')) $('leftRail').classList.remove('open');
  });
  $('detailsToggle').addEventListener('click', () => {
    $('leftRail').classList.toggle('open');
    if ($('leftRail').classList.contains('open')) $('partlist').classList.remove('open');
  });
  // mobile bottom sheet: drag the handle down to close
  {
    const sheet = $('partlist'), handle = $('sheetHandle');
    let y0 = null, dy = 0;
    handle.addEventListener('pointerdown', e => {
      y0 = e.clientY; dy = 0;
      sheet.classList.add('dragging');
      handle.setPointerCapture(e.pointerId);
    });
    handle.addEventListener('pointermove', e => {
      if (y0 == null) return;
      dy = Math.max(0, e.clientY - y0);
      sheet.style.transform = `translateY(${dy}px)`;
    });
    const end = () => {
      if (y0 == null) return;
      y0 = null;
      sheet.classList.remove('dragging');
      sheet.style.transform = '';
      if (dy > 60) sheet.classList.remove('open');
    };
    handle.addEventListener('pointerup', end);
    handle.addEventListener('pointercancel', end);
  }
  addEventListener('keydown', e => {
    if (/^(INPUT|SELECT|TEXTAREA)$/.test(e.target.tagName)) return;
    if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return;
    const d = e.key === 'ArrowRight' ? 1 : -1;
    if (guide) { guideTo(guide.step + d); e.preventDefault(); }
    else if (eduOn) { exitFollow(); chainStep += d; renderChainStep(); e.preventDefault(); }
  });
  // 3D click: in edu mode a part click traces its load path to the lan'e;
  // empty space (or the same part again) returns to the primary chain.
  view.onPick = id => {
    if (eduOn) {
      if (id) followFlow(id);
      else exitFollow();
    } else if (id) {
      selectPart(id);
    } else {
      clearSelection();
    }
  };
  view.onFrame = (elapsed = 0) => {
    if (playing) {
      const motionElapsed = playSkipElapsed ? 0 : elapsed;
      playSkipElapsed = false;
      const motion = advanceAssembly(
        +$('t').value, playDirection, motionElapsed,
      );
      if (motion.done) {
        playing = false;
        $('play').textContent = '▶';
        $('play').setAttribute('aria-label', 'Play assembly motion');
      }
      applyT(motion.value);
      if (motion.done) view.frame();
    }
    if (guide && guide.playing) {
      const motionElapsed = guide.skipElapsed ? 0 : elapsed;
      guide.skipElapsed = false;
      const motion = advanceGuide(
        guide.step, A.parts.length, guide.acc, motionElapsed,
      );
      guide.acc = motion.accumulator;
      if (motion.step !== guide.step || motion.done) {
        guide.step = motion.step;
        guide.playing = !motion.done;
        renderGuideStep();
      }
    }
  };
}

// ---- boot -------------------------------------------------------------------
initHud();
initParamPanel({ onPayload: (payload, report) => loadCustomPayload(payload, report) });
panels.resetInfo();
{
  const { key } = resolveDataset(location.search);
  $('setSel').value = DATASETS[key] ? key : 'default';
  loadDataset(key);
}

// ---- diagnostic surface used by release interaction checks -------------------
window.__viewer = {
  get datasetKey() { return datasetKey; },
  get selectedId() { return selectedId; },
  get t() { return view.t; },
  get nParts() { return A ? A.parts.length : 0; },
  applyT,
  selectPart,
  frame: () => view.frame(),
  edgesVisible: () => view.edgesVisible(),
  screenPos: id => view.screenPos(id),
  frameStats: () => view.frameStats(),
  part: id => (A ? A.parts.find(p => p.id === id) : null),
  // edu mode
  get eduMode() { return eduOn; },
  setEdu,
  get chainStep() { return chainStep; },
  get chainLength() { return view.chain ? view.chain.nodes.length : 0; },
  chainNode: i => (view.chain ? view.chain.nodes[i] : null),
  chainLinks: () => (view.chain ? view.chain.links.map(l => ({ ...l })) : []),
  setChainStep: i => { exitFollow(); chainStep = i; renderChainStep(); },
  get followSource() { return follow ? follow.sourceId : null; },
  followRoute: () => (follow ? {
    source: follow.sourceId,
    nodes: follow.route.nodes.map(n => n.id),
    links: follow.route.links.map(l => ({ ...l })),
    note: follow.route.note,
  } : null),
  followPart: id => followFlow(id),
  get labelsOn() { return labelsOn; },
  setLabels,
  // guide mode
  get guideOn() { return !!guide; },
  get guideStep() { return guide ? guide.step : 0; },
  get guideFollowOn() { return guide ? guide.follow : false; },
  enterGuide,
  exitGuide,
  guideTo,
  setGuideFollow,
  guideVisibleCount: () => view.groups.filter(g => g.visible).length,
  // ledger search / info enrichment
  searchParts: q => panels.applyListFilter(q),
  supportPath: id => {
    if (!A) return null;
    const r = followLoad(A, id);
    return { nodes: r.nodes.map(n => n.id), links: r.links.map(l => ({ ...l })) };
  },
  get mmMode() { return panels.getMmMode(); },
  setMm: on => panels.setMmMode(on),
  // teaching aids / verification
  get gridVisible() { return gridOn; },
  setGrid,
  get eduDecluttered() { return document.body.classList.contains('declutter'); },
  peekEdu: () => document.body.classList.toggle('peek'),
  get eduPeeking() { return document.body.classList.contains('peek'); },
  get verification() { return verState; },
  get audit() { return A ? A.audit : null; },
  get inspectionOn() { return inspectionOn; },
  inspectionStats: () => view.inspectionStats(),
  setInspection: on => {
    inspectionOn = !!on;
    view.setInspectionMode(inspectionOn);
  },
  verifyState: (v, r) => panels.chipState(v, r),
  screenBounds: () => view.screenBounds(),
  // visual assertions
  sampleActiveLink: () => view.sampleActiveLink(),
  _view: view,   // raw scene access for diagnostics
};
