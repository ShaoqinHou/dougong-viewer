// educhain.js — pure load-path logic for the educational mode:
// the PRIMARY load chain (roof → 撩檐方 → … → 栌斗 → 柱) and follow-load
// traces from any part. No three.js, no DOM — importable in plain node.
//
// Why not just walk meta.support_edges? The recorded graph only sees real
// face/bearing contacts — and while it is now rich (it reaches the 栌斗 via
// 华栱/泥道栱), some canonical seats still register no edge: the sloping 昂
// never has a flush face contact onto the inner jump block, and slot-gripped
// cross-arms come and go with the joint model. So the chain is built from the
// graph where edges exist and is bridged elsewhere via the canonical assembly
// structure (part types + install layout + AABB geometry). Links are tagged
// kind:'graph' (recorded contact) or kind:'inferred' (canonical bridge).

export const CTX = { roof: 'ctx:roof', column: 'ctx:column' };

const DOU_TYPES = new Set(['ludou', 'jiaohudou', 'sandou', 'qixindou']);
const MEMBER_TYPES = new Set(['huagong', 'xiaang']);   // transverse jump arms

// ---- geometry ---------------------------------------------------------------

// World-space AABB of a part: mesh vertices rotated by transform (R = Rz*Ry)
// then translated by transform.offset. Rotating the 8 local corners and
// re-boxing is exact for the 0/90° rotations the assemblies use.
export function partAABB(part) {
  const vs = part.mesh.vertices;
  const mn = [Infinity, Infinity, Infinity], mx = [-Infinity, -Infinity, -Infinity];
  for (const v of vs) {
    for (let i = 0; i < 3; i++) {
      if (v[i] < mn[i]) mn[i] = v[i];
      if (v[i] > mx[i]) mx[i] = v[i];
    }
  }
  const rz = (part.transform.rz || 0) * Math.PI / 180;
  const ry = (part.transform.ry || 0) * Math.PI / 180;
  const cz = Math.cos(rz), sz = Math.sin(rz), cy = Math.cos(ry), sy = Math.sin(ry);
  const o = part.transform.offset;
  const out = { min: [Infinity, Infinity, Infinity], max: [-Infinity, -Infinity, -Infinity] };
  for (const x of [mn[0], mx[0]]) for (const y of [mn[1], mx[1]]) for (const z of [mn[2], mx[2]]) {
    const x1 = x * cy + z * sy, z1 = -x * sy + z * cy;         // Ry
    const x2 = x1 * cz - y * sz, y2 = x1 * sz + y * cz;        // Rz
    const w = [x2 + o[0], y2 + o[1], z1 + o[2]];
    for (let i = 0; i < 3; i++) {
      if (w[i] < out.min[i]) out.min[i] = w[i];
      if (w[i] > out.max[i]) out.max[i] = w[i];
    }
  }
  return out;
}

const ztop = b => b.max[2], zbot = b => b.min[2];
const xc = b => (b.min[0] + b.max[0]) / 2;
const yc = b => (b.min[1] + b.max[1]) / 2;

function overlap1d(a0, a1, b0, b1) {
  return Math.min(a1, b1) - Math.max(a0, b0);
}

// Horizontal (X×Y) overlap area of two AABBs; 0 when they do not overlap.
export function hOverlapArea(a, b) {
  const ox = overlap1d(a.min[0], a.max[0], b.min[0], b.max[0]);
  const oy = overlap1d(a.min[1], a.max[1], b.min[1], b.max[1]);
  return ox > 0 && oy > 0 ? ox * oy : 0;
}

// Contact anchor points for a link from upper part A down to supporter B:
// a point on A's underside above B, and the matching point on B's top.
export function contactPoints(bA, bB) {
  const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
  const px = clamp(xc(bB), bA.min[0], bA.max[0]);
  const py = clamp(yc(bB), bA.min[1], bA.max[1]);
  const qx = clamp(xc(bA), bB.min[0], bB.max[0]);
  const qy = clamp(yc(bA), bB.min[1], bB.max[1]);
  const z = Math.min(zbot(bA), ztop(bB));   // seat links: meet at the lower face
  return [[px, py, z], [qx, qy, z]];
}

