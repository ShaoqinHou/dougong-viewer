# Procedural Dougong (斗拱)

A parametric component system for Song-dynasty dougong bracket sets, built on
the *Yingzao Fashi* (营造法式, 1103 CE) cai-fen 材分 modular system.

- **Real identity** — every part (斗 dou blocks, 栱 gong arms, 昂 ang levers,
  枋 fang ties, 替木, 耍头…) is a named, typed, parametrically generated
  object with its documented role and dimensions — never merged geometry.
- **Real proportions** — the cai-fen system drives everything; each number is
  documented with a source link in [`references/REFERENCES.md`](references/REFERENCES.md).
- **Real assembly** — bracket sets (铺作) assemble per the YZF 总铺作次序
  stacking rules; assembly order and spatial relationships are explicit data.
- **Explode API** — one progress parameter positions every part along its
  real assembly path, for documentary-style take-apart / reassembly viewers.

## Quickstart

```bash
python -m pytest tests/            # 27 tests: proportions, assembly, explode
python scripts/render_components.py            # previews/components/*.png
python scripts/render_preview.py --puzuo 5 -t 0 0.5 1   # explode sequence
python scripts/export_all.py       # viewer/data*.js + exports/*.obj/.json
```

Then serve and open the viewer (three.js is vendored — no internet needed):

```bash
python tools/serve.py            # statics + parametric API, default port 8017
# http://127.0.0.1:8017/viewer/index.html       (?set=7, ?variant=touxin|slope03)
# static-only fallback: python -m http.server 8017 --bind 127.0.0.1
```

The viewer offers: a dataset switcher (四–八铺作 + 偷心/slope variants), a
parametric build panel (杪/昂/runs/计心/偷心/slope/材等, strict-by-default
verification with an expert override), a rich per-part info panel (role,
dimensions, source links), a searchable part ledger, a captioned guided
assembly tour, bilingual 3D labels, and an educational load-path mode
(primary chain step-through + follow-load tracing + schematic context).
Manual: [`docs/VIEWER.md`](docs/VIEWER.md).

## Using the system

```python
from dougong.assembly import build_preset, build_puzuo, PuzuoParams

bs = build_preset(5)                       # 五铺作单杪单下昂 (39 parts)
bs = build_puzuo(PuzuoParams(miao=2, ang=2, jixin=False))   # custom variant

for part in bs.parts:                      # first-class part identity
    print(part.instance_id, part.name, part.transform.offset)

placements = bs.placements(t=0.42)         # explode/reassemble API
# -> {instance_id: Transform} with every part on its real assembly path
```

Parameters: cai grade (八等材), 杪/昂 jump counts, per-jump spacing, 计心/偷心,
ang slope (YZF deliberately fixes none — 3/11 default, see references §4).

## Architecture (built to grow)

```
dougong/
  units.py        cai-fen 材分: fen/cun conversion, the eight grades
  mesh.py         dependency-free mesh toolkit (boxes, frustums, prisms)
  component.py    Component (type) + PartInstance (placed identity)
  components/     dou.py gong.py fang.py ang.py — TYPES registry
  assembly.py     PuzuoParams -> BracketSet (YZF stacking arithmetic)
  explode.py      progress-parameter placements along assembly paths
  export/         OBJ / JSON / viewer-data.js exporters
```

Extension points for the future palace generator:

- **New component families** (columns, beams, roof): subclass `Component`,
  implement `build()`, register in `components/TYPES` — they immediately get
  identity, parametrics and export.
- **New building systems**: compose `PartInstance` lists like `assembly.py`
  does; `explode.placements` and the exporters work on any such list.
- **Viewers**: consume `placements(t)` (Python) or `viewer/data*.js`
  (same math in JS) — see `viewer/index.html` and `scripts/render_preview.py`.

## Verification

- `tests/` (27 tests) — documented dimensions; 五铺作 vertical arithmetic
  layer by layer against YZF j.4; explode-path semantics; physical integrity;
  member inventories per set against the YZF layer sequences.
- `python scripts/verify_report.py` — three checks for every set:
  final-fit interpenetration (zero), disassembly path collisions (zero),
  support contacts (no floating parts; head-dou seat ≈170分² face contact).
  Scope, stated plainly: box/box and trapezoid/box overlap are analytic,
  trapezoid/trapezoid overlap is sampled against bounding boxes, and
  contacts use primitive bounding boxes — a strong regression guard, not a
  general constructive-solid proof. The same summary is embedded in
  `viewer/data*.js` as `meta.verification` (shown as a chip in the viewer).
- `previews/` — rendered components, assembled sets and explode sequences.

## Scope & documented simplifications

柱头铺作, 重栱计心造, 外跳+里跳 sides; ang slope is a parameter; fine joinery
(斜镫口, 隔口包耳, 昂栓, 栱眼, 昂尖 wedge) is documented but not yet modeled.
Full list with sources: [`references/REFERENCES.md`](references/REFERENCES.md)
("Modeling decisions"). No git repo is initialized here — all deliverables
are plain files in this folder.
