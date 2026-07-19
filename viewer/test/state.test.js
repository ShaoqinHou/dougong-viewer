import assert from 'node:assert/strict';
import test from 'node:test';

import {
  DATASETS, localProgress, partPosition, pathOffset, resolveDataset,
} from '../src/state.js';
import { CTX } from '../src/educhain.js';

test('only release-audited canonical datasets are advertised', () => {
  assert.deepEqual(Object.keys(DATASETS), [
    'default', 'puzuo4', 'puzuo5', 'puzuo6', 'puzuo7', 'puzuo8',
  ]);
  assert.equal(resolveDataset('?set=8').file, 'data_puzuo8.js');
  assert.equal(resolveDataset('?variant=touxin').entry, null);
});

test('external-intermediate support context is the lan-e architrave', () => {
  assert.equal(CTX.lane, 'ctx:lane');
  assert.equal(Object.hasOwn(CTX, 'column'), false);
});

test('path interpolation follows segment arc length, not waypoint index', () => {
  const points = [[0, 0, 0], [3, 0, 0], [3, 4, 0]];
  assert.deepEqual(pathOffset(points, 0), [0, 0, 0]);
  assert.deepEqual(pathOffset(points, 1), [3, 4, 0]);
  assert.deepEqual(pathOffset(points, 0.5), [3, 0.5, 0]);
});

test('viewer position uses the exported proof path in reverse for assembly', () => {
  const part = {
    transform: { offset: [10, 20, 30] },
    assembly_path: [[0, 0, 0], [0, 0, 5], [8, 0, 5]],
    explode_dir: [0, 0, 1], clearance: 0,
  };
  assert.deepEqual(partPosition(part, 0, 1, 0), [18, 20, 35]);
  assert.deepEqual(partPosition(part, 0, 1, 1), [10, 20, 30]);
  assert.deepEqual(partPosition(part, 0, 1, 0.5), [11.5, 20, 35]);
});

test('only one part travels inside each global progress window', () => {
  assert.equal(localProgress(0, 4, 0.375), 1);
  assert.equal(localProgress(1, 4, 0.375), 0.5);
  assert.equal(localProgress(2, 4, 0.375), 0);
});