// ---- payload index -----------------------------------------------------------

function indexPayload(payload) {
  const parts = payload.parts;
  const byId = new Map(parts.map(p => [p.id, p]));
  const boxes = new Map(parts.map(p => [p.id, partAABB(p)]));
  const supporters = new Map();   // part id -> [{to, area}] sorted desc
  for (const e of (payload.meta.support_edges || [])) {
    if (!byId.has(e.part) || !byId.has(e.supporter)) continue;
    if (!supporters.has(e.part)) supporters.set(e.part, []);
    supporters.get(e.part).push({ to: e.supporter, area: e.area });
  }
  for (const list of supporters.values()) {
    list.sort((a, b) => b.area - a.area || (a.to < b.to ? -1 : 1));
  }
  return { parts, byId, boxes, supporters };
}

// ---- canonical descent rules -------------------------------------------------

// The canonical next part DOWN the dominant eave-side load line from `part`,
// or null when the type has no rule. `state.lastDouX` tracks the jump-head
// line we are on (eave side = exterior = +X per AGENTS.md).
function canonicalDown(part, idx, state) {
  const b = idx.boxes.get(part.id);
  const t = part.type;

  if (t === 'liaoyanfang') {
    const timu = idx.parts.filter(p => p.type === 'timu')
      .sort((a, c) => ztop(idx.boxes.get(c.id)) - ztop(idx.boxes.get(a.id)))[0];
    return timu || null;
  }

  if (t === 'timu') {
    // the outer 令栱 it rests on: flush below, horizontally overlapping
    const cands = idx.parts.filter(p => p.type === 'linggong' &&
      ztop(idx.boxes.get(p.id)) <= zbot(b) + 2 &&
      hOverlapArea(b, idx.boxes.get(p.id)) > 0);
    cands.sort((a, c) => ztop(idx.boxes.get(c.id)) - ztop(idx.boxes.get(a.id)));
    if (cands[0]) return cands[0];
    return idx.parts.filter(p => p.type === 'linggong')
      .sort((a, c) => xc(idx.boxes.get(c.id)) - xc(idx.boxes.get(a.id)))[0] || null;
  }

  if (t === 'linggong') {
    // the jump-head 交互斗 directly beneath it (same jump line)
    const cands = idx.parts.filter(p => p.type === 'jiaohudou' &&
      Math.abs(xc(idx.boxes.get(p.id)) - xc(b)) <= 12 &&
      ztop(idx.boxes.get(p.id)) >= zbot(b) - 2 &&
      ztop(idx.boxes.get(p.id)) <= zbot(b) + 12);
    cands.sort((a, c) =>
      Math.abs(xc(idx.boxes.get(a.id)) - xc(b)) - Math.abs(xc(idx.boxes.get(c.id)) - xc(b)));
    if (cands[0]) {
      state.lastDouX = xc(idx.boxes.get(cands[0].id));
      return cands[0];
    }
    return null;
  }

  if (t === 'jiaohudou') {
    // the transverse member (华栱/昂) whose head carries this block:
    // its x-range must reach the block, its back must pass under it; the
    // flush-seated one (ztop nearest the block's bottom) wins — that is the
    // member whose TIP is at this jump, not a longer one passing through.
    state.lastDouX = xc(b);
    const cands = idx.parts.filter(p => MEMBER_TYPES.has(p.type) &&
      idx.boxes.get(p.id).min[0] - 2 <= xc(b) && xc(b) <= idx.boxes.get(p.id).max[0] + 2 &&
      zbot(idx.boxes.get(p.id)) - 2 <= zbot(b) && zbot(b) <= ztop(idx.boxes.get(p.id)) + 2);
    cands.sort((a, c) =>
      Math.abs(ztop(idx.boxes.get(a.id)) - zbot(b)) - Math.abs(ztop(idx.boxes.get(c.id)) - zbot(b)) ||
      idx.boxes.get(a.id).max[0] - idx.boxes.get(c.id).max[0]);
    return cands[0] || null;
  }

  if (MEMBER_TYPES.has(t)) {
    // next jump-head block inward (toward the column line) on the eave side
    const fromX = state.lastDouX != null ? state.lastDouX : idx.boxes.get(part.id).max[0];
    const cands = idx.parts.filter(p => p.type === 'jiaohudou' &&
      xc(idx.boxes.get(p.id)) > 2 && xc(idx.boxes.get(p.id)) < fromX - 2);
    cands.sort((a, c) => xc(idx.boxes.get(c.id)) - xc(idx.boxes.get(a.id)));
    if (cands[0]) {
      state.lastDouX = xc(idx.boxes.get(cands[0].id));
      return cands[0];
    }
    // no more jumps: the first 华栱 is seated in the 栌斗's 斗口 slot
    return idx.parts.find(p => p.type === 'ludou') || null;
  }

  return null;
}

