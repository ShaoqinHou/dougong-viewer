// scene3d.js — all three.js-dependent code: renderer, meshes, explode
// placement, camera framing, picking, and the educational mode: primary-chain
// routes (raised arc arrows outside the timber), bilingual 3D labels
// (CSS2D), context column/roof, schematic styling.
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { mergeVertices } from 'three/addons/utils/BufferGeometryUtils.js';
import { CSS2DRenderer, CSS2DObject } from 'three/addons/renderers/CSS2DRenderer.js';
import { colorOf, glossOf } from './glossary.js';
import { partPosition } from './state.js';
import { CTX, partAABB, contactPoints, primaryChain } from './educhain.js';

function triangulate(faces) {
  const idx = [];
  for (const f of faces) for (let k = 1; k < f.length - 1; k++) idx.push(f[0], f[k], f[k + 1]);
  return idx;
}

// Link colors: warm yellow family, far from the wood palette so pixel tests
// can tell arrow pixels apart from timber. graph = recorded contact,
// inferred = canonical bridge (dashed), ctx = roof/column context hops.
const LINK_COLOR = { graph: 0xffc107, inferred: 0xffe082, ctx: 0xffd54f };
const LINK_LIGHT = 0xffd94f;          // pulse target (stays in the yellow band
                                      // so pixel tests match at any phase)
const CHAIN_GLOW = 0x2f6fb0;          // active chain part emissive (cool blue,
                                      // distinct from selection 0x7a4a12)
const LABEL_TYPES = ['ludou', 'huagong', 'xiaang', 'linggong', 'timu', 'liaoyanfang', 'shuaitou'];

export class Scene3D {
  constructor() {
    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(0x1a1a1a);
    this.bgNormal = new THREE.Color(0x1a1a1a);
    this.bgEdu = new THREE.Color(0x252830);      // slightly lighter in edu mode
    this.camera = new THREE.PerspectiveCamera(45, innerWidth / innerHeight, 0.1, 20000);
    this.renderer = new THREE.WebGLRenderer({ antialias: true });
    this.renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    this.renderer.setSize(innerWidth, innerHeight);
    document.body.appendChild(this.renderer.domElement);
    this.labelRenderer = new CSS2DRenderer();
    this.labelRenderer.setSize(innerWidth, innerHeight);
    this.labelRenderer.domElement.id = 'labelLayer';
    Object.assign(this.labelRenderer.domElement.style,
      { position: 'fixed', inset: '0', zIndex: 1, pointerEvents: 'none' });
    document.body.appendChild(this.labelRenderer.domElement);
    // leader lines: full-viewport SVG overlay (pointer-events none), updated
    // each frame from each visible label's 3D anchor to its chip's edge
    this.leaderSvg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    this.leaderSvg.id = 'leaderLayer';
    Object.assign(this.leaderSvg.style,
      { position: 'fixed', inset: '0', width: '100%', height: '100%',
        zIndex: 1, pointerEvents: 'none' });
    document.body.insertBefore(this.leaderSvg, this.labelRenderer.domElement);
    this._leaderLines = new Map();   // label key -> SVGLineElement
    this.partLabelDots = new Map();  // part id -> 3D anchor dot mesh
    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.scene.add(new THREE.HemisphereLight(0xffffff, 0x333344, 1.1));
    const sun = new THREE.DirectionalLight(0xffffff, 1.4);
    sun.position.set(1, -1.5, 2);
    this.scene.add(sun);

    this.data = null;
    this.gap = 25;
    this.groups = [];
    this.boxes = new Map();        // part id -> world AABB (assembled)
    this.chain = null;             // primaryChain(payload) for this dataset
    this.route = null;             // currently displayed route (chain/follow)
    this.routeMode = null;         // 'chain' | 'follow' | null
    this.activeStep = 0;           // chain node index; active link = step-1
    this.routeGroup = null;
    this._linkRecs = [];
    this.ctxGroup = null;
    this.roofAnchor = null;        // link start point on the roof slab
    this.partLabels = new Map();   // part id -> CSS2DObject
    this.majorReps = new Set();    // representative part ids for non-edu labels
    this.ctxLabelObjs = [];
    this.roofInfo = null;          // schematic roof slab dims/position (edu)
    this.columnInfo = null;        // schematic column dims (edu)
    this.eduMode = false;
    this.eduAllLabels = false;     // chain-bar 全部标注 toggle (default off)
    this.labelsOn = false;
    this.selectedId = null;
    this.t = 1;
    this._time = 0;
    this.guideFocus = null;        // max visible install step (guide mode)
    this.gridOn = false;           // jump-lattice floor grid toggle
    this.gridGroup = null;
    this._tween = null;            // camera fly-to (guide follow)
    // default framing direction: exterior-front quarter (+X eave, −Y front),
    // ~29° above the horizon (never from below); used by frame()
    this.frameDir = new THREE.Vector3(0.9, -0.45, 0.55).normalize();
    this.onFrame = null;           // called every animation frame (play-through)
    this.onPick = null;            // called with part id (or null) on click

    this._ray = new THREE.Raycaster();
    this._mouse = new THREE.Vector2();
    this._downPos = null;
    this._bindPicking();
    // a user orbit cancels any in-flight camera tween (never fight the user)
    this.controls.addEventListener('start', () => { this._tween = null; });
    addEventListener('resize', () => this.resize());
    this._animate();
  }

  resize() {
    this.camera.aspect = innerWidth / innerHeight;
    this.camera.updateProjectionMatrix();
    this.renderer.setSize(innerWidth, innerHeight);
    this.labelRenderer.setSize(innerWidth, innerHeight);
  }

