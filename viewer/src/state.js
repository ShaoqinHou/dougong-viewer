// state.js — pure viewer logic: datasets, explode progress math, URL parsing.
// No three.js, no DOM — importable in plain node for logic tests.

export const DATASETS = {
  default: { file: 'data.js',        label: '五铺作 单杪单下昂 (default)' },
  puzuo4:  { file: 'data_puzuo4.js', label: '四铺作 单杪' },
  puzuo5:  { file: 'data_puzuo5.js', label: '五铺作 单杪单下昂' },
  puzuo6:  { file: 'data_puzuo6.js', label: '六铺作 单杪双下昂' },
  puzuo7:  { file: 'data_puzuo7.js', label: '七铺作 双杪双下昂' },
  puzuo8:  { file: 'data_puzuo8.js', label: '八铺作 双杪三下昂' },
  touxin:  { file: 'data_touxin.js', label: '五铺作 · 偷心造' },
  slope03: { file: 'data_slope03.js', label: '六铺作 · 昂斜率 0.3' },
};

// Deep links: ?set=7 -> puzuo7 (data_puzuo7.js), ?variant=touxin -> data_touxin.js.
// Returns { key, file, entry } — entry is null when the key is not a known
// dataset (caller shows the error surface; file is still the would-be path).
export function resolveDataset(search) {
  const q = new URLSearchParams(search || '');
  let key = 'default';
  if (q.get('set')) key = `puzuo${q.get('set')}`;
  else if (q.get('variant')) key = q.get('variant');
  const entry = DATASETS[key] || null;
  const file = entry ? entry.file : `data_${key}.js`;
  return { key, file, entry };
}

export function clamp01(x) {
  return Math.min(1, Math.max(0, x));
}

// Per-part assembly progress: part i of N is fully in place once t*N >= i+1.
export function localProgress(i, n, t) {
  return clamp01(t * n - i);
}

// Assembled/exploded position of a part at global progress t.
// dist = (i+1)*gap*(1-u); clearance lift applied before slide.
export function partPosition(part, i, n, t, gap) {
  const u = localProgress(i, n, t);
  let dist = (i + 1) * gap * (1 - u);
  let lift = 0;
  const c = part.clearance || 0;
  if (c > 0 && dist > 0) {
    lift = Math.min(c, dist);
    dist -= lift;
  }
  const o = part.transform.offset;
  const d = part.explode_dir;
  return [
    o[0] + d[0] * dist,
    o[1] + d[1] * dist,
    o[2] + d[2] * dist + lift,
  ];
}

// Pending (in-flight) flags for the part list at progress t.
export function pendingFlags(n, t) {
  const flags = new Array(n);
  for (let i = 0; i < n; i++) flags[i] = localProgress(i, n, t) < 1;
  return flags;
}
