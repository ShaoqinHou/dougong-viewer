import assert from 'node:assert/strict';
import test from 'node:test';

import { advanceAssembly, advanceGuide } from '../src/motion.js';

test('assembly playback depends on elapsed time, not display refresh rate', () => {
  let at30 = 0;
  let at120 = 0;
  for (let i = 0; i < 30; i++) at30 = advanceAssembly(at30, 1, 1 / 30).value;
  for (let i = 0; i < 120; i++) at120 = advanceAssembly(at120, 1, 1 / 120).value;
  assert.ok(Math.abs(at30 - at120) < 1e-12);
  assert.ok(Math.abs(at30 - 0.192) < 1e-12);
});

test('assembly playback clamps exactly at either stable endpoint', () => {
  assert.deepEqual(advanceAssembly(0.99, 1, 1), { value: 1, done: true });
  assert.deepEqual(advanceAssembly(0.01, -1, 1), { value: 0, done: true });
});

test('guided playback preserves elapsed remainder across dropped frames', () => {
  const dropped = advanceGuide(1, 54, 0, 2.75);
  assert.equal(dropped.step, 3);
  assert.equal(dropped.done, false);
  assert.ok(Math.abs(dropped.accumulator - 0.55) < 1e-12);
  assert.deepEqual(advanceGuide(53, 54, 0.9, 0.2), {
    step: 54, accumulator: 0, done: true,
  });
});