  _bindPicking() {
    const el = this.renderer.domElement;
    el.addEventListener('pointerdown', e => { this._downPos = [e.clientX, e.clientY]; });
    el.addEventListener('click', e => {
      // ignore click at the end of an orbit drag
      if (this._downPos) {
        const dx = e.clientX - this._downPos[0], dy = e.clientY - this._downPos[1];
        if (dx * dx + dy * dy > 25) return;
      }
      if (this.onPick) this.onPick(this.pick(e.clientX, e.clientY));
    });
  }

  pick(clientX, clientY) {
    if (!this.groups.length) return null;
    this._mouse.set((clientX / innerWidth) * 2 - 1, -(clientY / innerHeight) * 2 + 1);
    this._ray.setFromCamera(this._mouse, this.camera);
    // skip hidden groups (guide focus): Raycaster would still intersect them
    const hits = this._ray.intersectObjects(
      this.groups.filter(g => g.visible).map(g => g.children[0]));
    return hits.length ? hits[0].object.parent.userData.id : null;
  }

  // (Re)build everything from a dataset payload.
  build(data) {
    for (const g of this.groups) this.scene.remove(g);
    this.groups = [];
    this._clearRoute();
    if (this.ctxGroup) { this.scene.remove(this.ctxGroup); this.ctxGroup = null; }
    for (const o of this.partLabels.values()) o.element.remove();
    this.partLabels.clear();
    this.partLabelDots.clear();
    this.ctxLabelObjs = [];
    this.roofInfo = null;
    this.columnInfo = null;
    this.data = data;
    this.gap = data.meta.gap;
    this.selectedId = null;
    this.guideFocus = null;        // new dataset: everything visible again
    this.boxes = new Map(data.parts.map(p => [p.id, partAABB(p)]));
    // model centre line in X (guide follow picks the part's own side vs this)
    let xLo = Infinity, xHi = -Infinity;
    for (const b of this.boxes.values()) {
      xLo = Math.min(xLo, b.min[0]);
      xHi = Math.max(xHi, b.max[0]);
    }
    this._modelCX = (xLo + xHi) / 2;
    this.chain = primaryChain(data);
    this.route = this.chain;
    this.routeMode = 'chain';
    this.activeStep = Math.min(1, this.chain.nodes.length - 1);

    for (const p of data.parts) {
      let g = new THREE.BufferGeometry();
      g.setAttribute('position', new THREE.Float32BufferAttribute(p.mesh.vertices.flat(), 3));
      g.setIndex(triangulate(p.mesh.faces));
      g = mergeVertices(g);            // weld coplanar seams before normals
      g.computeVertexNormals();
      const base = colorOf(p.type);
      const mesh = new THREE.Mesh(g, new THREE.MeshStandardMaterial({
        color: base, roughness: 0.85, metalness: 0.0, flatShading: true,
        polygonOffset: true, polygonOffsetFactor: 0.5, polygonOffsetUnits: 1 }));
      const grp = new THREE.Group();
      grp.add(mesh);
      grp.rotation.order = 'ZYX';      // Transform: R = Rz * Ry
      grp.rotation.z = THREE.MathUtils.degToRad(p.transform.rz);
      grp.rotation.y = THREE.MathUtils.degToRad(p.transform.ry);
      grp.userData = p;
      grp.userData.baseColor = base;
      grp.userData.eduColor = new THREE.Color(base)
        .lerp(new THREE.Color(0x6f7379), 0.72).multiplyScalar(0.82).getHex();
      this.scene.add(grp);
      this.groups.push(grp);
      this._makePartLabel(p, grp);
    }

    this.majorReps = this._pickMajorReps(data.parts);
    this._buildContext(data);
    this._buildGrid(data);
    this._rebuildRoute();
    this.applyT(this.t);
    this.refreshStyles();
    this.refreshLabels();
  }

  // ---- bilingual 3D labels (CSS2D) -----------------------------------------

  _makePartLabel(p, grp) {
    const inner = document.createElement('div');
    inner.className = 'lbl';
    inner.dataset.partId = p.id;
    inner.innerHTML = `<b>${p.hanzi}</b> ${p.type}<span>${glossOf(p.type)}</span>`;
    const outer = document.createElement('div');
    outer.appendChild(inner);
    const obj = new CSS2DObject(outer);
    // anchor: transverse members (华栱/昂) at their inner TAIL, everything
    // else at the outer (eave-side, +X) face — so labels spread along the
    // chain instead of stacking at the eave column; convert world -> local
    const b = this.boxes.get(p.id);
    const o = p.transform.offset;
    const tail = p.type === 'huagong' || p.type === 'xiaang';
    const world = tail
      ? new THREE.Vector3(b.min[0] - 9, (b.min[1] + b.max[1]) / 2, (b.min[2] + b.max[2]) / 2)
      : new THREE.Vector3(b.max[0] + 9, (b.min[1] + b.max[1]) / 2, b.max[2] + 6);
    obj.userData.tail = tail;
    const m = new THREE.Matrix4().makeRotationY(THREE.MathUtils.degToRad(p.transform.ry || 0));
    m.premultiply(new THREE.Matrix4().makeRotationZ(THREE.MathUtils.degToRad(p.transform.rz || 0)));
    obj.position.copy(world.sub(new THREE.Vector3(...o)).applyMatrix4(m.invert()));
    obj.visible = false;
    grp.add(obj);
    this.partLabels.set(p.id, obj);
    // anchor dot ON the part at the label's 3D anchor — with the leader line
    // it makes the label↔part association unambiguous
    const dot = new THREE.Mesh(
      new THREE.SphereGeometry(1.4, 10, 8),
      new THREE.MeshBasicMaterial({ color: 0xffd27a }));
    dot.position.copy(obj.position);
    dot.visible = false;
    grp.add(dot);
    this.partLabelDots.set(p.id, dot);
  }

