// educhain.test.mjs — node-level tests for the viewer's pure load-path module
// viewer/src/educhain.js (no browser needed). Imported by run_tests.js; also
// runnable standalone via `node educhain.test.mjs`.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { CTX, primaryChain, followLoad, partAABB, oneLine } from '../../viewer/src/educhain.js';

const VIEWER = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..', 'viewer');

// data*.js are plain scripts assigning window.ASSEMBLY — evaluate them directly.
function loadPayload(file) {
  const win = {};
  new Function('window', fs.readFileSync(path.join(VIEWER, file), 'utf8'))(win);
  return win.ASSEMBLY;
}

const FILES = ['data.js', 'data_puzuo4.js', 'data_puzuo5.js', 'data_puzuo6.js',
               'data_puzuo7.js', 'data_puzuo8.js', 'data_touxin.js', 'data_slope03.js'];

// Synthetic "old-style" sparse graph: keep only flush face contacts where a
// dou (or 慢栱) is the supported part — no member （栱/昂/方/替木…) ever
// registered as the carried part in the old sparse support graph. The
// canonical-bridging logic must still hold the chain together on this.
const SPARSE_PART_TYPES = new Set(['ludou', 'sandou', 'jiaohudou', 'qixindou', 'mangong']);
function sparsePayload(A) {
  return {
    ...A,
    meta: {
      ...A.meta,
      support_edges: A.meta.support_edges.filter(e =>
        SPARSE_PART_TYPES.has(A.parts.find(p => p.id === e.part).type)),
    },
  };
}

function checkChainShape(A, chain) {
  const ids = new Set(A.parts.map(p => p.id));
  const typeOf = id => A.parts.find(p => p.id === id).type;
  assert.ok(chain.nodes.length >= 6, `chain too short: ${chain.nodes.length}`);
  assert.equal(chain.nodes[0].ctx, 'roof', 'chain must start at the roof context');
  assert.equal(typeOf(chain.nodes[1].id), 'liaoyanfang', 'first real part must be 撩檐方');
  const lastReal = chain.nodes[chain.nodes.length - 2];
  assert.equal(typeOf(lastReal.id), 'ludou', 'chain must reach 栌斗');
  assert.equal(chain.nodes[chain.nodes.length - 1].ctx, 'column', 'chain must end at the column context');
  // every link references real part ids (or the two context sentinels)
  for (const l of chain.links) {
    for (const id of [l.from, l.to]) {
      assert.ok(ids.has(id) || id === CTX.roof || id === CTX.column, `bad link id ${id}`);
    }
    assert.ok(['graph', 'inferred', 'ctx'].includes(l.kind), `bad link kind ${l.kind}`);
  }
  // no cycles: node ids unique
  const seen = new Set(chain.nodes.map(n => n.id));
  assert.equal(seen.size, chain.nodes.length, 'chain revisits a part (cycle)');
  // links connect consecutive nodes
  chain.links.forEach((l, i) => {
    assert.equal(l.from, chain.nodes[i].id, `link ${i} from mismatch`);
    assert.equal(l.to, chain.nodes[i + 1].id, `link ${i} to mismatch`);
  });
}

