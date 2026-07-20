# Construction Proof Lab viewer

Run `python tools/serve.py 8017`, then open
`http://127.0.0.1:8017/viewer/index.html`.

## Reading the screen

- The centre is the finished-solid model. Drag to orbit and wheel to zoom.
  Stable 0%/100% endpoints reframe automatically; **Frame** remains available
  after an intermediate scrub or manual orbit.
- The left rail states the exact model scope, part/jump/joint counts, strict
  result, family inventory, and selected-part proof.
- The right ledger is the real installation sequence. Each row is a physical
  `PartInstance`, including split stock and pins—not a grouped display layer.
- The bottom control is the assembly API: 0% is the compact exploded gallery;
  100% is the final resting assembly. Only one part travels per sequence
  window.

## Inspecting a component

Select a timber in the model or ledger. The left rail shows:

- ID, type, install step, inventory identity/units, and generated dimensions;
- evidence grade and explicit limitations;
- the actual seated-to-parking waypoints and motion kind;
- every declared mate, interface kind, measured contact dimension/area,
  required minimum, pass/fail state, load status, evidence grade, and source
  IDs;
- for every dou mouth, an independent mating-frame row showing mouth/grain
  axis error, centreline offset, mouth/member widths, and the contract's
  expected lateral gap;
- a support route from that member to the ludou/阑额 interface;
- direct source links from the payload's machine-readable catalogue.

With **Fit** enabled, the selected solid stays opaque, declared mates become
translucent, unrelated timbers are ghosted, and the audited path is cyan.
Clicking a mate row selects that physical neighbour.

## Proof panel

The green badge is only shown when the embedded complete audit passes. Open it
to inspect:

- checked parts and all solid pairs;
- joint/load-joint counts, measured interfaces, and mating-feature frames;
- motion path/segment counts;
- exact required/generated juan-17 inventory;
- blocking diagnostics for any unsafe proposal.

Static payloads without an audit never inherit a green state. A build with any
overlap, misoriented/miscentred/mis-sized mating feature,
unexplained/insufficient contact, unsupported part, inventory/evidence
problem, or path collision is blocked.

## Motion and guide

**Assemble**, **Disassemble**, the play button, and the slider all drive the
same exported paths. Waypoints are interpolated by arc length. The path planner
uses the physical withdrawal appropriate to each member (lift, grain slide,
ang slide, or pin slide), moves above a clear staging plane, then parks the
piece in a unique gallery cell beyond the eave.

The footprint-packed gallery derives each disjoint 30-fen-margin cell from the
generated part's transformed footprint, instead of repeating the longest
member across a whole grid row or column.

The release audit checks complete swept segments with continuous dynamic SAT.
It includes parts already parked in the gallery; they do not disappear from
the physical problem.

**Guide** walks one installation step at a time and can follow the active part.
**Load** traces the measured support chain. Roof/阑额 context is visibly
marked as an external building interface and is not counted as bracket-set
timber.

## Parameter builder

The browser calls `/api/build` and receives the same payload/audit used by
static exports. Supported controls are:

- canonical puzuo 4–8 (which closes the miao/ang inventory);
- one run per canonical spatial jump, each in `(0, 30]` fen: outer counts are
  1–5 for puzuo 4–8 and inner counts are 1, 2, 2, 3, and 4 respectively;
- ang slope in the documented/reconstructed range;
- cai grade 1–8;
- building/bay fang length.

Strict mode refuses both invalid parameters and buildable-but-failed geometry.
**Unsafe inspection** is an explicit diagnostic gate: it may load a failed
proposal with a red proof panel, never as a valid set. Unsupported topology is
rejected before construction rather than dressed as a preset.

Example:

```text
/api/build?miao=2&ang=3&runs=30,25,24,23,22&inner_runs=27,25,24,22&slope=.3&grade=8&fang_length=180
```

## Deep links and static deployment

`?set=4` through `?set=8` select release-audited canonical datasets. Removed
experimental links such as `?variant=touxin` deliberately resolve to an error
instead of stale green geometry.

Static hosting can display exported canonical sets. The parameter builder
requires the Python server/API. Asset revision queries are pinned in source so
new deployments do not mix a new UI with stale geometry payloads.

## Automated frontend proof

```bash
npm --prefix viewer test
```

The frontend tests cover canonical dataset exposure, deep-link rejection,
arc-length multi-segment path interpolation, exact home/parking endpoints,
piecewise global sequence windows, frame-rate-independent playback, and every
builder preset's canonical outer/inner topology. The release interaction review in
`docs/EDU_REVIEW.md` records the browser-exercised model load, selection/mates,
proof disclosure, explode/intermediate/assemble states, strict and unsafe
parameter flows, responsive layouts, and console result.