  _makeCtxLabel(html, pos) {
    const inner = document.createElement('div');
    inner.className = 'lbl ctx';
    inner.innerHTML = html;
    const outer = document.createElement('div');
    outer.appendChild(inner);
    const obj = new CSS2DObject(outer);
    obj.position.set(...pos);
    obj.visible = false;
    this.ctxGroup.add(obj);
    this.ctxLabelObjs.push(obj);
    return obj;
  }

  // One representative part per major type, for labels outside edu mode.
  _pickMajorReps(parts) {
    const reps = new Set();
    for (const type of LABEL_TYPES) {
      const cands = parts.filter(p => p.type === type);
      if (!cands.length) continue;
      cands.sort((a, b) => a.step - b.step);
      let pick = cands[0];
      if (type === 'linggong') {   // the eave-side (outermost) 令栱 carries 替木
        pick = cands.sort((a, b) => this.boxes.get(b.id).max[0] - this.boxes.get(a.id).max[0])[0];
      }
      reps.add(pick.id);
    }
    return reps;
  }

  // Which labels are visible right now — progressive disclosure: in edu chain
  // mode only the ACTIVE step's part is labeled (plus the roof/column context
  // labels and the selected part); the chain-bar 全部标注 toggle or an active
  // follow route labels the whole route. Outside edu, the major type reps.
  // Visible labels fan out alternating right/left of their anchors (inner-div
  // translate; the renderer owns the outer element's transform) so stacked
  // parts' labels never pile up.
  refreshLabels() {
    const order = [];
    if (this.labelsOn) {
      if (this.eduMode && this.route) {
        if (this.routeMode === 'follow' || this.eduAllLabels) {
          for (const n of this.route.nodes) if (!n.ctx) order.push(n.id);
        } else {
          const n = this.route.nodes[this.activeStep];
          if (n && !n.ctx) order.push(n.id);
        }
      } else {
        for (const id of this.majorReps) order.push(id);
      }
      if (this.selectedId && !order.includes(this.selectedId)) order.push(this.selectedId);
    }
    const show = new Set(order);
    for (const [id, obj] of this.partLabels) {
      const on = show.has(id) && obj.parent.visible !== false;   // hidden in guide focus
      obj.visible = on;
      const dot = this.partLabelDots.get(id);
      if (dot) dot.visible = on;
      if (on) {
        const i = order.indexOf(id);
        const left = obj.userData.tail || i % 2 === 1;
        // fan out right/left of the anchor, clearing the chip's own half-width
        // so the leader line anchor->chip edge can never be degenerate
        obj.element.firstChild.style.transform = left
          ? 'translate(calc(-100% - 40px), -50%)'
          : 'translate(calc(50% + 40px), -50%)';
      }
    }
    for (const o of this.ctxLabelObjs) o.visible = this.labelsOn && this.eduMode;
  }

  setLabelsOn(on) {
    this.labelsOn = on;
    this.refreshLabels();
  }

  // Chain-bar 全部标注 toggle: label the whole route vs only the active step.
  setEduAllLabels(on) {
    this.eduAllLabels = !!on;
    this.refreshLabels();
  }

  // ---- leader lines (SVG overlay, updated per frame) ------------------------

  // For every visible label (part + context), draw a thin line from the 3D
  // anchor's projected screen position to the label chip's edge. Lines are
  // pooled, removed when their label hides, and never intercept clicks.
  _updateLeaders() {
    const v = this._lv || (this._lv = new THREE.Vector3());
    const seen = new Set();
    const draw = (key, obj, anchorObj) => {
      (anchorObj || obj).getWorldPosition(v);
      v.project(this.camera);
      if (v.z > 1) return;                          // behind the camera
      // part labels wrap the chip in an outer div; ctx labels ARE the chip
      const chip = obj.element.classList.contains('lbl')
        ? obj.element : obj.element.firstChild;
      const rect = chip.getBoundingClientRect();
      if (!rect.width) return;
      const ax = (v.x + 1) / 2 * innerWidth, ay = (1 - v.y) / 2 * innerHeight;
      const lx = Math.max(rect.left, Math.min(rect.right, ax));
      const ly = Math.max(rect.top, Math.min(rect.bottom, ay));
      let line = this._leaderLines.get(key);
      if (!line) {
        line = document.createElementNS('http://www.w3.org/2000/svg', 'line');
        line.setAttribute('class', 'leader');
        this._leaderLines.set(key, line);
        this.leaderSvg.appendChild(line);
      }
      line.setAttribute('x1', ax.toFixed(1));
      line.setAttribute('y1', ay.toFixed(1));
      line.setAttribute('x2', lx.toFixed(1));
      line.setAttribute('y2', ly.toFixed(1));
      seen.add(key);
    };
    for (const [id, obj] of this.partLabels) {
      if (obj.visible) draw(id, obj, this.partLabelDots.get(id));
    }
    this.ctxLabelObjs.forEach((o, i) => {
      if (o.visible) draw('ctx:' + i, o);
    });
    for (const [key, line] of this._leaderLines) {
      if (!seen.has(key)) { line.remove(); this._leaderLines.delete(key); }
    }
  }

  // Test hook: visibility of dots + leader lines per visible part label.
  labelViz() {
    const parts = [];
    for (const [id, obj] of this.partLabels) {
      if (!obj.visible) continue;
      const dot = this.partLabelDots.get(id);
      const line = this._leaderLines.get(id);
      parts.push({
        id,
        dotVisible: !!(dot && dot.visible),
        line: line ? {
          x1: +line.getAttribute('x1'), y1: +line.getAttribute('y1'),
          x2: +line.getAttribute('x2'), y2: +line.getAttribute('y2'),
        } : null,
      });
    }
    return {
      parts,
      ctxLines: [...this._leaderLines.keys()].filter(k => String(k).startsWith('ctx:')).length,
      w: innerWidth, h: innerHeight,
    };
  }

