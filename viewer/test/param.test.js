import assert from 'node:assert/strict';
import test from 'node:test';

import { PRESETS } from '../src/param.js';

test('builder presets expose the canonical outer and inner jump topology', () => {
  const innerCounts = { 4: 1, 5: 2, 6: 2, 7: 3, 8: 4 };
  for (let puzuo = 4; puzuo <= 8; puzuo++) {
    assert.equal(PRESETS[puzuo].runs.split(',').length, puzuo - 3);
    assert.equal(
      PRESETS[puzuo].innerRuns.split(',').length,
      innerCounts[puzuo],
    );
  }
});
