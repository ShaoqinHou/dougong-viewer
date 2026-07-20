# Physical validation and assembly-path architecture

This document records the release decision made after the 2026-07-19 visual
failure review. It is both a postmortem and the contract future palace modules
must satisfy.

## Decision: neither implementation as shipped

The independent Dougong Assembly Lab is a strong interaction reference: its
guided mode, searchable ledger, bilingual hierarchy, and obvious topology
controls make the model easier to learn. Its inspected implementation scales a
stored motion vector and validates identifiers, graph structure, sources, and
counts; it does not prove finished-solid separation, contact area/dimension,
or the continuous swept path. Those ideas are adopted only at the UX level.

This project already had the stronger historical and mechanical foundation:
named physical pieces, `cai-fen` rules, closed inventories, reciprocal fitting,
explicit joint contracts, a dependency schedule, and continuous dynamic SAT.
But the shipped renderer exposed an important flaw. A component's analytic
primitive cells were concatenated as if they were one render boundary. Each
cell was closed, so the old test could call the result “watertight,” while
interior and coplanar faces still reached the GPU. Those faces produced
z-fighting, dark patches, missing-looking surfaces, and misleading visual
clipping. A watertight *collection* is not necessarily one valid component
solid.

The resulting architecture is therefore a hybrid with a corrected geometry
boundary:

1. retain the source-backed analytic cells as the construction and proof
   authority;
2. compile each physical part to exactly one canonical Boolean B-rep for every
   renderer/exporter;
3. measure the finished relationship independently of the joint's requested
   relationship;
4. generate deterministic, mechanically constrained paths and prove every
   segment continuously;
5. fail closed on any unknown contact, invalid solid, or path collision.

## One physical part, one render solid

`dougong.render_solid.canonical_mesh` converts every positive-volume analytic
cell to an independent Manifold input, unions the cells, and accepts the result
only when it is exactly one connected, positive-volume, consistently wound,
watertight solid. It also verifies exterior extents against the analytic
component. Zero-volume Boolean dust may be discarded; a second
positive-volume island is a hard failure.