  // Test hook: roof/column contact geometry + load-entry arrow presence.
  ctxGeometry() {
    const ludou = this.data && this.data.parts.find(p => p.type === 'ludou');
    const ly = this.data && this.data.parts.find(p => p.type === 'liaoyanfang');
    return {
      roofBottom: this.roofInfo ? this.roofInfo.z - this.roofInfo.sz / 2 : null,
      tieTop: ly ? this.boxes.get(ly.id).max[2] : null,
      roofSpan: this.roofInfo ? [this.roofInfo.sx, this.roofInfo.sy, this.roofInfo.sz] : null,
      columnTop: this.columnInfo ? this.columnInfo.top : null,
      ludouBottom: ludou ? this.boxes.get(ludou.id).min[2] : null,
      entryArrow: !!(this.roofAnchor && this.roofEntry &&
                     this.roofAnchor.z > this.roofEntry.z),
    };
  }

  // ---- educational mode: routes, context, schematic styling ----------------

  _buildContext(data) {
    this.ctxGroup = new THREE.Group();
    this.ctxFrameObjs = [];
    // column (示意 schematic, not a YZF member): a square post standing
    // directly UNDER the 栌斗 — its top face meets the 栌斗's bottom exactly
    const ludou = data.parts.find(p => p.type === 'ludou');
    const zBase = ludou ? this.boxes.get(ludou.id).min[2] : 0;
    const colH = 100;
    const colW = 26;
    const colGeo = new THREE.BoxGeometry(colW, colW, colH);
    const col = new THREE.Mesh(colGeo, new THREE.MeshStandardMaterial({
      color: 0x5c6672, roughness: 0.95, flatShading: true, transparent: true, opacity: 0.55 }));
    col.position.set(0, 0, zBase - colH / 2);
    this.ctxGroup.add(col);
    const colEdges = new THREE.LineSegments(
      new THREE.EdgesGeometry(colGeo),
      new THREE.LineDashedMaterial({ color: 0xaab4c0, dashSize: 4, gapSize: 3 }));
    colEdges.computeLineDistances();
    colEdges.position.copy(col.position);
    this.ctxGroup.add(colEdges);
    this.ctxFrameObjs.push(col, colEdges);
    this.columnInfo = { w: colW, h: colH, top: zBase };
    this._makeCtxLabel(
      '柱 column — 承重 supporting<br><span>示意 schematic · 非 YZF 构件 not a YZF member</span>',
      [colW + 4, 0, zBase - colH * 0.55]);

    // roof slab (示意 schematic): it must visibly BEAR on the 撩檐方 — its
    // underside flush on the tie's top face, aligned with it. Schematic but
    // defensible size: X span ≈ the set's X extent × 1.2 (covers the eave it
    // represents), Y depth = the tie it bears on, 4 分 thick.
    const ly = data.parts.find(p => p.type === 'liaoyanfang');
    if (ly) {
      const b = this.boxes.get(ly.id);
      let xLo = Infinity, xHi = -Infinity;
      for (const bb of this.boxes.values()) {
        xLo = Math.min(xLo, bb.min[0]);
        xHi = Math.max(xHi, bb.max[0]);
      }
      const sx = Math.round((xHi - xLo) * 1.2);
      const cx = (xLo + xHi) / 2;
      const sy = Math.round(b.max[1] - b.min[1]);
      const cy = (b.min[1] + b.max[1]) / 2;
      const sz = 4;
      const z = b.max[2] + sz / 2;        // underside flush on the tie's top
      const roofGeo = new THREE.BoxGeometry(sx, sy, sz);
      const roof = new THREE.Mesh(roofGeo, new THREE.MeshStandardMaterial({
        color: 0x5f7a5a, transparent: true, opacity: 0.35, roughness: 1 }));
      roof.position.set(cx, cy, z);
      this.ctxGroup.add(roof);
      const roofEdges = new THREE.LineSegments(
        new THREE.EdgesGeometry(roofGeo),
        new THREE.LineDashedMaterial({ color: 0x9fbc9f, dashSize: 5, gapSize: 4 }));
      roofEdges.computeLineDistances();
      roofEdges.position.copy(roof.position);
      this.ctxGroup.add(roofEdges);
      this.ctxFrameObjs.push(roof, roofEdges);
      this.roofInfo = { sx, sy, sz, cx, cy, z, tieTop: b.max[2] };
      this._makeCtxLabel(
        '屋面 roof — 荷载来源 load source<br><span>示意 schematic · 非 YZF 构件 not a YZF member</span>',
        [cx - sx / 2 + 30, cy - sy / 2, z + sz / 2 + 8]);
      // load-entry arrow (the chain's zeroth link): from just above the slab's
      // center straight down into the 撩檐方's top face
      this.roofAnchor = new THREE.Vector3(cx, cy, z + sz / 2 + 22);
      this.roofEntry = new THREE.Vector3(cx, cy, b.max[2]);
    } else {
      this.roofAnchor = null;
      this.roofEntry = null;
    }

    // (the old subtle GridHelper floor was replaced by the toggleable
    // jump-lattice grid — see _buildGrid; one ground plane is enough)

    this.ctxGroup.visible = this.eduMode;
    this.scene.add(this.ctxGroup);
  }