// Geometric last-resort supporter search (follow-load only). Mirrors the
// physical contact situations the recorded graph cannot see: flush stacking,
// seating in a dou's 斗口 slot, and slot-grip wrap (a dou's ears around a
// gong's underside). Deterministic scoring: max horizontal overlap, then
// highest supporter top, then id.
function geometricDown(part, idx, visited) {
  const b = idx.boxes.get(part.id);
  const zb = zbot(b), zt = ztop(b);
  const scored = [];
  for (const s of idx.parts) {
    if (s.id === part.id || visited.has(s.id)) continue;
    const sb = idx.boxes.get(s.id);
    const area = hOverlapArea(b, sb);
    if (area <= 0.5) continue;
    const flush = Math.abs(ztop(sb) - zb) <= 1.5;
    const seat = DOU_TYPES.has(s.type) && ztop(sb) - zb >= 0 && ztop(sb) - zb <= 11;
    const wrap = zbot(sb) < zb && ztop(sb) > zb && ztop(sb) <= zt + 2;
    if (flush || seat || wrap) scored.push({ s, area });
  }
  scored.sort((a, c) =>
    c.area - a.area ||
    ztop(idx.boxes.get(c.s.id)) - ztop(idx.boxes.get(a.s.id)) ||
    (a.s.id < c.s.id ? -1 : 1));
  return scored.length ? scored[0].s : null;
}

// ---- routes -------------------------------------------------------------------

function emptyRoute(note) {
  return { nodes: [], links: [], note };
}

// The primary load chain: roof (context) → 撩檐方 → 替木 → outer 令栱 →
// 交互斗 → 昂/华栱 → … → 栌斗 → column (context). Works for 四–八铺作 and
// 偷心 variants; without an 昂 the chain simply passes a 华栱 instead.
export function primaryChain(payload) {
  const idx = indexPayload(payload);
  const anchor =
    idx.parts.filter(p => p.type === 'liaoyanfang').sort((a, b) => ztop(idx.boxes.get(b.id)) - ztop(idx.boxes.get(a.id)))[0] ||
    idx.parts.filter(p => p.type === 'timu').sort((a, b) => ztop(idx.boxes.get(b.id)) - ztop(idx.boxes.get(a.id)))[0] ||
    idx.parts.filter(p => p.type === 'linggong').sort((a, b) => xc(idx.boxes.get(b.id)) - xc(idx.boxes.get(a.id)))[0];
  if (!anchor) return emptyRoute('找不到主链起点 no chain anchor (撩檐方/替木/令栱 missing)');

  const nodes = [{ id: CTX.roof, ctx: 'roof' }, { id: anchor.id }];
  const links = [{ from: CTX.roof, to: anchor.id, kind: 'ctx' }];
  const visited = new Set([anchor.id]);
  const state = { lastDouX: null };
  let inferred = 0, cur = anchor;

  for (let guard = 0; guard < idx.parts.length + 2; guard++) {
    if (cur.type === 'ludou') break;
    // canonical rule first; the recorded graph fills gaps the rule cannot see
    let next = canonicalDown(cur, idx, state);
    if (next && visited.has(next.id)) next = null;
    let kind = null;
    if (next) {
      kind = (idx.supporters.get(cur.id) || []).some(e => e.to === next.id) ? 'graph' : 'inferred';
    } else {
      const g = (idx.supporters.get(cur.id) || []).find(e => !visited.has(e.to));
      if (g) { next = idx.byId.get(g.to); kind = 'graph'; }
    }
    if (!next) {
      return { nodes, links, note: `主链在 ${cur.id} 中断 chain ends at ${cur.id} (no supporter found)` };
    }
    if (kind === 'inferred') inferred++;
    nodes.push({ id: next.id });
    links.push({ from: cur.id, to: next.id, kind });
    visited.add(next.id);
    cur = next;
  }

  nodes.push({ id: CTX.column, ctx: 'column' });
  links.push({ from: cur.id, to: CTX.column, kind: 'ctx' });
  const note = inferred
    ? `虚线环节由铺作结构推断（斜昂/槽口无面接触）· dashed links inferred from assembly structure (sloping ang / slot seats register no face contact)`
    : null;
  return { nodes, links, note };
}

