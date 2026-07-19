// logic.test.mjs — node-level tests for the viewer's pure logic modules
// (no browser needed). Imported by run_tests.js; also runnable standalone
// via `node logic.test.mjs`.
import assert from 'node:assert/strict';
import {
  DATASETS, resolveDataset, clamp01, localProgress, partPosition, pendingFlags,
} from '../../viewer/src/state.js';
import { FAMILIES, GLOSSARY, classifyFamily, glossOf, familyCounts } from '../../viewer/src/glossary.js';

export function runLogicTests() {
  const results = [];
  const t = (name, fn) => {
    try { fn(); results.push({ name, ok: true }); }
    catch (e) { results.push({ name, ok: false, detail: e.message }); }
  };

  t('clamp01 clamps', () => {
    assert.equal(clamp01(-1), 0); assert.equal(clamp01(0.4), 0.4); assert.equal(clamp01(9), 1);
  });

  t('localProgress: part i of N, u = clamp(t*N - i)', () => {
    assert.equal(localProgress(0, 4, 0.25), 1);   // t*N = 1 → part 0 done
    assert.equal(localProgress(1, 4, 0.25), 0);   // part 1 not started
    assert.equal(localProgress(1, 4, 0.5), 1);
    assert.equal(localProgress(0, 4, 2), 1);      // clamped above
    assert.equal(localProgress(3, 4, 0), 0);
    assert.equal(localProgress(1, 4, 0.375), 0.5);
  });

  t('partPosition: assembled at t=1, exploded at t=0', () => {
    const part = { transform: { offset: [10, 20, 30] }, explode_dir: [0, 1, 0], clearance: 0 };
    assert.deepEqual(partPosition(part, 2, 5, 1, 25), [10, 20, 30]);
    assert.deepEqual(partPosition(part, 2, 5, 0, 25), [10, 20 + 3 * 25, 30]);
  });

  t('partPosition: clearance lift applied before slide', () => {
    const part = { transform: { offset: [0, 0, 0] }, explode_dir: [0, 1, 0], clearance: 10 };
    // dist = 25 → lift 10, dist 15
    assert.deepEqual(partPosition(part, 0, 2, 0, 25), [0, 15, 10]);
    // vertical explode dir: lift folds into the same axis
    const up = { transform: { offset: [0, 0, 0] }, explode_dir: [0, 0, 1], clearance: 10 };
    assert.deepEqual(partPosition(up, 0, 2, 0, 25), [0, 0, 25]);
    // clearance never exceeds dist
    const big = { transform: { offset: [0, 0, 0] }, explode_dir: [1, 0, 0], clearance: 999 };
    assert.deepEqual(partPosition(big, 0, 2, 0, 25), [0, 0, 25]);
  });

  t('pendingFlags: in-flight parts greyed', () => {
    assert.deepEqual(pendingFlags(4, 0.5), [false, false, true, true]);
    assert.deepEqual(pendingFlags(4, 1), [false, false, false, false]);
    assert.deepEqual(pendingFlags(4, 0), [true, true, true, true]);
  });

  t('resolveDataset: deep links', () => {
    assert.deepEqual(resolveDataset('?set=7'),
      { key: 'puzuo7', file: 'data_puzuo7.js', entry: DATASETS.puzuo7 });
    assert.equal(resolveDataset('?variant=touxin').key, 'touxin');
    assert.equal(resolveDataset('?variant=slope03').file, 'data_slope03.js');
    assert.equal(resolveDataset('').key, 'default');
    assert.equal(resolveDataset('?set=999').entry, null);
    assert.equal(resolveDataset('?set=999').file, 'data_puzuo999.js');
    assert.equal(resolveDataset('?variant=bogus').file, 'data_bogus.js');
  });

  t('classifyFamily: all payload types land in a real family', () => {
    assert.equal(classifyFamily('ludou'), 'dou');
    assert.equal(classifyFamily('jiaohudou'), 'dou');
    assert.equal(classifyFamily('sandou'), 'dou');
    assert.equal(classifyFamily('qixindou'), 'dou');
    assert.equal(classifyFamily('huagong'), 'gong');
    assert.equal(classifyFamily('nidaogong'), 'gong');
    assert.equal(classifyFamily('xiaang'), 'ang');
    assert.equal(classifyFamily('huatouzi'), 'ang');
    assert.equal(classifyFamily('sufang'), 'fang');
    assert.equal(classifyFamily('liaoyanfang'), 'fang');
    assert.equal(classifyFamily('chenfangtou'), 'fang');
    assert.equal(classifyFamily('timu'), 'other');
    assert.equal(classifyFamily('shuaitou'), 'other');
    assert.equal(classifyFamily('something_new'), 'other');
  });

  t('glossary entries reference valid families and have glosses', () => {
    for (const [type, g] of Object.entries(GLOSSARY)) {
      assert.ok(FAMILIES[g.family], `${type} -> unknown family ${g.family}`);
      assert.ok(glossOf(type).length > 0, `${type} missing English gloss`);
    }
  });

  t('familyCounts: sums to total parts', () => {
    const counts = familyCounts({ ludou: 1, sandou: 6, huagong: 2, xiaang: 1, sufang: 2, timu: 1 });
    assert.deepEqual(counts, { dou: 7, gong: 2, ang: 1, fang: 2, other: 1 });
    assert.equal(Object.values(counts).reduce((a, b) => a + b, 0), 13);
  });

  t('DATASETS: unique files, default present', () => {
    const files = Object.values(DATASETS).map(d => d.file);
    assert.equal(new Set(files).size, files.length);
    assert.ok(DATASETS.default);
  });

  return results;
}

// standalone: `node logic.test.mjs`
import { pathToFileURL } from 'node:url';
if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  const rs = runLogicTests();
  let fail = 0;
  for (const r of rs) {
    console.log(`${r.ok ? 'PASS' : 'FAIL'}  ${r.name}${r.detail ? ' — ' + r.detail : ''}`);
    if (!r.ok) fail++;
  }
  console.log(`${rs.length - fail}/${rs.length} logic tests passed`);
  process.exit(fail ? 1 : 0);
}