  // Jump-lattice floor grid (跳档): schematic lines on the z≈0 plane, one
  // every 30 分 along X (the jump rhythm), the column line x = 0 highlighted
  // in the accent color. Independent of the edu context; toggleable via
  // setGridVisible. Styled to match the edu schematic language.
  _buildGrid(data) {
    if (this.gridGroup) {
      this.gridGroup.traverse(o => { if (o.geometry) o.geometry.dispose(); });
      this.scene.remove(this.gridGroup);
    }
    this.gridGroup = new THREE.Group();
    let xMax = 30, yMax = 40;
    for (const b of this.boxes.values()) {
      xMax = Math.max(xMax, b.max[0]);
      yMax = Math.max(yMax, Math.abs(b.min[1]), Math.abs(b.max[1]));
    }
    const yExt = Math.ceil((yMax + 15) / 30) * 30;
    const kMax = Math.ceil((xMax + 15) / 30);
    const plain = [], hi = [];
    for (let k = -1; k <= kMax; k++) {           // one line inside (里) too
      const x = k * 30;
      (k === 0 ? hi : plain).push(x, -yExt, -0.6, x, yExt, -0.6);
    }
    // side rails along X at y = ±yExt turn the jump lines into a ladder grid
    const xEnd = kMax * 30;
    plain.push(-30, -yExt, -0.6, xEnd, -yExt, -0.6, -30, yExt, -0.6, xEnd, yExt, -0.6);
    const mk = (arr, color, opacity) => {
      const geo = new THREE.BufferGeometry();
      geo.setAttribute('position', new THREE.Float32BufferAttribute(arr, 3));
      return new THREE.LineSegments(geo, new THREE.LineBasicMaterial({
        color, transparent: true, opacity }));
    };
    this.gridGroup.add(mk(plain, 0x394050, 0.45));
    this.gridGroup.add(mk(hi, 0xc8a25a, 0.9));    // 柱列线 column line x = 0
    this.gridGroup.visible = this.gridOn;
    this.scene.add(this.gridGroup);
  }

  setGridVisible(on) {
    this.gridOn = !!on;
    if (this.gridGroup) this.gridGroup.visible = this.gridOn;
  }

  // Guide focus: only the parts installed up to the current step stay visible
  // (payload p.step is 0-based, so "step k of the tour" shows p.step < k);
  // null restores the full set. Explode positions are untouched (applyT owns
  // them). activeId gets the strong guide glow (readable on small parts).
  setGuideFocus(installed, activeId = null) {
    this.guideFocus = installed == null ? null : installed;
    this.guideActiveId = installed == null ? null : activeId;
    for (const g of this.groups) {
      g.visible = this.guideFocus == null || g.userData.step < this.guideFocus;
    }
    this.refreshStyles();
    this.refreshLabels();
  }

  _clearRoute() {
    if (!this.routeGroup) return;
    this.routeGroup.traverse(o => {
      if (o.geometry) o.geometry.dispose();
      if (o.material) o.material.dispose();
    });
    this.scene.remove(this.routeGroup);
    this.routeGroup = null;
    this._linkRecs = [];
  }

  // World-space endpoints of a route link, flowing from the upper part down
  // to its supporter. Contact points come from the two parts' AABBs.
  _linkEnds(l) {
    if (l.from === CTX.roof) {
      // the load-entry arrow: straight down from above the slab's centre
      // into the 撩檐方's top face (the chain's zeroth link)
      if (this.roofAnchor && this.roofEntry) {
        return [this.roofAnchor.clone(), this.roofEntry.clone()];
      }
      const b = this.boxes.get(l.to);
      const cx = (b.min[0] + b.max[0]) / 2;
      const cy = (b.min[1] + b.max[1]) / 2;
      return [new THREE.Vector3(cx, cy, b.max[2] + 24), new THREE.Vector3(cx, cy, b.max[2])];
    }
    if (l.to === CTX.column) {
      // from the 栌斗's underside, bulging out past the column's silhouette
      const b = this.boxes.get(l.from);
      return [new THREE.Vector3((b.min[0] + b.max[0]) / 2, (b.min[1] + b.max[1]) / 2, b.min[2]),
              new THREE.Vector3(14, 0, -34)];
    }
    const [p, q] = contactPoints(this.boxes.get(l.from), this.boxes.get(l.to));
    return [new THREE.Vector3(...p), new THREE.Vector3(...q)];
  }

