import test from 'node:test';
import assert from 'node:assert/strict';

import { featureFrameLabel } from '../src/panels.js';


test('mating-frame label exposes axis, centreline, width, and expected gap', () => {
  const label = featureFrameLabel({
    feature_ok: true,
    feature_alignment: {
      ok: true,
      checks: { definition: true, axis: true, centerline: true, width: true },
      receiver_feature: 'y-mouth',
      axis_error_degrees: 0,
      centerline_offset_fen: 0,
      mouth_width_fen: 10,
      member_width_fen: 10,
      width_gap_fen: 0,
      expected_width_gap_fen: 0,
    },
  });
  assert.match(label, /MATING FRAME PASS/);
  assert.match(label, /y-mouth/);
  assert.match(label, /axis Δ 0°/);
  assert.match(label, /centre Δ 0 fen/);
  assert.match(label, /width 10\/10 fen/);
  assert.match(label, /gap 0 \(required 0\) fen/);
});


test('mating-frame label fails closed when no feature definition exists', () => {
  assert.equal(featureFrameLabel({ feature_alignment: null }), '');
  assert.match(featureFrameLabel({
    feature_ok: false,
    feature_alignment: {
      ok: false,
      checks: { definition: false },
      reason: 'a dou-mouth contract must contain exactly one Dou',
    },
  }), /MATING FRAME FAIL.*exactly one Dou/);
});
