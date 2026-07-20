# Interaction and visual review

Reviewed through 2026-07-20 against the local service and freshly regenerated
viewer datasets. Chrome was driven through the visible controls as a first-time
visitor, including the 958-pixel release viewport and the earlier narrow/mobile
and tablet passes. Read-only DOM inspection was used only to confirm displayed
values; it did not substitute for clicks, typing, sliders, orbiting, playback,
or parameter submission.

## User journeys exercised

| journey | observed result |
|---|---|
| Open default five-puzuo | 54 named parts, 116 joint contracts, 270 swept segments, strict pass, 0 errors/path issues |
| Open full proof | exact Juan 17 inventory, one canonical solid per physical part, measured joints, continuous paths, and proof-kernel description |
| Select `xiaang` from ledger | identity, limitations, generated withdrawal, measured mates/support chain, evidence grades and source links visible |
| Mobile ledger → detail handoff | selected-part evidence opens and scrolls directly to the timber instead of the assembly summary |
| Scrub to 50% | 27/54 seated; the installed prefix remains at home and the remainder follows exported paths |
| Five-puzuo step 52 | guided follow/orbit isolates the terminal `qixindou` between the two seated `sandou`; the center and flanks remain distinct at both oblique and profile views |
| Frame full n=8 explode | 0/106 seated in a visible footprint-packed 647×492-fen gallery; no part disappears and no release path issue is introduced |
| Guided assembly | step 1 shows only 栌斗, its role caption, one active highlight, and previous/next/play/follow/exit controls |
| Play n=8 from 100% → 0% → 100% | visible disassembly reaches `Apart`, endpoint framing shows all 106 parked pieces, reverse playback restores `Assembled` and 106/106 seated |
| Switch to canonical seven/eight-puzuo | n=7 shows 87 parts/201 joints; n=8 shows 106 parts/232 joints; both display strict pass with complete geometry and clean flat faces |
| Builder eight-puzuo preset | visible form supplies five outer runs and four inner runs; the obsolete reduced three-inner-run proposal is no longer substituted |
| Feasible eight-puzuo room fit | `30,25,24,23,22` outer, `27,25,24,22` inner, slope `.3`, grade 8, 180-fen ties: strict pass, 106 parts, 229 joints, 5,565 pairs, 531 swept segments |
| Adjacent infeasible room fit | changing only the last inner run to 23 fen is blocked with the named 240.000-fen³ second-`xiaang`/high-inner-`anqi` overlap and continuous path diagnostics; unsafe remains off |

The fresh release/timing tab recorded no console warnings or errors. An
auxiliary automation-attached build tab recorded three Chrome extension
message-channel-close errors at attachment time; they had no application stack
or source and did not recur in the fresh release tab. Static dataset switching,
proof opening, ledger search/selection, parameter entry, checkbox policy,
range scrubbing, guided stepping, orbiting, and full playback were exercised
through visible controls.

## Visual issues found and fixed during the review

1. **End-on ties dominated the first camera.** A global bounding sphere made
   long 方 members look like vertical slabs and left the bracket stack tiny.
   The camera now fits per-member world bounds in camera space, looks mainly
   down the building axis, and reserves the actual header/rail/motion-bar area.
2. **Selected evidence was hidden on mobile.** Selection already changed the
   sheet, but left it scrolled at the model summary. It now lands at the
   selected timber and its first contact rows.
3. **Inspection leaked into guide mode.** A previously selected path could
   obscure the guided first piece. Guide entry now clears ordinary selection;
   an empty model click also clears inspection.
4. **Narrow headers clipped controls.** Mobile and tablet widths now use
   intentional two-row control groups. No horizontal scrollbar or unreachable
   rightmost action remains at the tested widths.
5. **Slope wording implied a universal default.** The ang role now says the
   canonical presets use 3/5, 3/8, or 3/11, matching the source/reconstruction
   policy and generated presets.
6. **Rendered solids showed holes and false flat-face shadows.** Numeric hair
   vertices are removed before prism triangulation, near-coincident frustum
   events are normalized, and the renderer no longer performs a destructive
   second weld after the validated Manifold result. All 135 unique canonical
   generated solids now produce one watertight outward shell.
7. **The fully exploded n=8 viewport looked empty.** The former square-cell
   gallery repeated each long timber's width/height across a whole row/column.
   Deterministic footprint-aware shelves reduce its center range from roughly
   1,712×1,520 to 647×492 fen while retaining disjoint 30-fen-margin cells and
   the same proof-checked physical path grammar. Stable endpoints auto-frame.
8. **Playback speed depended on display refresh rate.** Free and guided motion
   now integrate real elapsed time, preserve dropped-frame remainder, clamp
   stable endpoints, and ignore pre-click elapsed time on the first frame.
9. **The n=8 builder exposed the wrong interior topology.** Its preset still
   used the comparison plate's reduced three-inner-run proposal. It now emits
   the canonical four inner runs, with a frontend regression checking all
   outer/inner preset counts.

## Evidence shown in the interface

The selected-part panel distinguishes source-backed claims, plate-derived
reconstruction and mechanical inference; lists explicit limitations; displays
the actual path waypoints; reports every mate's measured contact area and
minimum; and links to the source catalog. The proof panel separately states
what the solid, contact and continuous-motion kernels establish. This avoids
using a visual green badge as an unspecified historical or physical claim.

The primary load-chain mode remains deliberately schematic: column and roof
are marked external context, recorded contacts are distinct from inferred
bridges, and the user can trace a selected timber to the base. It does not turn
an inferred context hop into a generated dougong component.