JSON and OBJ exporters use this same canonical mesh. They no longer serialize
the raw overlapping/coplanar construction cells. This removes internal faces
and makes the geometry inspected by a user the geometry checked by the render
release gate. The kernel choice follows the Manifold project's documented
guarantee that Boolean operations over manifold inputs produce manifold
output
([`MANIFOLD-CAD-KERNEL`](https://github.com/elalish/manifold/wiki/Manifold-Library)).

The two proof layers intentionally remain independent:

- the analytic layer uses the parametric convex cells for exact fitting,
  contact arithmetic, support contracts, and continuous motion;
- the render layer reconstructs the exact shipped triangles with
  Trimesh/Manifold, rejects multiple shells or bad topology, performs final
  Boolean intersections, and samples every exported path segment.

Both must pass. Agreement between them guards against either a construction
kernel error or an export/renderer divergence.

## Resting-position semantics

Every joint declares two named part IDs, required contact dimension, minimum
measure, load status, evidence grade, and source IDs. The audit separately
reports what the finished geometry actually achieves:

| measured dimension | meaning | permitted structural use |
|---:|---|---|
| 2 | face, measured in fen² | may carry load when area and evidence pass |
| 1 | line, measured in fen | explicit non-load registration only |
| 0 | point/lower-dimensional boundary | explicit non-load registration only |
| -1 | clear gap | only an explicitly named fitted-clearance relation |

A load-bearing contract always requires a positive face. A line or point can
never be promoted to support. Recurring lower-dimensional meetings described
by the Song sequence/plates are admitted only through a closed type-pair
grammar and are labelled `boundary-registration`. An unknown face, line, or
point contact is a release-blocking error. Positive-volume intersection above
0.01 fen³ is also release-blocking; smaller numerical residues are disclosed
in the machine-readable report rather than hidden.

Provisional joinery labels are reconciled after every reciprocal cut. This is
necessary because a later ang relief or pin channel can turn an initial
crossing into a face, edge, point, or real clearance. The viewer shows both
“required” and “measured” values so the contract cannot conceal the finished
result.

### Semantic mating frames precede clearance cuts

Volume and contact alone are necessary but not sufficient. A perpendicular
timber can be cut around a wrongly oriented mouth until the two finished
solids no longer overlap, even though the manufactured features could never
assemble as declared. Every supported joint kind therefore has an independent
feature-frame inspector. For `dou-mouth`, it proves all of the following from
the parametric component and placed transforms:

- the mouth corridor and carried timber grain axes are parallel in plan;
- the two feature centrelines coincide within 0.05 fen; and
- the generated mouth/member width gap matches the joint contract.

Ordinary gong/fang mouths require zero gap. The prescribed four-fen concealed
qi inside a ten-fen qixin mouth explicitly declares its six-fen total lateral
gap; this is data on that relationship, not a component-name exception in the
validator. Strict construction raises before a bad feature can reach the
clearance compiler. Unsafe inspection retains the mismatch and the original
collision, while the fitter is forbidden to cut either part into a false
pass. The audit serializes each axis, centreline, and width metric for the
viewer.

This gate was added after the 2026-07-20 `sandou` failure: the factory role
correctly said 横开 but generated the same 顺身 local-X mouth as `qixindou`.
Across presets 4–8 that made every one of 104 inspected sandou mouth
relationships perpendicular to its carried member. The generic clearance
pass then placed compensating bottom notches in those members, so zero-volume
and positive-contact checks both passed. The source definition now generates
`sandou` along local Y (90° from `qixindou`), the compensating cuts disappear,
and the semantic gate reproduces the old failure immediately.

## Procedural motion and assembly

Assembly order is a topological schedule derived from load and pin
dependencies. The path planner does not assign a decorative offset. For each
eligible removal it:

1. generates candidates from the member's real installation mode—vertical
   lift, timber-grain slide, ang slide, or pin slide;
2. tests withdrawal from the fitted final location;
3. clears a computed staging plane above the current assembly;
4. crosses to a unique compact gallery cell; and
5. treats both seated pieces and already parked pieces as obstacles.

Each complete linear segment is checked with continuous dynamic SAT, including
face normals and unique edge-cross-edge axes
([`CCD-DYNAMIC-SAT`](https://www.jcad.cn/en/article/doi/10.3724/SP.J.1089.2024.20070)).
Reversing the same waypoints is the reassembly motion, so explosion and
assembly share one proof. The viewer uses arc-length interpolation over those
exported waypoints.

Generic RRT-Connect was evaluated
([`OMPL-RRTCONNECT-EVALUATED`](https://docs.ros.org/en/rolling/p/ompl/generated/classompl_1_1geometric_1_1RRTConnect.html))
but not adopted for release paths. It is useful for broad robot configuration
spaces, while these timbers have source- and face-constrained withdrawal
directions. A sampled planner would add nondeterminism and still require the
same continuous collision certificate. Deterministic candidate generation
plus exact segment proof is faster, reproducible, and mechanically legible
here.

## Fail-closed and bounded operation

Normal presets and parameter builds cannot export when any of these occurs:

- empty, disconnected, non-manifold, or extent-divergent component solid;
- final material overlap or an unresolved conservative overlap bound;
- missing, misoriented, miscentred, or mis-sized mating feature frames;
- undeclared face, line, or point contact;
- insufficient bearing area, missing support, or unresolved evidence;
- inventory mismatch; or
- collision on any assembly/disassembly segment.

`unsafe=True` is an explicit research/inspection request. It never changes a
failed build into a release-valid one, and the browser presents its diagnostics
in red.

The contact verifier uses a shared AABB broad phase and one deterministic
narrow-phase classification per relevant pair. On the current reference
machine, the strict seven-puzuo audit (87 parts, 201 joints) completes in about
98 seconds; eight-puzuo (106 parts, 232 joints) completes in about 137 seconds.
These are release-time proofs. Their generated meshes, contacts, diagnostics,
and waypoints are precomputed in the published payload, so viewer interaction
does not rerun the exhaustive audit.

## Release evidence

`scripts/export_all.py` refuses to emit a preset whose analytic audit fails.
`scripts/verify_render_meshes.py --write` then verifies the exact exported
triangles and writes `references/render_mesh_audit.json`. The public build is
publishable only after both gates, the Python suite, the viewer suite, and a
visual seated/motion check pass.

Technical references in this document explain implementation choices; they
are not historical dimensional authorities. Historical dimensions and
component claims remain tied to the primary/plate sources in
`references/REFERENCES.md`.
