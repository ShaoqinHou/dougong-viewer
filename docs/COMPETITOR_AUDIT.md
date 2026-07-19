# Independent Dougong Assembly Lab audit

Audited again 2026-07-19 after its major revision:
[live site](https://song-dougong-lab.houshaoqin.chatgpt.site/) · comparison
source ID `COMPARISON-LAB-2026-07`. The current live asset hashes, controls,
ledger and selected-part values are committed in
[`competitor_current_2026-07-19.json`](../references/competitor_current_2026-07-19.json).
The earlier inspected local source snapshot was commit `9706488`; the live
assets were re-read rather than assumed unchanged. This is a comparative
implementation, not historical evidence. The exhaustive type-by-type result
is in [the component matrix](COMPONENT_COMPARISON_MATRIX.md).

Current live JavaScript fingerprints:

- `assembly-CA-J4Lpn.js` — `d1b4b7af…35a0`
- `DougongLab-DRBtlEdM.js` — `21e45983…bc6`
- `DougongViewport-BBTVU6sU.js` — `445a9292…39e7`

## What was exercised

The live site was used at desktop width as a first-time visitor, not only read
from source. The audit covered:

- initial six-puzuo assembled state (49 objects), then `Intermediate` at the
  same six-puzuo/double/registered settings (50 objects);
- full explode and intermediate assembly progress;
- guided steps 1 and 4;
- eight-puzuo, intermediate, single-gong, and open-heart controls;
- part-ledger selection and the `xiaang-01` inspector;
- visible verification state after changing topology;
- geometry/validation/motion implementation behind those interactions.

The site loaded successfully in this revision. Its six-puzuo column payload
showed 49 named objects: two `xiaang`, a separate `huatouzi`, one `AngShuan`,
and one unsplit `Shuaitou`; `Intermediate` adds one `pupaifang`. The selected
`xiaang-01` inspector in that matched 50-part build reported a
168-fen straight-prism stock, a single insertion vector near
`[0, .84, -.54]`, zero lap clearance, and qualitative join sentences rather
than measured mate faces.

## Strong ideas worth adopting

- Clear museum-like visual hierarchy and a bilingual presentation.
- A collapsed, searchable part ledger that keeps every component selectable.
- A focused inspector and guided piece-by-piece assembly.
- Source links adjacent to explanatory content.
- Preset/topology controls that make the procedural intent obvious.

Our revised frontend adopts the useful interaction pattern—ledger, selected
part evidence, guided assembly, strong hierarchy—without copying geometry or
treating the comparison as authority.

## Physical correctness findings

### 1. “Assembly valid” is not a solid/contact proof

The comparison validator checks identifiers, finite transforms, source fields,
graph order/reachability, and expected counts. It does not compute solid-solid
intersection, declared-vs-undeclared contact, contact dimension/area, load
support, or continuously swept collisions. Consequently the green state cannot
answer the user's core question: whether two finished timbers overlap, merely
touch at a line/point, or meet across an intended face.

This was visible in the UI: open-heart and single-gong combinations could still
report the assembly as valid without a new physical fit proof.

### 2. Exact head-dou/ang contact is only a line

The comparison `Ang` is an extruded straight side prism; the head dou has no
generated reciprocal seat. Reconstructing the actual side polygons from its
source parameters gives these intersections:

| interface | side-section intersection | 3D consequence |
|---|---|---|
| first ang ↔ head dou | one point at `(60, 54)` | a line across the 10-fen extrusion |
| second ang ↔ head dou | one point at `(90, 73)` | a line across the 10-fen extrusion |

The polygons have no positive-area side overlap. This is not automatically a
historical impossibility, but it is an unverified load assumption; the UI and
validator describe it as valid without declaring or sourcing a line-bearing
contract. Juan 4 instead describes the dou on the ang and the fitted riding
mouth: [primary text, 飛昂](https://zh.wikisource.org/wiki/%E7%87%9F%E9%80%A0%E6%B3%95%E5%BC%8F/%E7%AC%AC%E5%9B%9B%E5%8D%B7#%E9%A3%9B%E6%98%82).

### 3. Reciprocal worked mouths are absent

The comparison Ang remains a plain sloped prism at the head seat and most
crossings. The Shuaitou profile does not cut the linggong mouth or generated
ang-following clearance. Those omissions make a plausible silhouette, but the
neighbouring pieces are not a mechanically paired component system.

### 4. Motion vectors are descriptive, not proven paths

The selected ang inspector showed a motion vector around `[0, .84, -.54]` and
zero clearance. Parts travel a direction/clearance prescription, but the
implementation does not continuously test the moving solid against seated and
already removed pieces. The live mid-disassembly state was rechecked at 33/49
seated: the staging is visually dramatic and readable, but it is not a
collision certificate.

### 5. Inventory identity is too coarse at key nodes

The latest default represents Shuaitou as one object and AngShuan as one
object. Juan 17's external-intermediate inventory/plate reconstruction used by
this project requires two physical shuaitou halves for five- through
eight-puzuo and two physical restraint pins while preserving their counted
inventory identity: [juan 17](https://zh.wikisource.org/wiki/%E7%87%9F%E9%80%A0%E6%B3%95%E5%BC%8F/%E7%AC%AC%E5%8D%81%E4%B8%83%E5%8D%B7),
[plate 14-1](https://tjhsieh.github.io/yingzaofashi/webgl1/stl_14-1.html).

The matched six-puzuo ledger also emits 18 rather than 20 `sandou`, 3 rather
than 4 `guazigong`, 4 rather than 5 `mangong`, and zero rather than 5
`qixindou`; it omits the two counted `anqi`. Its two 168-fen lower angs do not
match the prescribed 240/150 stocks. These are source-inventory differences,
not preferences about presentation.

### 6. “Intermediate” uses the wrong base context

Juan 4 says an external-eave intermediate set seats its ludou on the 阑额
lan'e. The live `Intermediate` option instead inserts a `pupaifang`. 普拍方 is
described in the separate 平坐 context later in the sequence. Our own earlier
column/普拍方 wording had the same ambiguity; this audit caused us to correct
the model port and teaching geometry to a horizontal lan'e architrave.

## Visual/UX findings

- The initial dark presentation is coherent and more immediately legible than
  our previous cluttered HUD.
- Full explode sends lower pieces beyond the visible composition; the result
  is more a vertical staging field than an inspectable part gallery.
- Guided mode is the best part of the experience and provides a useful mental
  model for first-time users.
- The inspector explains role and order, but not measured contact faces,
  neighbouring mate surfaces, limitations, or proof method.
- “Valid” is visually prominent while its scope is not, encouraging users to
  read a schema/graph check as a physical or historical verdict.

## Resulting decisions in this project

| comparison gap | implemented response here |
|---|---|
| no solid overlap proof | exact/conservative primitive kernel; any unresolved positive bound fails |
| no contact dimension/area | every joint declares dimension, minimum, load status, evidence, sources; final area is measured |
| line contact silently accepted | line/point equals zero area unless explicitly declared and sourced; current release load paths require faces |
| vector animation | generated multi-segment withdrawal plus continuous dynamic SAT on every segment |
| removed pieces ignored | already parked pieces remain collision obstacles |
| huge exploded field | compact non-overlapping X–Y gallery reached via a safe staging plane |
| one object conflates stock/pieces | explicit physical instances plus `inventory_type`/fractional `inventory_units` |
| inspector lacks proof | selected path, mates, measured areas, evidence grades, limitations, source links, and full audit panel |
| unrestricted green variants | only canonical closed inventories are presets; other builds are rejected or explicitly unsafe/red |
| visually dense contact inspection | selected solid stays opaque, direct joint mates become translucent, and unrelated parts are ghosted |
| renderer could diverge from analytic proof | exact exported triangles receive a second Manifold CSG/topology/sampled-path release audit |

The final row is also a correction to our own previous release claim. The old
exporter concatenated individually closed analytic cells; “watertight” did not
prove that a named part had one exterior shell, so coplanar/interior faces were
visible as shadows and missing-looking surfaces. Export now Boolean-unions the
cells into one canonical B-rep and rejects multiple positive-volume shells.
See [the physical-validation postmortem](PHYSICAL_VALIDATION.md).

## Verdict

The comparison project is a useful interaction and communication reference,
especially after its revision. Its architecture is not sufficient for the
required physical claim. It demonstrates a graph-driven parametric
visualization; this project must demonstrate a source-backed assembly of
finished solids with explicit interfaces and reversible collision-free motion.
Its current animation is procedural only in the weak sense that a stored
vector is scaled: it is not dynamically generated from clearance geometry and
is not collision-verified.
