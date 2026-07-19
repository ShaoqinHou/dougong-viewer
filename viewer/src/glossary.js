// glossary.js — part-type glossary & family classification.
// Pure module: no three.js, no DOM. Importable in plain node.
//
// The payload has no English field on parts, so the viewer keeps its own
// glossary keyed by part `type` (verified against meta.parts_by_type of
// every dataset in viewer/data*.js).

export const FAMILIES = {
  dou:   { zh: '斗',   en: 'blocks',      color: 0xc8a25a, css: '#c8a25a' },
  gong:  { zh: '栱',   en: 'bracket arms', color: 0xa0522d, css: '#a0522d' },
  ang:   { zh: '昂',   en: 'cantilevers', color: 0x8b0000, css: '#8b0000' },
  fang:  { zh: '方',   en: 'ties',        color: 0x6b4226, css: '#8a5a36' },
  other: { zh: '其他', en: 'other',       color: 0xb5651d, css: '#b5651d' },
};

// type -> { en, family }
export const GLOSSARY = {
  ludou:       { en: 'cap block',              family: 'dou'   },
  jiaohudou:   { en: 'interaction block',      family: 'dou'   },
  jiaohudou_ang: { en: 'riding-ang interaction block', family: 'dou' },
  sandou:      { en: 'scattered block',        family: 'dou'   },
  qixindou:    { en: 'heart block',            family: 'dou'   },
  pingpandou:  { en: 'earless bearing block',  family: 'dou'   },
  huagong:     { en: 'transverse bracket arm', family: 'gong'  },
  dancai_huagong: { en: 'single-cai bracket arm', family: 'gong' },
  huatouzi_huagong: { en: 'integral ang-head / inner arm', family: 'gong' },
  fourth_inner_huagong: { en: 'fourth inner worked arm', family: 'gong' },
  nidaogong:   { en: 'base cross-arm',         family: 'gong'  },
  guazigong:   { en: 'melon arm',              family: 'gong'  },
  linggong:    { en: 'command arm',            family: 'gong'  },
  mangong:     { en: 'long arm',               family: 'gong'  },
  xiaang:      { en: 'descending cantilever',  family: 'ang'   },
  charu_ang:   { en: 'inserted ang',            family: 'ang'   },
  huatouzi:    { en: 'ang-tail wedge',         family: 'ang'   },
  sufang:      { en: 'plain tie',              family: 'fang'  },
  zhutoufang:  { en: 'column-line tie',        family: 'fang'  },
  luohanfang:  { en: 'jump-head tie',          family: 'fang'  },
  suantifang:  { en: 'inner terminal tie',     family: 'fang'  },
  pupaifang:   { en: 'wall-head bearing tie',  family: 'fang'  },
  liaoyanfang: { en: 'eave tie',               family: 'fang'  },
  chenfangtou: { en: 'backing tie end',        family: 'fang'  },
  timu:        { en: 'bracket cap plank',      family: 'other' },
  shuaitou:    { en: 'worked head timber',     family: 'other' },
  anqi:        { en: 'concealed qi filler',    family: 'other' },
  anqi_pin:    { en: 'concealed registration pin', family: 'other' },
  angshuan:    { en: 'ang restraint pin',      family: 'other' },
};

// Eight cai grades 八等材: cai height in cun 寸 per grade — a mirror of
// dougong/units.py GRADES (keep the two in sync). 1 cun = 31.2 mm (Song chi
// 宋尺 ≈ 31.2 cm); 1 cai = 15 fen high, so 1 fen = (cai_cun/15) × 31.2 mm.
export const CAI_GRADES_CUN = {
  1: 9.00, 2: 8.25, 3: 7.50, 4: 7.20, 5: 6.60, 6: 6.00, 7: 5.25, 8: 4.50,
};
export const CUN_MM = 31.2;   // dougong/units.py CUN_MM

// Display-only fen -> mm conversion for a cai grade (fen stays authoritative).
export function fenToMm(fen, grade) {
  const cun = CAI_GRADES_CUN[grade] || CAI_GRADES_CUN[3];
  return fen * (cun / 15) * CUN_MM;
}

// Family of a part type. Glossary first, prefix fallback for unknown types.
export function classifyFamily(type) {
  const g = GLOSSARY[type];
  if (g) return g.family;
  for (const k of ['dou', 'gong', 'ang', 'fang']) {
    if (type.includes(k)) return k;
  }
  return 'other';
}

// English gloss for a part type ('' when unknown).
export function glossOf(type) {
  const g = GLOSSARY[type];
  return g ? g.en : '';
}

// CSS/hex color of a part type, following its family.
export function colorOf(type) {
  return FAMILIES[classifyFamily(type)].color;
}

// Per-family counts from meta.parts_by_type -> { dou, gong, ang, fang, other }.
export function familyCounts(partsByType) {
  const counts = { dou: 0, gong: 0, ang: 0, fang: 0, other: 0 };
  for (const [type, n] of Object.entries(partsByType || {})) {
    counts[classifyFamily(type)] += n;
  }
  return counts;
}