// Follow the load from any part down to the column: recorded support edges
// first (max contact area), the canonical chain where the graph dead-ends on
// a chain part, and a geometric contact search elsewhere. Always terminates
// (visited set + iteration cap); ends at 栌斗 → 柱 context when reachable.
export function followLoad(payload, startId) {
  const idx = indexPayload(payload);
  const start = idx.byId.get(startId);
  if (!start) return emptyRoute(`未知构件 unknown part ${startId}`);
  const chain = primaryChain(payload);
  const chainNext = new Map();   // chain part id -> {to, kind}
  for (const l of chain.links) {
    if (l.from !== CTX.roof && l.from !== CTX.column) chainNext.set(l.from, { to: l.to, kind: l.kind });
  }

  const nodes = [{ id: startId }];
  const links = [];
  const visited = new Set([startId]);
  let cur = start, note = null;

  for (let guard = 0; guard < idx.parts.length + 2; guard++) {
    if (cur.type === 'ludou') break;
    let next = null, kind = null;
    const g = (idx.supporters.get(cur.id) || []).find(e => !visited.has(e.to));
    if (g) {
      next = idx.byId.get(g.to); kind = 'graph';
    } else if (chainNext.has(cur.id) && chainNext.get(cur.id).to !== CTX.column
               && !visited.has(chainNext.get(cur.id).to)) {
      next = idx.byId.get(chainNext.get(cur.id).to); kind = chainNext.get(cur.id).kind;
    } else {
      next = geometricDown(cur, idx, visited); kind = next ? 'inferred' : null;
    }
    if (!next) {
      note = `荷载路径在此中断 load path ends at ${cur.id} (held by joints, not stacking)`;
      break;
    }
    nodes.push({ id: next.id });
    links.push({ from: cur.id, to: next.id, kind });
    visited.add(next.id);
    cur = next;
  }

  if (cur.type === 'ludou') {
    nodes.push({ id: CTX.column, ctx: 'column' });
    links.push({ from: cur.id, to: CTX.column, kind: 'ctx' });
  }
  return { nodes, links, note };
}

// ---- captions -----------------------------------------------------------------

// One-line summary of a part's role text: cut at the first sentence end,
// collapse whitespace, cap the length.
export function oneLine(role, max = 110) {
  if (!role) return '';
  let s = String(role).replace(/\s+/g, ' ').trim();
  const cut = s.search(/\.\s|。/);
  if (cut >= 0) s = s.slice(0, cut + (s[cut] === '。' ? 1 : 0));
  if (s.length > max) s = s.slice(0, max - 1).trimEnd() + '…';
  return s;
}