  // One link as a raised arc OUTSIDE the solid geometry: a quadratic bezier
  // whose control point is pushed horizontally away from the model axis and
  // lifted, so the shaft clears the timber (review defect #1). graph links
  // are solid tubes, inferred links dashed tube segments; cone arrowhead at
  // the supporter end.
  _makeLink(l) {
    const [p0, p1] = this._linkEnds(l);
    const mid = p0.clone().add(p1).multiplyScalar(0.5);
    // the roof load-entry hop is a straight vertical drop; every other link
    // is a raised arc OUTSIDE the solid geometry (quadratic bezier whose
    // control point is pushed horizontally away from the model axis + lifted)
    let ctrl;
    if (l.from === CTX.roof) {
      ctrl = mid.clone();
    } else {
      const out = new THREE.Vector3(mid.x, mid.y, 0);
      if (out.length() < 2) out.set(1, 0, 0);
      out.normalize();
      // arc height scales with the hop length (short seat hops get a standing
      // curl that clears the neighbouring part faces, long hops a broad arc)
      const dist = p0.distanceTo(p1);
      const lift = Math.min(30, Math.max(18, dist * 0.6));
      ctrl = mid.clone().addScaledVector(out, lift).add(new THREE.Vector3(0, 0, lift * 0.55));
    }
    const curve = new THREE.QuadraticBezierCurve3(p0, ctrl, p1);
    const group = new THREE.Group();
    const mats = [];
    const color = LINK_COLOR[l.kind] || LINK_COLOR.inferred;
    if (l.kind === 'inferred') {
      const pts = curve.getSpacedPoints(49);
      for (let k = 0; k < 8; k++) {          // 8 dashes with gaps
        const seg = pts.slice(k * 7, k * 7 + 4);
        if (seg.length < 2) break;
        const geo = new THREE.TubeGeometry(new THREE.CatmullRomCurve3(seg), 6, 1.05, 5, false);
        const m = new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.95 });
        mats.push(m);
        group.add(new THREE.Mesh(geo, m));
      }
    } else {
      const geo = new THREE.TubeGeometry(curve, 28, l.kind === 'ctx' ? 1.2 : 1.6, 6, false);
      const m = new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.95 });
      mats.push(m);
      group.add(new THREE.Mesh(geo, m));
    }
    const tan = curve.getTangent(1).normalize();
    const coneMat = new THREE.MeshBasicMaterial({ color });
    const cone = new THREE.Mesh(new THREE.ConeGeometry(3.4, 9, 8), coneMat);
    cone.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), tan);
    cone.position.copy(p1).addScaledVector(tan, -4.5);
    group.add(cone);
    return { group, mats, coneMat, curve, kind: l.kind, base: new THREE.Color(color) };
  }

  _rebuildRoute() {
    this._clearRoute();
    this.routeGroup = new THREE.Group();
    if (this.route) {
      this.route.links.forEach((l, i) => {
        const rec = this._makeLink(l);
        rec.index = i;
        this.routeGroup.add(rec.group);
        this._linkRecs.push(rec);
      });
    }
    this.scene.add(this.routeGroup);
    this._routeIs = this.route;
    this._applyActive();
  }

  // Active link = the edge flowing INTO the current chain node (step-1);
  // follow mode sweeps the highlight down the whole route.
  _activeLinkIndex() {
    if (!this.route || !this.route.links.length) return -1;
    if (this.routeMode === 'follow') {
      return Math.floor(this._time * 2.2) % this.route.links.length;
    }
    return this.activeStep - 1;
  }

  _applyActive() {
    // per-frame pulse in _animate() owns link colors/opacity; here we only
    // sync visibility, part styling and labels with the current step
    this._updateVisibility();
    this.refreshStyles();
  }

  _updateVisibility() {
    if (this.routeGroup) {
      this.routeGroup.visible = this.eduMode && this.t === 1 && !!this.route
        && this.route.links.length > 0;
    }
    if (this.ctxGroup) this.ctxGroup.visible = this.eduMode;
  }

  // Chain step (node index into this.chain.nodes).
  setChainStep(s) {
    if (!this.chain) return;
    this.route = this.chain;
    this.routeMode = 'chain';
    this.activeStep = Math.max(0, Math.min(this.chain.nodes.length - 1, s));
    if (!this.routeGroup || this._routeIs !== this.chain) this._rebuildRoute();
    this._routeIs = this.chain;
    this._applyActive();
    this.refreshLabels();
  }

  // Follow-load route from a clicked part.
  setFollow(route) {
    this.route = route;
    this.routeMode = 'follow';
    this._rebuildRoute();
    this._routeIs = route;
    this.refreshLabels();
  }

  // Schematic styling: non-route parts desaturate to grey, route parts keep
  // their warm family colors; the active chain node glows cool blue.
  refreshStyles() {
    const routeIds = new Set();
    if (this.eduMode && this.route) {
      for (const n of this.route.nodes) if (!n.ctx) routeIds.add(n.id);
    }
    const activeId = (this.eduMode && this.route && this.routeMode === 'chain')
      ? (this.route.nodes[this.activeStep] || {}).id : null;
    for (const g of this.groups) {
      const m = g.children[0].material;
      const id = g.userData.id;
      m.color.setHex(this.eduMode && !routeIds.has(id) ? g.userData.eduColor : g.userData.baseColor);
      if (this.guideFocus != null && id === this.guideActiveId) {
        m.emissive.setHex(CHAIN_GLOW);      // strong guide glow (cool blue,
        m.emissiveIntensity = 0.6;          // readable even on a small 散斗)
      } else if (this.eduMode && id === activeId) {
        m.emissive.setHex(CHAIN_GLOW);
        m.emissiveIntensity = 0.45;
      } else if (id === this.selectedId) {
        m.emissive.setHex(0x7a4a12);
        m.emissiveIntensity = 1.0;
      } else {
        m.emissive.setHex(0x000000);
      }
    }
  }

  // Explode/assemble to progress t. Never touches the camera.
  applyT(t) {
    if (!this.data) return;
    this.t = t;
    const N = this.data.parts.length;
    this.groups.forEach((grp, i) => {
      const [x, y, z] = partPosition(grp.userData, i, N, t, this.gap);
      grp.position.set(x, y, z);
    });
    this._updateVisibility();
  }

  // Half-angle of the tighter view axis (vertical FOV, or horizontal when the
  // viewport is portrait) — used to fit a bounding sphere so nothing crops.
  _minHalfFov() {
    const vHalf = THREE.MathUtils.degToRad(this.camera.fov / 2);
    const hHalf = Math.atan(Math.tan(vHalf) * this.camera.aspect);
    return Math.min(vHalf, hHalf);
  }

  // Frame the camera on the CURRENT positions (call after applyT).
  // Construction overview from the exterior-front quarter, ~30° above the
  // horizon (never from below); the bounding sphere is fit against the
  // tighter FOV axis so the whole set stays inside a portrait viewport too.
  // Composition is shifted to clear the HUD (top) and part list (right).
  // In edu mode the context (roof above, column below) is framed too.
  frame() {
    const box = new THREE.Box3();
    for (const g of this.groups) box.expandByObject(g);
    if (this.eduMode && this.ctxFrameObjs) {
      for (const o of this.ctxFrameObjs) box.expandByObject(o);
    }
    if (box.isEmpty()) return;
    const c = box.getCenter(new THREE.Vector3());
    const r = box.getSize(new THREE.Vector3()).length() / 2;
    const dir = this.frameDir;
    const dist = r / Math.sin(this._minHalfFov()) * 1.25;         // sphere fit + margin
    this.camera.position.copy(c).addScaledVector(dir, dist);
    this.controls.target.copy(c);
    this.camera.lookAt(c);
    this.camera.updateMatrixWorld();
    // translate camera+target together → shifts content on screen without
    // changing the view direction: left of the part list, below the HUD
    const right = new THREE.Vector3().setFromMatrixColumn(this.camera.matrix, 0);
    const up = new THREE.Vector3().setFromMatrixColumn(this.camera.matrix, 1);
    const worldPerPx = 2 * dist * Math.tan(THREE.MathUtils.degToRad(this.camera.fov / 2)) / innerHeight;
    const shiftR = (innerWidth > 1100 ? 70 : 0) * worldPerPx;
    const shiftU = 25 * worldPerPx;
    this.camera.position.addScaledVector(right, shiftR).addScaledVector(up, shiftU);
    this.controls.target.addScaledVector(right, shiftR).addScaledVector(up, shiftU);
    this._tween = null;
    this.controls.update();
  }

  // Test hook (tools/e2e): place the camera on a sphere around the current
  // target — azimuth around the model's Z-up axis, elevation above the
  // horizon, distance scaled by distFactor.
  setCam(azDeg, elDeg = 25, distFactor = 1) {
    const t = this.controls.target.clone();
    const dist = this.camera.position.distanceTo(t) * distFactor;
    const az = THREE.MathUtils.degToRad(azDeg), el = THREE.MathUtils.degToRad(elDeg);
    const off = new THREE.Vector3(
      Math.sin(az) * Math.cos(el), -Math.cos(az) * Math.cos(el), Math.sin(el));
    this.camera.position.copy(t).addScaledVector(off, dist);
    this.camera.lookAt(t);
    this._tween = null;
    this.controls.update();
  }

  // Smooth camera move (guide follow). A user orbit cancels it mid-flight.
  _flyTo(pos, target, dur = 0.55) {
    this._tween = {
      p0: this.camera.position.clone(), p1: pos.clone(),
      c0: this.controls.target.clone(), c1: target.clone(),
      t0: performance.now(), dur: dur * 1000,
    };
  }

  // Fly to a fit of ONE part (its current position). The part's bounding
  // SPHERE (robust for rotated long members) fills ~1/4–1/3 of the viewport's
  // tighter axis (~3.6× padding), and a minimum camera distance keeps tiny
  // parts (散斗 ~14分) from turning the follow shot into a macro of a cropped
  // wall of neighbours — the assembled context must stay readable. The camera
  // views from the part's OWN side (frameDir mirrored in X): interior 里转
  // parts are seen from the interior instead of through the whole set.
  framePart(id) {
    const g = this.groups.find(g => g.userData.id === id);
    if (!g || !g.visible) return;
    const geo = g.children[0].geometry;
    if (!geo.boundingSphere) geo.computeBoundingSphere();
    g.updateMatrixWorld();
    const c = geo.boundingSphere.center.clone().applyMatrix4(g.matrixWorld);
    const r = Math.max(geo.boundingSphere.radius, 8);   // no group scaling
    const side = (c.x - (this._modelCX || 0)) >= 0 ? 1 : -1;
    const dir = this.frameDir.clone();
    dir.x = Math.abs(dir.x) * side;
    dir.z *= 1.2;                     // slightly higher look into the seat
    dir.normalize();
    const dist = Math.max(r * 3.6 / Math.sin(this._minHalfFov()), 190);
    this._flyTo(c.clone().addScaledVector(dir, dist), c);
  }

  setSelected(id) {
    this.selectedId = id;
    this.refreshStyles();
    this.refreshLabels();
  }

  setEduMode(on) {
    this.eduMode = on;
    this.scene.background = on ? this.bgEdu : this.bgNormal;
    if (on) {
      this.route = this.chain;
      this.routeMode = 'chain';
      if (this._routeIs !== this.chain) { this._rebuildRoute(); this._routeIs = this.chain; }
    }
    this._updateVisibility();
    this.refreshStyles();
    this.refreshLabels();
  }

  edgesVisible() {
    return !!(this.routeGroup && this.routeGroup.visible);
  }

  // Screen-space position of a part's current center (for tests / deep links).
  screenPos(id) {
    const g = this.groups.find(g => g.userData.id === id);
    if (!g) return null;
    const v = g.position.clone();
    v.z += 8;
    v.project(this.camera);
    return { x: (v.x + 1) / 2 * innerWidth, y: (1 - v.y) / 2 * innerHeight, inFront: v.z < 1 };
  }

  // Visual proof that the active link's arrow is actually drawn outside the
  // timber: render synchronously, project the link's arc to the screen, and
  // count arrow-colored pixels along it (apex/middle third reported
  // separately — the arc apex is raised clear of the wooden parts).
  sampleActiveLink() {
    const ai = this._activeLinkIndex();
    const rec = this._linkRecs[ai];
    if (!rec || !this.routeGroup || !this.routeGroup.visible) return null;
    this.renderer.render(this.scene, this.camera);
    const gl = this.renderer.getContext();
    const w = gl.drawingBufferWidth, h = gl.drawingBufferHeight;
    if (!w || !h) return null;
    const px = new Uint8Array(w * h * 4);
    gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, px);
    const isArrow = (x, y) => {
      for (let dy = -2; dy <= 2; dy++) for (let dx = -2; dx <= 2; dx++) {
        const X = Math.round(x + dx), Y = Math.round(y + dy);
        if (X < 0 || Y < 0 || X >= w || Y >= h) continue;
        const i = (Y * w + X) * 4;
        const r = px[i], g = px[i + 1], b = px[i + 2];
        // arrow yellow family; wood/greys/blues all fail at least one clause
        if (r > 220 && g > 150 && b < 150 && g - b > 50) return true;
      }
      return false;
    };
    const v = new THREE.Vector3();
    let total = 0, hit = 0, midTotal = 0, midHit = 0;
    const pts = rec.curve.getSpacedPoints(48);
    pts.forEach((p, k) => {
      v.copy(p).project(this.camera);
      if (v.z > 1) return;
      // CSS pixels (origin top-left) -> GL buffer pixels (origin bottom-left)
      const x = (v.x + 1) / 2 * w, y = h - 1 - (1 - v.y) / 2 * h;
      const on = isArrow(x, y);
      total++; if (on) hit++;
      if (k >= 16 && k <= 32) { midTotal++; if (on) midHit++; }
    });
    return { index: ai, kind: rec.kind, total, hit, midTotal, midHit };
  }

  // Screen-space bbox (CSS px) of the union AABB of all visible parts —
  // used by tests to prove the model is fully inside the canvas.
  screenBounds() {
    if (!this.groups.length) return null;
    const box = new THREE.Box3();
    for (const g of this.groups) if (g.visible) box.expandByObject(g);
    if (box.isEmpty()) return null;
    const out = { minX: Infinity, minY: Infinity, maxX: -Infinity, maxY: -Infinity };
    const v = new THREE.Vector3();
    for (const x of [box.min.x, box.max.x])
      for (const y of [box.min.y, box.max.y])
        for (const z of [box.min.z, box.max.z]) {
          v.set(x, y, z).project(this.camera);
          out.minX = Math.min(out.minX, (v.x + 1) / 2 * innerWidth);
          out.maxX = Math.max(out.maxX, (v.x + 1) / 2 * innerWidth);
          out.minY = Math.min(out.minY, (1 - v.y) / 2 * innerHeight);
          out.maxY = Math.max(out.maxY, (1 - v.y) / 2 * innerHeight);
        }
    return out;
  }

  // Render synchronously, then read back pixels: luminance variance and the
  // fraction of background pixels. Proves the model is actually framed.
  // edgeBg = background fraction of the outer 3 px frame — near 1.0 when
  // nothing is cropped by the canvas border. Returns null while the GL
  // buffer reports a zero size (transient right after headless browser
  // start) — callers should retry.
  frameStats() {
    this.renderer.render(this.scene, this.camera);
    const gl = this.renderer.getContext();
    const w = gl.drawingBufferWidth, h = gl.drawingBufferHeight;
    if (!w || !h) return null;
    const px = new Uint8Array(w * h * 4);
    gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, px);
    const bgc = this.eduMode ? 0x25 : 0x1a;
    const isBg = i => Math.abs(px[i] - bgc) < 8 && Math.abs(px[i + 1] - bgc) < 8 &&
                      Math.abs(px[i + 2] - bgc) < 10;
    let n = 0, sum = 0, sum2 = 0, bg = 0;
    for (let i = 0; i < px.length; i += 64) {
      const l = (px[i] + px[i + 1] + px[i + 2]) / 3;
      sum += l; sum2 += l * l; n++;
      if (isBg(i)) bg++;
    }
    // outer 3 px frame scan (crop detection)
    let en = 0, ebg = 0;
    const rows = [0, 1, 2, h - 3, h - 2, h - 1], cols = [0, 1, 2, w - 3, w - 2, w - 1];
    for (const y of rows) for (let x = 0; x < w; x += 6) { en++; if (isBg((y * w + x) * 4)) ebg++; }
    for (const x of cols) for (let y = 0; y < h; y += 6) { en++; if (isBg((y * w + x) * 4)) ebg++; }
    const mean = sum / n;
    return { variance: sum2 / n - mean * mean, mean, bgFraction: bg / n,
             edgeBg: en ? ebg / en : 1 };
  }

  _animate() {
    requestAnimationFrame(() => this._animate());
    this._time += 1 / 60;
    if (this.onFrame) this.onFrame();
    // camera fly-to tween (guide follow); cancelled by a user orbit
    if (this._tween) {
      const tw = this._tween;
      const k = Math.min(1, (performance.now() - tw.t0) / tw.dur);
      const e = k * k * (3 - 2 * k);                    // smoothstep
      this.camera.position.lerpVectors(tw.p0, tw.p1, e);
      this.controls.target.lerpVectors(tw.c0, tw.c1, e);
      if (k >= 1) this._tween = null;
    }
    // pulse the active link (and, in follow mode, sweep the highlight along
    // the route): color breathes between the base yellow and a light tint
    const ai = this._activeLinkIndex();
    const k = 0.5 + 0.5 * Math.sin(this._time * 4.5);
    const c = this._pulseColor || (this._pulseColor = new THREE.Color());
    const light = this._lightColor || (this._lightColor = new THREE.Color(LINK_LIGHT));
    this._linkRecs.forEach((rec, i) => {
      if (i === ai) {
        c.lerpColors(rec.base, light, k);
        for (const m of rec.mats) { m.color.copy(c); m.opacity = 1.0; }
        rec.coneMat.color.copy(c);
      } else {
        for (const m of rec.mats) { m.color.copy(rec.base); m.opacity = 0.5; }
        rec.coneMat.color.copy(rec.base);
      }
    });
    this.controls.update();
    this.renderer.render(this.scene, this.camera);
    this.labelRenderer.render(this.scene, this.camera);
    this._updateLeaders();
  }
}
