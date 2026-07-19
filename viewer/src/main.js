// main.js — bootstrap & wiring: dataset loading (plain script include so the
// viewer also works from file://), selection sync, HUD controls, edu-mode
// chain step-through + follow-load, labels toggle, guide mode, __viewer hook.
import { DATASETS, resolveDataset, pendingFlags } from './state.js';
import { familyCounts, glossOf } from './glossary.js';
import { Scene3D } from './scene3d.js';
import { CTX, followLoad, oneLine } from './educhain.js';
import * as panels from './panels.js';
import { initParamPanel } from './param.js';

const $ = id => document.getElementById(id);

const view = new Scene3D();
let A = null;               // current dataset payload
let datasetKey = null;
let selectedId = null;
let playing = false;
let loadToken = 0;          // guards against out-of-order script loads

let eduOn = false;
let labelsOn = false;
let gridOn = false;         // jump-lattice floor grid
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
  $('t').value = t;
  view.applyT(t);
  $('tval').textContent = 't = ' + t.toFixed(2);
  panels.setPending(pendingFlags(A.parts.length, t));
}

// ---- edu mode: primary chain step-through ----------------------------------

function partOf(id) {
  return A ? A.parts.find(p => p.id === id) : null;
}

const KIND_TEXT = {
  graph: '实线 · 实测接触 recorded contact',
  inferred: '虚线 · 结构推断 inferred (no face contact)',
  ctx: '示意 context hop',
};

function nodeName(node) {
  if (node.ctx === 'roof') return '屋面 roof';
  if (node.ctx === 'column') return '柱 column';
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
    const ri = view.roofInfo;
    cap = ri
      ? `屋面 roof · 示意 schematic — 檐部荷载来源 eave-load source; ` +
        `板 slab ≈${ri.sx}×${ri.sy}×${ri.sz} 分 fen(示意), 压于撩檐方顶面 bears flush on 撩檐方's top face; ` +
        `竖箭头=荷载入口 the vertical arrow is where the load enters`
      : '屋面 roof · 示意 schematic — 檐部荷载从这里进入铺作 where the eave load enters the set';
  } else if (node.ctx === 'column') {
    const ci = view.columnInfo;
    cap = ci
      ? `柱 column · 示意 schematic — 承重 supporting; ${ci.w}×${ci.w} 分见方 fen square(示意), ` +
        `顶面承栌斗底 the 栌斗 sits on its top face — 荷载经栌斗传入柱 load leaves the 栌斗 into the column`
      : '柱 column · 示意 schematic — 荷载经栌斗传入柱 load leaves the 栌斗 into the column';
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
    `从该构件到 ${end.ctx === 'column' ? '柱 column' : nodeName(end)} 的传力路径 · ` +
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
  if (on && guide) exitGuide({ reframe: false });  // edu ↔ guide mutually exclusive
  eduOn = on;
  follow = null;
  view.setEduMode(on);
  $('edu').classList.toggle('on', on);
  $('eduNote').style.display = on ? 'block' : 'none';
  $('chainBar').style.display = on ? 'block' : 'none';
  // declutter: legend + eduNote collapse into a floating "?" while the chain
  // step-through runs; clicking the "?" (body.peek) reopens them
  document.body.classList.toggle('declutter', on);
  document.body.classList.remove('peek');
  setGrid(on);                           // lattice grid defaults ON in edu
  if (on) {
    chainStep = Math.min(1, view.chain.nodes.length - 1);
    setLabels(true);                         // labels on by default in edu mode
    setAllLabels(false);                     // but only the active step's part
    renderChainStep();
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

// ---- edu all-labels sub-state (chain-bar 全部标注) ------------------------------

function setAllLabels(on) {
  view.setEduAllLabels(on);
  $('chainAllLbl').classList.toggle('on', view.eduAllLabels);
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
  guide = { step: 1, playing: false, acc: 0, follow: true };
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
  s.src = src;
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
    (data.meta && data.meta.verification) || null, report);
  panels.buildPartList(data.parts, selectPart);
  panels.renderLegend(familyCounts(data.meta.parts_by_type), data.meta.n_parts);
  panels.renderAbout(data.meta);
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
  $('play').addEventListener('click', () => {
    if (guide) exitGuide({ reframe: false });
    playing = !playing;
    $('play').textContent = playing ? '⏸ 暂停 pause' : '▶ 组装 assemble';
  });
  $('reframe').addEventListener('click', () => view.frame());
  $('gridBtn').addEventListener('click', () => setGrid(!gridOn));
  $('edu').addEventListener('click', () => setEdu(!eduOn));
  $('labels').addEventListener('click', () => setLabels(!labelsOn));
  $('guide').addEventListener('click', () => (guide ? exitGuide() : enterGuide()));
  $('chainPrev').addEventListener('click', () => { exitFollow(); chainStep--; renderChainStep(); });
  $('chainNext').addEventListener('click', () => { exitFollow(); chainStep++; renderChainStep(); });
  $('chainAllLbl').addEventListener('click', () => setAllLabels(!view.eduAllLabels));
  $('guidePrev').addEventListener('click', () => guide && guideTo(guide.step - 1));
  $('guideNext').addEventListener('click', () => guide && guideTo(guide.step + 1));
  $('guidePlay').addEventListener('click', () => {
    if (!guide) return;
    guide.playing = !guide.playing;
    guide.acc = 0;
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
  $('listToggle').addEventListener('click', () => {
    $('partlist').classList.toggle('open');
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
  // 3D click: in edu mode a part click traces its load path to the column;
  // empty space (or the same part again) returns to the primary chain.
  view.onPick = id => {
    if (eduOn) {
      if (id) followFlow(id);
      else exitFollow();
    } else if (id) {
      selectPart(id);
    }
  };
  view.onFrame = () => {
    if (playing) {
      let t = +$('t').value + 0.004;
      if (t > 1) t = 0;
      applyT(t);
    }
    if (guide && guide.playing) {
      guide.acc += 1 / 60;
      if (guide.acc >= 1.1) {
        guide.acc = 0;
        if (guide.step >= A.parts.length) guide.playing = false;
        else guide.step++;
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

// ---- test hook (used by tools/e2e) -------------------------------------------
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
  get allLabelsOn() { return view.eduAllLabels; },
  setAllLabels,
  labelViz: () => view.labelViz(),
  ctxGeometry: () => view.ctxGeometry(),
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
  verifyState: (v, r) => panels.chipState(v, r),
  screenBounds: () => view.screenBounds(),
  // visual assertions
  sampleActiveLink: () => view.sampleActiveLink(),
  setCam: (az, el, df) => view.setCam(az, el, df),
  _view: view,   // raw scene access for diagnostics
};