export function runEduChainTests() {
  const results = [];
  const t = (name, fn) => {
    try { fn(); results.push({ name, ok: true }); }
    catch (e) { results.push({ name, ok: false, detail: e.message }); }
  };

  t('educhain: primary chain shape holds for EVERY dataset (四–八/偷心/slope03)', () => {
    for (const f of FILES) {
      const A = loadPayload(f);
      checkChainShape(A, primaryChain(A));
    }
  });

  t('educhain: chain prefers recorded edges; inferred links fill only true gaps', () => {
    const hasEdge = (A, from, to) =>
      A.meta.support_edges.some(e => e.part === from && e.supporter === to);
    for (const f of FILES) {
      const A = loadPayload(f);
      const chain = primaryChain(A);
      // the two top hops (撩檐方→替木, 替木→令栱) are recorded in every dataset
      assert.equal(chain.links[1].kind, 'graph', `${f}: 撩檐方→替木 should be a recorded edge`);
      assert.equal(chain.links[2].kind, 'graph', `${f}: 替木→令栱 should be a recorded edge`);
      for (const l of chain.links) {
        if (l.kind === 'graph') {
          assert.ok(hasEdge(A, l.from, l.to),
            `${f}: graph-tagged link without a meta edge ${l.from} -> ${l.to}`);
        }
        if (l.kind === 'inferred') {
          assert.ok(!hasEdge(A, l.from, l.to),
            `${f}: inferred tag on a recorded edge ${l.from} -> ${l.to}`);
        }
      }
      // the recorded graph now reaches the 栌斗 in every dataset
      const ludou = chain.nodes[chain.nodes.length - 2].id;
      assert.ok(chain.links.some(l => l.kind === 'graph' && l.to === ludou),
        `${f}: no recorded hop into 栌斗`);
    }
  });

  t('educhain: bridging still works on a sparse graph (synthetic flush-only edges)', () => {
    // Old-graph simulation: keep only the flush face contacts (dou/mangong as
    // the supported part) — no member ever registered in the old sparse graph.
    for (const f of FILES) {
      const A = loadPayload(f);
      const sparse = sparsePayload(A);
      const chain = primaryChain(sparse);
      checkChainShape(sparse, chain);               // canonical bridge holds the shape
      assert.ok(chain.links.some(l => l.kind === 'inferred'),
        `${f}: sparse graph must force inferred bridges`);
      assert.ok(chain.links.some(l => l.kind === 'graph'),
        `${f}: sparse graph must keep the recorded hops it has`);
    }
  });

  t('educhain: ang-less sets route through 华栱; ang sets route through 昂', () => {
    const p4 = primaryChain(loadPayload('data_puzuo4.js'));
    const types4 = p4.nodes.filter(n => !n.ctx).map(n => loadPayload('data_puzuo4.js').parts.find(p => p.id === n.id).type);
    assert.ok(!types4.includes('xiaang'), 'puzuo4 chain should not pass an 昂');
    assert.ok(types4.includes('huagong'), 'puzuo4 chain must pass 华栱');
    const A5 = loadPayload('data.js');
    const types5 = primaryChain(A5).nodes.filter(n => !n.ctx).map(n => A5.parts.find(p => p.id === n.id).type);
    assert.ok(types5.includes('xiaang'), '五铺作 chain must pass the 昂');
  });

  t('educhain: follow-load terminates at 栌斗→柱 from assorted parts', () => {
    const hasEdge = (A, from, to) =>
      A.meta.support_edges.some(e => e.part === from && e.supporter === to);
    for (const f of FILES) {
      const A = loadPayload(f);
      const ids = new Set(A.parts.map(p => p.id));
      const samples = [
        A.parts[A.parts.length - 1].id,                 // 撩檐方 (last installed)
        A.parts[1].id,                                  // 泥道栱
        A.parts.find(p => p.type === 'sufang').id,      // a longitudinal tie
        A.parts.find(p => p.type === 'shuaitou').id,    // 耍头
        (A.parts.find(p => p.type === 'guazigong') || {}).id,   // a cross-arm (absent in 四铺作)
      ].filter(Boolean);
      for (const start of samples) {
        const r = followLoad(A, start);
        assert.ok(r.links.length >= 2, `${f}: follow ${start} has ${r.links.length} links (<2)`);
        const lastReal = r.nodes[r.nodes.length - 2];
        assert.equal(A.parts.find(p => p.id === lastReal.id).type, 'ludou',
          `${f}: follow ${start} must end at 栌斗, got ${lastReal.id}`);
        assert.equal(r.nodes[r.nodes.length - 1].id, CTX.column, `${f}: follow ${start} must reach 柱`);
        const seen = new Set(r.nodes.map(n => n.id));
        assert.equal(seen.size, r.nodes.length, `${f}: follow ${start} has a cycle`);
        for (const l of r.links) {
          for (const id of [l.from, l.to]) {
            assert.ok(ids.has(id) || id === CTX.column, `${f}: bad link id ${id}`);
          }
          if (l.kind === 'graph') {
            assert.ok(hasEdge(A, l.from, l.to),
              `${f}: graph-tagged link without a meta edge ${l.from} -> ${l.to}`);
          }
        }
      }
      // a part with NO recorded edges (synthetic sparse graph) still terminates
      const sparse = sparsePayload(A);
      const withEdge = new Set(sparse.meta.support_edges.map(e => e.part));
      const noEdge = sparse.parts.filter(p => !withEdge.has(p.id) && p.type !== 'ludou');
      assert.ok(noEdge.length > 3, `${f}: expected several no-edge parts in sparse graph`);
      const r = followLoad(sparse, noEdge[0].id);
      assert.ok(r.links.length >= 2, `${f}: sparse follow ${noEdge[0].id} too short`);
      assert.ok(r.links.some(l => l.kind === 'inferred'),
        `${f}: no-edge part must bridge via inferred links`);
      assert.equal(r.nodes[r.nodes.length - 1].id, CTX.column,
        `${f}: sparse follow must reach 柱`);
    }
  });

  t('educhain: graph vs inferred marking holds and follow-load degrades gracefully', () => {
    const A = loadPayload('data.js');
    // the primary chain still mixes: recorded hops plus the inferred
    // 下昂→交互斗 bridge (sloping 昂 registers no flush face contact there)
    const chain = primaryChain(A);
    assert.ok(chain.links.some(l => l.kind === 'graph'), 'chain should have recorded links');
    assert.ok(chain.links.some(l => l.kind === 'inferred'), 'chain should have an inferred link');
    const bogus = followLoad(A, 'step99_nope');
    assert.ok(bogus.links.length === 0 && bogus.note, 'unknown part must degrade with a note');
    // synthetic sparse graph: a follow route keeps recorded links AND must bridge
    const sparse = sparsePayload(A);
    const rs = followLoad(sparse, sparse.parts.find(p => p.type === 'guazigong').id);
    assert.ok(rs.links.some(l => l.kind === 'graph'), 'sparse route should keep recorded links');
    assert.ok(rs.links.some(l => l.kind === 'inferred'), 'sparse route must bridge via inferred links');
  });

  t('educhain: partAABB is sane and oneLine trims roles to one line', () => {
    const A = loadPayload('data.js');
    const ludou = A.parts.find(p => p.type === 'ludou');
    const b = partAABB(ludou);
    assert.equal(b.min[2], 0, 'ludou must sit on z=0 (column goes UNDER it)');
    assert.ok(Math.abs(b.max[2] - 20) < 0.01, `ludou top ${b.max[2]} != 20`);
    for (const p of A.parts) {
      const s = oneLine(p.role);
      assert.ok(s.length > 0 && s.length <= 111, `oneLine too long for ${p.id}: ${s.length}`);
      assert.ok(!/\n/.test(s), 'oneLine must be a single line');
    }
  });

  return results;
}

// standalone: `node educhain.test.mjs`
import { pathToFileURL } from 'node:url';
if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  const rs = runEduChainTests();
  let fail = 0;
  for (const r of rs) {
    console.log(`${r.ok ? 'PASS' : 'FAIL'}  ${r.name}${r.detail ? ' — ' + r.detail : ''}`);
    if (!r.ok) fail++;
  }
  console.log(`${rs.length - fail}/${rs.length} educhain tests passed`);
  process.exit(fail ? 1 : 0);
}
