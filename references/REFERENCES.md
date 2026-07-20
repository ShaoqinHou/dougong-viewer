# Evidence ledger — procedural Song dougong

This project models the external-eave intermediate bracket sets (外檐补间铺作)
described in the 1103 *Yingzao Fashi* (《营造法式》). Fen (分) is the
authoritative unit. Every exported component and joint carries stable
`source_ids`; [sources.json](sources.json) resolves those IDs to a title, URL,
source kind, and location.

Evidence grades used in code and the viewer:

- `prescribed`: stated in the text or a closed textual inventory.
- `plate-derived`: reconstructed from an identified *Yingzao Fashi* plate.
- `mechanical`: generated reciprocal surface needed to realize a prescribed
  meeting; it must cite the rule it implements.
- `unresolved`: never release-safe. The strict audit fails it.

The requested visual reference,
[`CCTV-GUGONG-100-19`](https://www.youtube.com/watch?v=n2KIW1PO3DM), is used
for the communication goal of legible piece-by-piece disassembly; it is not a
dimensional authority. Independent models are also comparison sources only.
See [COMPETITOR_AUDIT.md](../docs/COMPETITOR_AUDIT.md) and the
[every-component matrix](../docs/COMPONENT_COMPARISON_MATRIX.md).

## §1 材分 modular system

Primary source: [`YZF-J4-CAI`](https://zh.wikisource.org/wiki/%E7%87%9F%E9%80%A0%E6%B3%95%E5%BC%8F/%E7%AC%AC%E5%9B%9B%E5%8D%B7#%E6%9D%90).

- One cai is 15 fen high by 10 fen thick.
- Qi is 6 by 4 fen; a full-cai member is 21 fen high.
- The eight cai grades change the display conversion from fen to building
  dimensions; generated geometry remains expressed in exact fen.

| grade | cai height (cun) | cai thickness (cun) | 1 fen (cun) |
|---:|---:|---:|---:|
| 1 | 9.00 | 6.00 | 0.60 |
| 2 | 8.25 | 5.50 | 0.55 |
| 3 | 7.50 | 5.00 | 0.50 |
| 4 | 7.20 | 4.80 | 0.48 |
| 5 | 6.60 | 4.40 | 0.44 |
| 6 | 6.00 | 4.00 | 0.40 |
| 7 | 5.25 | 3.50 | 0.35 |
| 8 | 4.50 | 3.00 | 0.30 |

No exact modern millimetre value is claimed for a Song cun. Millimetres in the
viewer are an explicitly approximate convenience; fen drives all fits.

## §2 枓 blocks

Primary source: [`YZF-J4-DOU`](https://zh.wikisource.org/wiki/%E7%87%9F%E9%80%A0%E6%B3%95%E5%BC%8F/%E7%AC%AC%E5%9B%9B%E5%8D%B7#%E6%9E%93).

| generated type | top face (fen) | height | ear / ping / sloped base | mouth |
|---|---:|---:|---:|---|
| `ludou` 栌斗 | 32 × 32 | 20 | 8 / 4 / 8 | 10 wide, 8 deep |
| `jiaohudou` 交互斗 | 18 × 16 | 10 | 4 / 2 / 4 | 10 wide, 4 deep |
| `qixindou` 齐心斗 | 16 × 16 | 10 | 4 / 2 / 4 | 10 wide, 4 deep, 顺身开口 |
| `sandou` 散斗 | 16 × 14 | 10 | 4 / 2 / 4 | 10 wide, 4 deep, 横开口 (90° from 齐心斗) |
| `pingpandou` 平盘斗 | 16 × 16 | 6 | earless | registered corner variant |

Four-ear mouths retain the documented 隔口包耳 barriers
([`YZF-J4-BAOER`](https://zh.wikisource.org/wiki/%E7%87%9F%E9%80%A0%E6%B3%95%E5%BC%8F/%E7%AC%AC%E5%9B%9B%E5%8D%B7#%E6%9E%93)).
The crossing member receives reciprocal pockets generated from the dou's own
barrier dimensions. `jiaohudou_ang` is the same named inventory member with a
plate-derived sloping riding bed, not a new counted component
([`YZF-PLATE-03-2-4`](https://tjhsieh.github.io/yingzaofashi/webgl1/stl_03-2-4.html)).
The directional distinction is geometry, not a label: the primary text calls
the 齐心斗 mouth 顺身 and the 散斗 mouth 横开. Their mouth frames are therefore
orthogonal. Every generated `dou-mouth` contract now compares that frame with
the carried timber's grain axis, centreline, and width before any reciprocal
clearance may be cut.

## §3 栱 arms

Primary sources: [`YZF-J4-GONG`](https://zh.wikisource.org/wiki/%E7%87%9F%E9%80%A0%E6%B3%95%E5%BC%8F/%E7%AC%AC%E5%9B%9B%E5%8D%B7#%E6%A0%B1)
and [`YZF-J4-JOINERY`](https://zh.wikisource.org/wiki/%E7%87%9F%E9%80%A0%E6%B3%95%E5%BC%8F/%E7%AC%AC%E5%9B%9B%E5%8D%B7#%E6%A0%B1).

| generated type | length (fen) | working section | end treatment |
|---|---:|---:|---|
| `huagong` / `dancai_huagong` 华栱 | 72 | 21×10 / 15×10 | four 4-fen petals |
| `nidaogong` 泥道栱 | 62 | 15×10 | four 3.5-fen petals |
| `guazigong` 瓜子栱 | 62 | 15×10 | four 4-fen petals |
| `linggong` 令栱 | 72 | 15×10 | five 4-fen petals |
| `mangong` 慢栱 | 92 | 15×10 | four 3-fen petals |

The generator includes the 3-fen gong-eye relief, surviving qi spine, dou
seats, juansha profile, and reciprocal mouths. The hua-gong mouth is 20 wide
and 5 deep; other gong mouths are 8 wide and 10 deep. At a real crossing the
compiler solves the receiving width from the incoming timber and records the
result as a joint contract instead of relying on display bounding boxes.
`fourth_inner_huagong` and `huatouzi_huagong` are plate/inventory-attested
worked variants and retain their inventory identity.

## §4 昂 and 耍头

Primary text: [`YZF-J4-ANG`](https://zh.wikisource.org/wiki/%E7%87%9F%E9%80%A0%E6%B3%95%E5%BC%8F/%E7%AC%AC%E5%9B%9B%E5%8D%B7#%E9%A3%9B%E6%98%82)
and [`YZF-J4-SHUAITOU`](https://zh.wikisource.org/wiki/%E7%87%9F%E9%80%A0%E6%B3%95%E5%BC%8F/%E7%AC%AC%E5%9B%9B%E5%8D%B7#%E7%88%B5%E9%A0%AD).
Reconstruction sources: [`JAH-ANG-SLOPE`](https://www.jgcm.ac.cn/jah/cn/article/pdf/preview/10.12329/20969368.2022.01003.pdf)
and plates [`YZF-PLATE-14-1`](https://tjhsieh.github.io/yingzaofashi/webgl1/stl_14-1.html),
[`YZF-PLATE-07-2`](https://tjhsieh.github.io/yingzaofashi/webgl1/stl_07-2.html).

- `xiaang` is a 15×10 sloping solid with a 23-fen head reach, a 2-fen tip,
  generated level dou seat, bounded counted-heart mouths, and real vertical
  pin channels.
- `charu_ang` is the four-puzuo inserted-ang member; its counted stock is 40
  fen.
- `huatouzi_huagong` is one continuous worked timber with an exterior ang
  bearing and interior gong arm, as counted in juan 17.
- `angshuan` uses the prescribed 4×2 section (the text permits 4–5 by 2); two
  physical pins cross the generated ang stack.
- `shuaitou` is full-cai 21×10. Its hua-gong-style mouth, ang-following worked
  faces, 6-fen head fall, and final 5-by-2-fen 鹊台 fall are generated. For
  five- through eight-puzuo, juan 17's two-ended stock is two physical pieces,
  each carrying 0.5 inventory unit.

The text does not prescribe one universal ang slope. Canonical presets use the
identified plate reconstructions: 3/5 (four), 3/8 (five/six), and 3/11
(seven/eight). Slope remains a parameter, but a changed value is release-safe
only when the complete solid/contact/motion audit passes.

## §5 Puzuo topology and jump runs

Primary source: [`YZF-J4-SEQUENCE`](https://zh.wikisource.org/wiki/%E7%87%9F%E9%80%A0%E6%B3%95%E5%BC%8F/%E7%AC%AC%E5%9B%9B%E5%8D%B7#%E7%B8%BD%E9%8B%AA%E4%BD%9C%E6%AC%A1%E5%BA%8F).

Puzuo count equals outer jumps plus three. The closed external-intermediate
presets are:

| puzuo | canonical outer members | outer runs | inner runs |
|---:|---|---|---|
| 4 | inserted ang | 30 | 30 |
| 5 | 1 miao + 1 lower ang | 30, 30 | 30, 30 |
| 6 | 1 miao + 2 lower ang | 30, 30, 30 | 30, 30 |
| 7 | 2 miao + 2 lower ang | 30, 26, 26, 26 | 28, 26, 26 |
| 8 | 2 miao + 3 lower ang | 30, 26, 26, 26, 26 | 28, 26, 26, 26 |

Juan 17 reduces the inner side by one *puzuo*, not by an arbitrary visual
layer: canonical eight-puzuo therefore has a seven-puzuo inner side with four
spatial jumps. Plate 07-2's explicitly reduced inner-six-puzuo/three-miao
proposal remains comparison evidence and is not substituted for that primary
topology.

Every run is a parameter but cannot exceed the juan-4 limit of 30 fen. Only
the closed 重栱计心 inventories are presented as release presets. 偷心 and
other topologies require an explicit unsafe request and remain red until a
source-backed inventory and every physical contract pass.

The same sequence text distinguishes the base building context. An external
eave intermediate set (外檐补间铺作) seats its ludou on the 阑额 *lan'e*
architrave. 普拍方 is named later for the separate 平坐/flat-platform context.
Accordingly, released bracket sets expose `lane_architrave` at the ludou
bottom; `pupaifang` remains a registered building component but is not emitted
under this scope. This corrects the project's earlier ambiguous
“column/普拍方” label.

## §6 Tie and cap timbers

Primary source pages: [`YZF-J5-TIMU`](https://zh.wikisource.org/wiki/%E7%87%9F%E9%80%A0%E6%B3%95%E5%BC%8F/%E7%AC%AC%E4%BA%94%E5%8D%B7),
[`YZF-J5-CHENFANGTOU`](https://zh.wikisource.org/wiki/%E7%87%9F%E9%80%A0%E6%B3%95%E5%BC%8F/%E7%AC%AC%E4%BA%94%E5%8D%B7), and
[`YZF-J5-LIAOYANFANG`](https://zh.wikisource.org/wiki/%E7%87%9F%E9%80%A0%E6%B3%95%E5%BC%8F/%E7%AC%AC%E4%BA%94%E5%8D%B7).

- `timu`: 104×12×10 on the linggong in this scope.
- `chenfangtou`: 15×10 section; stock length follows the juan-17 preset and
  its outer end is solved from the eave line rather than centred at the wall.
- `liaoyanfang`: 30×10 section; length is the building/bay parameter.
- `zhutoufang`, `luohanfang`, `suantifang`, `sufang`, and `pupaifang` share the
  cai-fen tie grammar but remain distinct registered identities and roles;
  `pupaifang` belongs to the flat-platform building context, not the released
  external-intermediate assembly.

## §7 Contacts, joinery, and resting places

Text/plate sources are attached to each joint, principally
[`YZF-J4-JOINERY`](https://zh.wikisource.org/wiki/%E7%87%9F%E9%80%A0%E6%B3%95%E5%BC%8F/%E7%AC%AC%E5%9B%9B%E5%8D%B7#%E6%A0%B1),
[`YZF-J4-ANG`](https://zh.wikisource.org/wiki/%E7%87%9F%E9%80%A0%E6%B3%95%E5%BC%8F/%E7%AC%AC%E5%9B%9B%E5%8D%B7#%E9%A3%9B%E6%98%82), and
[`YZF-PLATE-14-2`](https://tjhsieh.github.io/yingzaofashi/webgl1/stl_14-2.html).

Every intended meeting is a `JointContract` naming both part IDs, interface
kind, intended face axis/dimension, minimum area, load-bearing status, evidence
grade, and source IDs. Release presets currently require a positive measured
surface for every load path. A visual line or point is not silently accepted.
Lower-dimensional registrations are measured from the finished solids and
require an explicit sourced, non-load contract from the closed assembly
grammar; an unknown edge or point meeting fails release. The report keeps
required and measured dimensions separate. Generated channel-wall area is
measured separately for a pin inside a subtracted channel.

The final-fit audit also rejects positive-volume solid intersections,
undeclared contacts, insufficient interface area, unsupported parts, missing
parts, unresolved evidence, and inventory mismatches.

The material-overlap release threshold is `0.01 fen³`; contact-coordinate
tolerance is `0.05 fen`. These are numerical tolerances, not intended gaps.
Tiny CSG residues below the threshold remain disclosed. A second independent
gate rebuilds the exact viewer triangles with Trimesh/Manifold and requires
exactly one connected positive-volume, watertight, consistently wound B-rep
per physical part. It performs final-state CSG and samples every exported
motion segment. Its checked artifact is
[`render_mesh_audit.json`](render_mesh_audit.json).

The render-solid failure postmortem, actual contact-dimension semantics,
deterministic motion decision, fail-closed policy, and technical implementation
references are recorded in
[`PHYSICAL_VALIDATION.md`](../docs/PHYSICAL_VALIDATION.md). Those technical
references do not replace the historical authorities above.

## §8 Closed inventory and plates

Juan-17 authority: [`YZF-J17-INVENTORY`](https://zh.wikisource.org/wiki/%E7%87%9F%E9%80%A0%E6%B3%95%E5%BC%8F/%E7%AC%AC%E5%8D%81%E4%B8%83%E5%8D%B7).
Assembly plates: [`YZF-PLATE-06-2`](https://tjhsieh.github.io/yingzaofashi/webgl1/stl_06-2.html),
[`YZF-PLATE-07-2`](https://tjhsieh.github.io/yingzaofashi/webgl1/stl_07-2.html),
[`YZF-PLATE-14-1`](https://tjhsieh.github.io/yingzaofashi/webgl1/stl_14-1.html), and
[`YZF-PLATE-14-2`](https://tjhsieh.github.io/yingzaofashi/webgl1/stl_14-2.html).

The compiler stores a closed inventory contract for each canonical set. It
counts physical split stock through `inventory_type` and `inventory_units`, so
two half-shuaitou pieces equal one prescribed member. Exact required/generated
counts are embedded in every release payload and visible in the proof panel.

## Motion proof and explode API

The installation order is a topological schedule generated from load-bearing
and pin dependencies. For each mechanically eligible removal, the planner
tests prescribed lift, grain-slide, ang-slide, and pin-slide candidates against
the finished solids. A selected path rises to a clear staging plane, crosses
above the model, and descends to a unique 30-fen-margin cell in a compact
footprint-packed shelf gallery beyond the eave. The packing layout is derived
from each generated part's transformed footprint; it changes only the
unsourced display parking field, never the historically claimed seated
transform or contact geometry.

`dougong.verify` checks every entire segment with continuous dynamic SAT; it
does not sample animation keyframes. Already parked pieces remain obstacles.
Reversing the same path is the assembly motion. The viewer and Python API both
interpolate the exported waypoints by arc length.

Parking margin, gallery layout, camera, colors, and animation speed are display
decisions, not Song dimensions.

## Explicit limitations and non-claims

- Scope is external-eave intermediate 重栱计心 sets, four through eight
  puzuo. Corner, column-head, hall/interior, upper-ang, and steal-heart systems
  have registered primitives where useful but no release claim.
- The rounded/琴面 detail of the lower-ang tip is simplified to a straight
  worked profile retaining the prescribed 2-fen point. It is not used as a
  bearing face.
- Shuaitou side chamfers, lower tip chamfers, and half-fen dragon-tooth cuts
  are text-attested but not yet cut. They are exported as component
  limitations and do not participate in a claimed joint.
- The ordinary 鹊台 end profile is not imposed on the eight-puzuo inner
  shuaitou: its third-ang 随昂势 relief occupies the same envelope, and the
  identified plate does not resolve a continuous combined decorative cut.
  The omission is exported on that physical part rather than guessed.
- The exact modern millimetre conversion is unresolved. The optional ruler
  uses the conventional 31.2 mm/cun approximation for display only; fen
  geometry and all audits are unaffected.
- Context lan'e/roof shapes in the teaching view are visibly marked as
  external interfaces, not bracket-set inventory components.

## Reproducible release checks

```text
pytest -q
npm --prefix viewer test
python scripts/verify_report.py
python scripts/export_all.py
pip install -r requirements-audit.txt
python scripts/verify_render_meshes.py --write
```

`scripts/export_all.py` refuses to publish a dataset with any strict error.
The payload exposes proof counts for checked parts, solid pairs, joint
contracts, load joints, motion paths, and swept segments; zero errors and zero
warnings are required for a canonical release. The independent render audit
must also report zero topology errors, boolean failures, and material overlaps.
