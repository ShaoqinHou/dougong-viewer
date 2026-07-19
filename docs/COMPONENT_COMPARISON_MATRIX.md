# Every-component source and comparison audit

Audited 2026-07-19 against the current live revision of the
[Dougong Assembly Lab](https://song-dougong-lab.houshaoqin.chatgpt.site/).
The primary authority is the 1103 *Yingzao Fashi*, especially
[juan 4](https://zh.wikisource.org/wiki/%E7%87%9F%E9%80%A0%E6%B3%95%E5%BC%8F/%E7%AC%AC%E5%9B%9B%E5%8D%B7)
and the exact external-eave intermediate inventories in
[juan 17](https://zh.wikisource.org/wiki/%E7%87%9F%E9%80%A0%E6%B3%95%E5%BC%8F/%E7%AC%AC%E5%8D%81%E4%B8%83%E5%8D%B7).
The comparison project is used only to expose differences; agreement with it
is never treated as historical proof. The exact observed live-build facts and
asset hashes are preserved in
[`competitor_current_2026-07-19.json`](../references/competitor_current_2026-07-19.json).

## Matched prescription: six-puzuo external intermediate

The closest like-for-like comparison is our canonical six-puzuo external-eave
intermediate, double-gong, counted-heart set against its `6 / Intermediate /
double / registered` controls. This comparison is intentionally at the same
puzuo count and placement setting, not between unrelated defaults.

| Juan 17 counted stock | source requires | ours | other project | finding |
|---|---:|---:|---:|---|
| `huagong` 单材华栱 | 1 | 1 | 2 generic huagong | Other build does not preserve the separate combined-stock identity below. |
| `huatouzi_huagong` 外华头子内华栱 | 1 | 1 | 0; split into huatouzi + generic huagong | Source describes one named worked stock; ours preserves it as one solid. |
| `nidaogong` 泥道栱 | 1 | 1 | 1 | Count agrees. |
| `linggong` 令栱 | 2 | 2 | 2 | Count agrees. |
| `shuaitou` 耍头 stock | 1 | 1 as two physical 0.5 pieces | 1 unsplit object | Source inventory and plate require one counted stock but two installable halves in this assembly. |
| `chenfangtou` 衬方头 | 1 | 1 | 1 named object | Count appears to agree; the other UI does not expose the juan-17 stock-length derivation. |
| `ludou` 栌斗 | 1 | 1 | 1 | Count and headline envelope agree. |
| `anqi` 闇栔 | 2 | 2 (46/76 stock) | 0 (`qi` is a different generic type) | Missing counted stock and concealed registration system. |
| `angshuan` 昂栓 | 2 | 2 × 4×2×95 | 1 × 5×2×28 | Count and length conflict with the matched juan-17 entry. |
| `guazigong` 瓜子栱 | 4 | 4 | 3 | One missing. |
| `mangong` 慢栱 | 5 | 5 | 4 | One missing. |
| `xiaang` 下昂 | 2 | 240 and 150 | 2 × 168 | Count agrees; matched stock lengths do not. |
| `jiaohudou` 交互斗 | 5 | 5 | 5 | Count agrees; ours distinguishes the two riding-ang instances geometrically. |
| `qixindou` 齐心斗 | 5 | 5 | 0 | All five counted-heart blocks are missing despite “registered” heart mode. |
| `sandou` 散斗 | 20 | 20 | 18 | Two missing. |

Our 65 physical parts exceed the 15-row stock ledger because split stock,
concealed pins, and contextual ties remain first-class installable objects.
Every inventory-bearing object is reconciled back to the exact source count.
The comparison's 50 objects do not satisfy this closed inventory.

## All 29 registered component types

“Canonical use” means emitted by at least one released four- through
eight-puzuo external-intermediate preset. “Registered only” means the real
identity exists for future grammars but is not silently inserted into the
current historical scope.

| Our registered type | Source rule and our generated identity | Same-type comparison at matched parameters | Justified verdict |
|---|---|---|---|
| `angshuan` 昂栓 | Juan 4 gives 4–5×2 section and penetration through the ang backs; juan 17 fixes two pins and preset lengths. Six-puzuo emits two 4×2×95 solids with matching channels. | One `AngShuan`, 5×2×28. | Our count/length follows the exact six-puzuo inventory. Their section is within the textual range, but the single short pin cannot implement the stated matched stock or reciprocal channels. |
| `anqi` 闇栔 | Qi section 6×4; juan 17 counts 46/76-fen stocks; plate 14-2 resolves exposed 42/72 spans and pins. | No `anqi`; generic `qi` is catalogued. | Ours preserves the counted hidden filler and its engagement. A generic qi is not an equivalent inventory identity. |
| `anqi_pin` 暗销 | Plate 14-2-derived 2×4×14 concealed pin, zero inventory units because it is joinery hardware. Four appear in six-puzuo. | No same type or pin-channel system. | Plate-derived and explicitly graded; absent in the other assembly. |
| `charu_ang` 插昂 | Four-puzuo-only 40-fen inserted ang; 15×10, canonical 3/5 slope, exact first-jump extent. | No distinct inserted-ang type in the current catalog. | Registered and emitted only where juan 17 calls for it; no matched competitor object to validate. |
| `chenfangtou` 衬方头 | 15×10 section; preset stock length and fitted underside follow juan 5/17. Six-puzuo is 90 fen. | Named component exists; geometry is a plain tie in the inspected build and its source length is not shown. | Identity agrees, but their fit and matched stock length remain unproved. Ours compiles the actual neighbouring cuts and measures them. |
| `dancai_huagong` 单材华栱 | 72×15×10 external-intermediate stock, distinct from full-cai 21-high `huagong`. Inventory key remains `huagong`. | Only generic `huagong`; six-puzuo uses two. | Other build loses the source's 单材 vs combined-stock distinction. Ours keeps type and inventory identity separate. |
| `fourth_inner_huagong` 第四抄内华栱 | Eight-puzuo worked inner arm: 25-fen tail plus plate-attested continuation following the first-ang underside. | No distinct worked variant; generic huagong logic is reused. | Registered/emitted only in eight-puzuo. The other catalog cannot express this identified stock geometry. |
| `guazigong` 瓜子栱 | Juan 4: 62×15×10, 10×10 top mouth, four-petal juansha and worked seats. | Headline envelope matches; six-puzuo emits 3 instead of 4. | Their basic proportion is useful corroboration, but the matched inventory is short and reciprocal fit is not measured. |
| `huagong` 华栱 | Juan 4 full-cai projecting arm: 72×21×10 with 20×5 bottom mouth. Used where the topology calls for full-cai work. | Generic 72-length huagong silhouette. | Headline length agrees; ours additionally distinguishes full-/single-cai stock and compiles reciprocal mouths. |
| `huatouzi` 华头子 | Juan 4: 9-fen exterior projection and two petals. Registered standalone, but not emitted as a separate object where juan 17 specifies combined stock. | One separate huatouzi in six-puzuo. | Their decomposition conflicts with the matched named stock. Ours avoids counting/assembling a separate wedge in that preset. |
| `huatouzi_huagong` 外华头子内华栱 | One continuous worked timber, source-counted once in every released preset. Exterior bearing and interior gong are one mesh and one identity. | Missing; represented as separate huatouzi + generic huagong. | Ours follows the exact inventory wording and plate; their split changes both identity and joinery. |
| `jiaohudou` 交互斗 | Juan 4 envelope 18×16×10, 4/2/4 zones, 10-wide cross mouth and 包耳. | Envelope/count (5) agree in six-puzuo. | Headline agreement is good; their validator does not prove mouth-to-member surface area or barriers. Ours does. |
| `jiaohudou_ang` 骑昂交互斗 | Same counted 交互斗 identity, but with a generated plate-derived riding bed matching the actual ang-back seat. | No separate type; ordinary `jiaohudou` is placed on ang. | This difference is material: their reconstructed ang/dou side polygons meet only at a point (a line after extrusion), while ours creates/measures a bearing surface. |
| `liaoyanfang` 撩檐方 | Juan 5 double-height 30×10 section; length is a bay/building parameter (150 default), not claimed as universal stock. | 136×10×30 in the inspected build. | Section agrees. Neither 136 nor 150 is historical without a bay context; ours explicitly exposes and labels length as an interface parameter. |
| `linggong` 令栱 | Juan 4: 72×15×10, 10×10 top mouth, five-petal end work. Two in six-puzuo. | Same headline dimensions and count. | Proportional agreement; ours adds generated seats, mouths, and measured terminal contacts. |
| `ludou` 栌斗 | Juan 4: 32×32×20, 8/4/8 zones, 10×8 cross mouth, 4-fen inset and 包耳. External-intermediate base sits on 阑额 per the sequence text. | Envelope broadly agrees. “Intermediate” inserts a 普拍方 below it. | We corrected our earlier ambiguous column/普拍方 label to the exact 阑额 interface. Their placement conflates external-intermediate with the separate 平坐/普拍方 context. |
| `luohanfang` 罗汉方 | Distinct one-cai 15×10 longitudinal tie above jump-head slow gongs; length is parametric. | Named fang, generally 126 fen in the inspected generator. | Identity is comparable; absolute length is contextual. Ours declares it zero inventory units and proves each generated seat instead of presenting a universal length. |
| `mangong` 慢栱 | Juan 4: 92×15×10, 10×10 mouth, four 3-fen petals. Five in matched inventory. | Headline dimensions agree; only 4 in matched build. | One source-required slow gong is missing there. Our five reconcile exactly. |
| `nidaogong` 泥道栱 | Juan 4: 62×15×10 central arm with worked centre and four-petal ends. One in matched inventory. | Dimensions/count agree. | Both identify the member; only ours proves its mouths, supports, and undeclared contacts. |
| `pingpandou` 平盘斗 | Juan 4 earless 16×16×6 block. Registered for future corner/由昂 grammar; not substituted into straight intermediate presets. | Catalog type exists; not used in the matched set. | No disagreement in current scope. Registration is not a claim that a corner set has been completed. |
| `pupaifang` 普拍方 | Registered for the 平坐/flat-platform building context named later in the juan-4 sequence; intentionally absent below external-eave intermediate presets. | A 132×24×15 `pupaifang` is inserted when “Intermediate” is selected. | Their context choice is unsupported for the compared scope: the primary sequence says the intermediate ludou sits on 阑额. |
| `qixindou` 齐心斗 | Juan 4 square 16×16×10 counted-heart block with 10-wide longitudinal mouth. Juan 17 requires five in six-puzuo. | Catalog type exists, but the matched “registered” build emits zero. | This is a clear inventory/topology defect in the comparison; ours emits and fits all five. |
| `sandou` 散斗 | Juan 4 directional 16×14×10 end block with 10-wide mouth. Juan 17 requires 20 in six-puzuo. | Envelope agrees; matched build emits 18. | Two source-required blocks are absent there; ours emits 20 and measures every seat. |
| `shuaitou` 耍头 | Full-cai 21×10, hua-gong-style 20×5 mouth, 6-fen head fall plus final 5-by-2 鹊台 fall. One counted stock becomes two installable 0.5 pieces. | One unsplit object. | Their single object cannot reproduce the plate/inventory assembly order or reciprocal crossing. Ours retains both physical identity and stock accounting. |
| `suantifang` 算桯方 | Distinct innermost one-cai longitudinal tie at the roof/ceiling interface; contextual length. | No exact same type; closest generic/tie fang. | Ours keeps the named role. A generic timber match is insufficient for component identity. |
| `sufang` 素方 | Reusable one-cai 15×10 plain-fang generator behind named tie identities; not used to erase their names. | Named `sufang` plus a generic timber type. | Shared primitive is reasonable, but our assembly instances remain named `zhutoufang`/`luohanfang`/`suantifang`; generic timber is never accepted as historical identity. |
| `timu` 替木 | Juan 5: 104×12×10, upper/lower working and three-petal ends. | 104×10×12. | Headline dimensions agree exactly. Ours additionally works and measures its three terminal supports. |
| `xiaang` 下昂 | Juan 4: 15×10, 23-fen head, 2-fen tip, reciprocal 镫口 and level head-dou seats. Juan 17 fixes six-puzuo stocks at 240/150; canonical slope 3/8. | Two 168×15×10 prisms, rise 42, head 23, tip 2; straight vector `[0,.84,-.54]`, zero clearance. | Shared section/head/tip are encouraging. Their stock lengths contradict the matched inventory, mouths/seats are absent, head-dou contact is line-only, and motion is not collision-planned. |
| `zhutoufang` 柱头方 | Named one-cai wall-line longitudinal tie above the central stack; contextual length. | Named fang, broadly same rectangular family. | Identity and section are comparable. Ours records exact mates and does not claim its default bay length as a universal Song measurement. |

## Extra comparison-project types

- `shangang` and `xiewedge` are catalogued but are outside the released
  external-eave lower-ang scope and do not appear in the matched assembly.
  Their presence is not evidence that an upper-ang grammar is complete.
- Its generic `qi` does not replace the juan-17 `anqi` stocks, installed spans,
  concealed pins, or inventory identity.
- Its generic `timber` is useful software scaffolding but does not satisfy the
  requirement that every historical part remain named and typed.

## Final-contact and motion comparison

The current comparison validator proves a finite, reachable, ordered assembly
graph. It does **not** calculate solid intersection, contact area/dimension,
undeclared contact, load support, or swept collision. Its motion remains one
straight `insertionVector`/distance/clearance formula; no dynamic path planning
or collision-driven rerouting was found in the current assets.

Our generator first compiles reciprocal geometry, then declares every intended
meeting, rejects undeclared contacts and overlaps, solves a reversible
multi-segment path against seated and already parked solids, and continuously
checks each entire segment. As an independent implementation check, the exact
render triangles also pass Manifold CSG for all 13,378 final pairs and 17,310
sampled interior path states; see
[`render_mesh_audit.json`](../references/render_mesh_audit.json).
