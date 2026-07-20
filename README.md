# Procedural Song Dougong (斗栱)

A source-backed component and assembly system for four- through eight-puzuo
external-eave intermediate bracket sets in the *Yingzao Fashi* (1103).

The model is not a merged visual prop. Every physical piece has a stable ID,
named type, generated mesh, fen dimensions, inventory identity, final
transform, joint contracts, evidence/source IDs, limitations, and a reversible
collision-checked assembly path.

## What is release-proven

- 29 registered parametric component types; canonical assemblies contain 34,
  54, 65, 87, and 106 physical pieces.
- Closed juan-17 inventories for canonical 重栱计心 four–eight-puzuo sets.
- Final solids with no material interpenetration above the declared 0.01-fen³
  threshold and no unexplained contacts; sub-threshold CSG residues are
  disclosed, not rounded away.
- Positive measured surface area for every load-bearing joint; a line or point
  is never silently treated as a bearing face.
- Continuous dynamic-SAT proof of every motion segment against seated and
  already parked pieces.
- The Python and browser viewers consume the same generated, arc-length
  interpolated paths.
- A second release gate reconstructs the exact shipped render triangles,
  requires one connected positive-volume watertight B-rep per physical part,
  runs final Manifold CSG, and samples every path segment independently of the
  analytic kernel.

Evidence, links, non-claims, and exact limitations are in
[references/REFERENCES.md](references/REFERENCES.md). Stable machine-readable
source records are in [references/sources.json](references/sources.json). The
latest independent-project review is [docs/COMPETITOR_AUDIT.md](docs/COMPETITOR_AUDIT.md).
The matched audit of all 29 registered types is
[docs/COMPONENT_COMPARISON_MATRIX.md](docs/COMPONENT_COMPARISON_MATRIX.md).
The renderer-failure postmortem and fail-closed solid/contact/path contract is
[docs/PHYSICAL_VALIDATION.md](docs/PHYSICAL_VALIDATION.md).

## Run and verify

```bash
pytest -q
npm --prefix viewer test
python scripts/verify_report.py
python scripts/export_all.py
pip install -r requirements-audit.txt
python scripts/verify_render_meshes.py --write
python tools/serve.py 8017
```

Open `http://127.0.0.1:8017/viewer/index.html`. Three.js is vendored; the
viewer itself needs no CDN.

The export command regenerates canonical JSON, OBJ, exploded OBJ, and viewer
payloads. It refuses to emit any set whose strict audit fails.

## API

```python
from dougong.assembly import PuzuoParams, build_preset, build_puzuo

bracket_set = build_preset(5)
report = bracket_set.audit()
assert report.ok

for part in sorted(bracket_set.parts, key=lambda item: item.step):
    print(part.step, part.instance_id, part.name)
    print(part.transform, part.assembly_path, part.component.source_ids)

positions = bracket_set.placements(t=0.42)  # 0 apart, 1 assembled

# Same canonical topology, fitted to different jump runs/bay stock.
room_fit = build_puzuo(PuzuoParams(
    miao=2,
    ang=3,
    runs=[30, 25, 24, 23, 22],
    inner_runs=[27, 25, 24, 22],
    ang_slope=0.3,
    grade=8,
    fang_length=180,
))
assert room_fit.audit().ok
```

Strict parameters require a canonical `(miao, ang)` topology, one positive run
per jump (at most 30 fen), a supported slope, cai grade 1–8, and the closed
计心 inventory. The Python core can construct noncanonical research proposals
only with `unsafe=True`; that never makes them release-valid. The browser keeps
topology closed and uses “Unsafe inspection” only to load a physically failed,
otherwise buildable proposal with red diagnostics.

## Architecture

```text
dougong/
  units.py          cai/fen and grade conversion
  mesh.py           boxes, frustums, worked prisms, exact solid metadata
  render_solid.py   canonical single-solid Boolean B-rep for every exporter
  component.py      Component type and physical PartInstance identity
  components/       dou, gong, ang, fang, concealed joinery registry
  contracts.py      joints, inventory, evidence, validation diagnostics
  assembly.py       canonical compiler, reciprocal fitting, path planner
  explode.py        one progress parameter over generated waypoints
  verify.py         solids, contacts, support, inventory, continuous motion
  export/           JSON/viewer/OBJ adapters
viewer/
  index.html        3D proof lab and parameter UI
  src/              state, renderer, ledger, evidence and build panels
references/
  REFERENCES.md     human-readable research decisions and limitations
  sources.json      stable source-ID catalogue used by payloads
  render_mesh_audit.json  independent exact-render collision artifact
```

New palace systems can register another `Component`, emit `PartInstance`s and
joint/inventory contracts, then reuse the verifier, motion planner, exporters,
and frontend. Geometry is not considered safe merely because it can be
generated: the audit remains the release gate.

## Viewer

The interface exposes the canonical dataset, proof scope, physical inventory,
searchable installation ledger, selected part, measured mates, support route,
evidence links, limitations, actual path waypoints, guided assembly, and strict
parameter builder. See [docs/VIEWER.md](docs/VIEWER.md).
