# AGENTS.md — Procedural Dougong (斗拱)

Song-dynasty dougong bracket-set component system, per the *Yingzao Fashi*
(营造法式, 1103) cai-fen 材分 modular system. Pure-Python parametric core +
three.js viewer. Read this file first; details live in README.md,
docs/VIEWER.md and references/REFERENCES.md (every dimension has a source link).

## Layout

```
dougong/            core package (no dependencies)
  units.py          cai-fen 材分: fen/cun conversion, eight grades (八等材)
  mesh.py           mesh toolkit: boxes/frustums/prisms, Transform, ear-clip caps,
                    unify_winding (edge-consistent outward faces, applied at build)
  component.py      Component (type) + PartInstance (placed identity, step,
                    explode_dir, clearance); Component.build() = _build() +
                    unify_winding — the choke point all exporters go through
  components/       dou.py gong.py fang.py ang.py — TYPES registry; create(name, **overrides)
  assembly.py       PuzuoParams -> BracketSet; PUZUO_PRESETS 4..8; build_preset/build_puzuo
  explode.py        progress-parameter placements (lift clearance then slide)
  verify.py         verify() final-fit, verify_paths() disassembly paths,
                    contacts() support, support_edges() load-path graph
  export/           obj.py, jsonview.py (viewer payload: mesh/dims/sources/meta)
viewer/             index.html + data*.js (generated; do not hand-edit data files)
scripts/            export_all.py, render_preview.py, render_components.py,
                    verify_report.py
tools/              serve.py (dev server: statics + /api/build parametric API),
                    e2e/ (playwright suite: run_tests.js; node modules stay local)
tests/              pytest: components, assembly, explode, verify, inventory
references/         REFERENCES.md — every number + modeling decisions, with links
docs/               VIEWER.md manual, EDU_REVIEW.md (edu review + redesign
                    notes), archive/ (consumed planning docs)
exports/            generated OBJ/JSON
previews/           generated PNGs
```

## Conventions (do not break)

- All dimensions in fen 分 (1 cai = 15 fen high × 10 thick; 足材 21). Coords:
  X transverse (exterior +X), Y longitudinal, Z up. Longitudinal members: rz=90.
- Every part is a first-class object: unique id `step{NN}_{suffix}`, hanzi,
  role, dims_fen, install step, explode_dir, clearance. Never merge geometry.
- Assembly = YZF j.4 arithmetic: dou seat +6 (欹+平), half-lap 深5/深10,
  jump runs 30 (26 for upper 七/八铺作 jumps), 铺作数 = 出跳数 + 3.
- Install order: dou → cross-gong → transverse member; final: 耍头 → 衬方头 →
  替木 → 撩檐方. Explode directions by part class (see assembly.py docstring).
- 绞口/骑槽 notches are COMPUTED (assembly passes), never hand-authored.
- Any change to parts/assembly MUST keep these green:
  `python -m pytest tests/ -q` and `python scripts/verify_report.py`
  (fit + paths + contacts, all presets).
- After geometry/payload changes: `python scripts/export_all.py`
  (regenerates viewer/data*.js + exports/), then `node --check viewer/data.js`.

## Serve / view

```bash
python tools/serve.py [port]        # default 8017; statics + parametric API
# http://127.0.0.1:8017/viewer/index.html   (参数 panel -> GET /api/build?miao=&ang=…)
python -m http.server 8017 --bind 127.0.0.1   # static-only fallback (no API)
```

## Current state

All five presets (四–八铺作) + 偷心/slope variants: zero interpenetration,
zero path collisions, all parts supported; 27 pytest tests pass (incl. member
inventories per YZF layer sequences). Viewer (modular ES modules under
viewer/src/): dataset switcher, part info panel with source links, support
path + display-only mm ruler, ledger search, parametric build panel, and an
educational mode — primary load chain with step-through captions (decluttered:
legend/note collapse into a "?" toggle), follow-load tracing from any part,
bilingual 3D labels, jump-lattice grid + 内→外 orientation cue, a HUD
verification chip (meta.verification / API build report), and a guided
one-part-at-a-time assembly tour with part focus + camera follow
(edu ↔ guide mutually exclusive; see docs/VIEWER.md, docs/EDU_REVIEW.md).
E2E: Playwright suite at tools/e2e/run_tests.js.
