# Interaction and visual review

Reviewed 2026-07-18 against the final local service and freshly regenerated
viewer datasets. The browser was used as a first-time visitor at narrow mobile
and 1050-pixel tablet widths; source hooks were not substituted for the visible
flows.

## User journeys exercised

| journey | observed result |
|---|---|
| Open default five-puzuo | 54 named parts, 130 joint contracts, strict pass, 0 errors/path issues |
| Open full proof | exact Juan 17 inventory, 54 single solids, 130 measured joints, 54 continuous paths, proof-kernel description |
| Select `xiaang` from ledger | identity, limitation, five-segment withdrawal, 12 mates, measured areas, support chain, grades and source links visible |
| Mobile ledger → detail handoff | selected-part evidence opens and scrolls directly to the timber instead of the assembly summary |
| Scrub to 50% | 27/54 seated; the installed prefix remains at home and the remainder follows exported paths |
| Frame full explode | 0/54 seated in the compact X–Y parking gallery; no release path issue |
| Guided assembly | step 1 shows only 栌斗, its role caption, one active highlight, and previous/next/play/follow/exit controls |
| Play from 0% | reaches 100%, `Assembled`, and 54/54 seated |
| Switch to canonical eight-puzuo | 106 named parts, 228 joints, 106 paths, strict pass |
| Unsafe four-puzuo fit (24-fen runs) | strict mode refuses it with one named final overlap and 29 path issues (32 errors total) |
| Same fit with explicit unsafe opt-in | proposal loads with a red blocking chip and retains all diagnostics; it is never presented as valid |
| Non-default eight-puzuo room fit | `30,25,24,23,22` outer runs, `27,25,24` inner runs, slope `.3`, grade 8 and 180-fen ties pass and load: 106 parts, 236 joints, 5,565 pairs, 530 segments |

The final browser console was empty. Static dataset switching, proof opening,
ledger search/selection, parameter entry, checkbox policy, range scrubbing,
guided stepping, and full playback were exercised through visible controls.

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
