# AGENTS.md — Procedural Dougong (斗拱)

Song-dynasty dougong bracket-set component system, per the *Yingzao Fashi*
(营造法式, 1103) cai-fen 材分 modular system. Pure-Python parametric core +
three.js viewer. Read this file first; details live in README.md,
docs/VIEWER.md and references/REFERENCES.md (every dimension has a source link).

## Layout

```
dougong/            core package (no dependencies)
  units.py          cai-fen 材分: fen/cun conversion, eight grades (八等材)
  mesh.py           analytic boxes/frustums/prisms and convex proof cells
  render_solid.py   canonical single-solid Boolean B-rep for export/rendering
  component.py      Component (type) + PartInstance (placed identity, step,
                    explode_dir, clearance)
  components/       dou.py gong.py fang.py ang.py — TYPES registry; create(name, **overrides)
  assembly.py       PuzuoParams -> BracketSet; PUZUO_PRESETS 4..8; build_preset/build_puzuo
  contracts.py      joints, inventory, evidence, validation diagnostics
  joint_features.py semantic mating frames checked before clearance cuts
  explode.py        progress-parameter placements over generated waypoints
  verify.py         final solids/contacts/inventory/evidence/continuous motion
  export/           obj.py, jsonview.py (viewer payload: mesh/dims/sources/meta)
viewer/             index.html + data*.js (generated; do not hand-edit data files)
scripts/            export_all.py, render_preview.py, render_components.py,
                    verify_report.py, verify_render_meshes.py
tools/              serve.py (dev server: statics + /api/build parametric API)
tests/              pytest: components, assembly, explode, verify, inventory
references/         REFERENCES.md — every number + modeling decisions, with links
docs/               VIEWER.md manual, EDU_REVIEW.md interaction/visual review,
                    COMPETITOR_AUDIT.md, archive/ (consumed planning docs)
exports/            generated OBJ/JSON
previews/           generated PNGs
```

## Conventions (do not break)

- All dimensions in fen 分 (1 cai = 15 fen high × 10 thick; 足材 21). Coords:
  X transverse (exterior +X), Y longitudinal, Z up. Longitudinal members: rz=90.
- Every part is a first-class object: stable instance ID, hanzi, role,
  dims_fen, inventory identity/units, install step, joint contracts, sources,
  limitations, final transform and generated assembly path. Never merge
  physical instances.
- Assembly = YZF j.4 arithmetic: dou seat +6 (欹+平), half-lap 深5/深10,
  jump runs 30 (26 for upper 七/八铺作 jumps), 铺作数 = 出跳数 + 3.
- Install order and support dependencies are solved explicitly. Withdrawal is
  member-aware (lift, grain slide, ang slide or pin slide), clears one staging
  plane, then parks in a compact collision-checked X–Y gallery.
- 绞口/骑槽 notches are COMPUTED (assembly passes), never hand-authored.
- Any change to parts/assembly MUST keep these green:
  `python -m pytest tests/ -q` and `python scripts/verify_report.py`
  (fit + paths + contacts, all presets).
- After geometry/payload changes: `python scripts/export_all.py`
  (regenerates viewer/data*.js + exports/), then `node --check viewer/data.js`.
- Release after export also requires `python scripts/verify_render_meshes.py
  --write` with `requirements-audit.txt`; it independently tests the exact
  shipped triangles and updates `references/render_mesh_audit.json`.
- Never serialize raw analytic cell soups as a display mesh. Every physical
  part must pass `canonical_mesh`: one connected, positive-volume, consistently
  wound, watertight B-rep. See `docs/PHYSICAL_VALIDATION.md`.

## Serve / view

```bash
python tools/serve.py [port]        # default 8017; statics + parametric API
# http://127.0.0.1:8017/viewer/index.html   (参数 panel -> GET /api/build?miao=&ang=…)
python -m http.server 8017 --bind 127.0.0.1   # static-only fallback (no API)
```

## Current state

All five closed 重栱计心 presets (四–八铺作) pass the strict release audit:
zero material final overlaps/contacts above the declared 0.01-fen³ threshold,
exact inventory, measured load faces, and collision-free continuous paths.
The exhaustive suite is 46/46; the final independent report covers 346 named
parts, 770 joints, 13,378 solid pairs, 1,732 motion segments, and 17,320
interior render-path samples. Noncanonical topology is never advertised as a release
preset. The viewer exposes the same audit and paths, a searchable physical
ledger, measured mate faces, limitations/source links, a strict/unsafe build
gate, compact explosion, load tracing, labels, and guided one-part assembly.
See docs/VIEWER.md and docs/EDU_REVIEW.md for the current interaction proof.
