# References — Procedural Dougong (斗拱)

Every dimension, proportion, joint and assembly rule used in this project
traces to a source listed here. Component docstrings carry `[ref §N]`
pointers into this file.

Status legend: ✅ verified against source · ⚠️ conflicting sources (variant chosen is documented)

## Primary source

《营造法式》(*Yingzao Fashi*), Li Jie 李诫, 1103 CE — Song dynasty building standard.

- 卷四·大木作制度一 (材 / 栱 / 飞昂 / 爵头 / 枓 / 总铺作次序):
  [newdu.com 四库本 transcription](http://ab.newdu.com/book/s244503.html) ·
  [识典古籍 edition](https://www.shidianguji.com/book/JZ004/chapter/1l6pcmq429k50) ·
  [Chinese Text Project](https://ctext.org/wiki.pl?if=gb&chapter=335152)
- 卷五·大木作制度二 (替木 / 衬方头 / 撩檐方 …):
  [ctext.org juan 5](https://ctext.org/wiki.pl?if=gb&chapter=628125)
- Line-by-line collation with 刘敦桢 (Liu Dunzhen) emendations flagged:
  [daowen.com 铺作制度尺寸做法](https://www.daowen.com/lilun/1905382.html)

## Visual reference

- User's primary visual reference: [《故宫100》第19集 巧夺天工, CCTV纪录 (2014)](https://www.youtube.com/watch?v=n2KIW1PO3DM) ✅
  — 6-min episode on 榫卯结构 / 斗拱承接 with CG assembly sequences.
  (Forbidden City = Ming/Qing work; the Song standard here is modeled from the YZF text.)
- Animated assembly/disassembly 3D model: [Sketchfab "Dougong with animation" by Crawford96](https://sketchfab.com/3d-models/dougong-with-animation-56379b6e72564875b84a89f8857c7b35)
- Physical wood-model piece-by-piece assemblies (Song-style corner sets):
  [五铺作转角 (toutiao)](https://www.toutiao.com/video/7418461930018344246/) ·
  [七铺作转角 (toutiao)](https://www.toutiao.com/video/7405941103897152794/)
- 《营造法式》 CG assembly series index: [bilibili 宋式斗拱 search](https://search.bilibili.com/all?keyword=%E5%AE%8B%E5%BC%8F%E6%96%97%E6%8B%B1)
- Academic parametric grammar: [Shi & Economou, "Dougong Revisited: A Parametric Specification of Chinese Bracket Design in Shape Machine" (2024)](https://www.researchgate.net/publication/384409581_Dougong_Revisited_A_Parametric_Specification_of_Chinese_Bracket_Design_in_Shape_Machine)

---

## §1 材分° modular system — ✅

YZF juan 4 材 section ([newdu](http://ab.newdu.com/book/s244503.html), [ctext](https://ctext.org/wiki.pl?if=gb&chapter=335152)):

- "各以其材之广，分为十五分，以十分为其厚" → **材 cai = 15分 high (广) × 10分 thick (厚)**
- "栔广六分，厚四分" → **栔 qi = 6分 × 4分**
- "材上加栔者谓之足材" → **足材 = 21分 high** (15+6);
  English corroboration: [BioResources (NC State)](https://bioresources.cnr.ncsu.edu/resources/simulation-study-on-the-static-characteristics-of-five-tier-outer-eave-column-head-dougong-bracket-from-the-main-hall-of-nanchan-temple-in-tang-dynasty/), [Cao 2025](https://riviste.fupress.net/index.php/tribelon/article/download/3857/2395)
- 闇栔: the hidden 栔 between stacked gongs (in the 栱眼).

Eight grades (八等材), 材广 × 材厚 in cun; 1分° = 材广/15
([academic table, 建筑史学刊](https://www.jgcm.ac.cn/jah/cn/article/pdf/preview/10.12329/20969368.2025.01015.pdf)):

| Grade | 材广 | 材厚 | 1分° | Application (原文) |
|---|---|---|---|---|
| 一 | 9.0 | 6.0 | 0.60 | 殿身九间至十一间 |
| 二 | 8.25 | 5.5 | 0.55 | 殿身五间至七间 |
| 三 | 7.5 | 5.0 | 0.50 | 殿身三间至殿五间，或堂七间 |
| 四 | 7.2 | 4.8 | 0.48 | 殿三间，厅堂五间 |
| 五 | 6.6 | 4.4 | 0.44 | 殿小三间，厅堂大三间 |
| 六 | 6.0 | 4.0 | 0.40 | 亭榭或小厅堂 |
| 七 | 5.25 | 3.5 | 0.35 | 小殿及亭榭等 |
| 八 | 4.5 | 3.0 | 0.30 | 殿内藻井，或小亭榭施铺作多者 |

- Reduction rule (原文小注): 副阶并殿挟屋材分减殿身一等；廊屋减挟屋一等.
- ⚠️ Textual variant: the 四库本 transcription prints grade 7 as 二分五厘/分 — arithmetically impossible (5.25/15 = 0.35); every collation reads 三分五厘 ([daowen](https://www.daowen.com/lilun/1905382.html)). Model uses **0.35**.
- Fen→mm: 1 宋寸 ≈ 32 mm per [Andrew I-kang Li](http://www.andrew.li/arc4301a/02%20yingzao%20fashi.html) (32.8 mm also attested — Song chi length is debated; mm conversions are approximate).

## §2 斗 blocks — ✅ (YZF j.4 枓 section)

Sources: [newdu](http://ab.newdu.com/book/s244503.html), [daowen](https://www.daowen.com/lilun/1905382.html);
measured corroboration [故宫 PDF](https://www.dpm.org.cn/Uploads/File/2022/01/14/u61e0e7b0d02a6.pdf),
耳:平:欹 = 2:1:2 summary [奈良女子大学 thesis](https://nara-wu.repo.nii.ac.jp/record/2005857/files/ThesisK724.pdf),
bottom-face derivation [知乎](https://zhuanlan.zhihu.com/p/673987214).

| 斗 | face 长×广 | height (耳/平/欹) | 斗口 | 底 (四面各杀) | mouth |
|---|---|---|---|---|---|
| 栌斗 | 32×32 (corner 36) | 20 (8/4/8) | 广10 深8 | 24×24 (杀4) | 十字开口四耳 |
| 交互斗 | 18×16 | 10 (4/2/4) | 广10 深4 | 14×12 (杀2) | 十字开口四耳 |
| 齐心斗 | 16×16 | 10 (4/2/4) | 广10 深4 | 12×12 (杀2) | 顺身开口两耳 |
| 散斗 | 16×14 | 10 (4/2/4) | 广10 深4 | 12×10 (杀2) | 横开口两耳 |

- 斗口 depth = ear height (notch cut through the whole ear zone). 隔口包耳 retaining tabs (栌斗 4×3分, small 2×1.5分) and 欹𥘅 concavity (1 / 0.5分) are documented but not yet modeled.
- 平盘斗 (earless, under 由昂/corner jumps): 高6分 — corner variant, not yet modeled.

## §3 栱 arms — ✅ (YZF j.4 栱 section)

Sources: [newdu](http://ab.newdu.com/book/s244503.html), [daowen](https://www.daowen.com/lilun/1905382.html),
[古建中国](https://www.gujianchina.cn/news/show-8483.html) (令栱 72 rationale).

| 栱 | length | section | 卷杀 | notes |
|---|---|---|---|---|
| 华栱 | 72 | 足材 21×10 (柱头铺作; 补间 单材) | 4瓣 × 4分/瓣 | 底面开口 深5 广20 (包斗耳; 刘校 emends 广16 ⚠️ — model uses 20 原文) |
| 泥道栱 | 62 | 15×10 | 4瓣 × 3.5分 | 上面开口 深10 广8 |
| 瓜子栱 | 62 | 15×10 | 4瓣 × 4分 | 上面开口 深10 广8 |
| 令栱 | 72 | 15×10 (骑栿 足材) | 5瓣 × 4分 | 上面开口 深10 广8 |
| 慢栱 | 92 | 15×10 (骑栿/至角 足材) | 4瓣 × 3分 | 上面开口 深10 广8 |

- 卷杀 profile: 栱头上留6分、下杀9分； the 9分 divided into equal 大分 laid out as 瓣 (原文).
- Notch-depth rule: 华栱 bottom-notch 深5 + cross-gong top-notch 深10 = 15分 → the half-lap cross joint.
- 栱眼 recess (3分 deep, between the three dou seats) documented, not yet modeled.
- 足材 usage per 原文: 华栱 (柱头铺作), 令栱/慢栱 when 骑栿 or at corners; 计心/偷心 governs whether cross-gongs exist on a jump, not their section.
- Length variants (not modeled): 里跳华栱 −2分, 七铺作以上 second 里外跳 −4分.

## §4 昂 levers — ✅ (YZF j.4 飞昂 section)

Sources: [newdu](http://ab.newdu.com/book/s244503.html), [识典古籍](https://www.shidianguji.com/book/JZ004/chapter/1l6pcmq429k50), [daowen](https://www.daowen.com/lilun/1905382.html).

- Section 广厚如材: 单材 **15×10分** (角昂 21×10).
- Head rule: 自上一材垂尖向下，从枓底心下取直，其长 **23分**; 自斗外斜杀向下，留厚 **2分** (tip thickness); 昂面中䫜 2分.
- Tip styles: 琴面昂 / 批竹昂 (原文).
- Placement: 凡昂安枓处，高下及远近皆准一跳.
- 华头子 (wedge supporting the first ang in the dou mouth): 自斗口外长 9分，刻两卷瓣每瓣长4分 (刘校 4.5 ⚠️).
- 昂上坐斗: 四/五铺作并归平; 六铺作以上 昂上斗再向下 2–5分.
- 昂栓: 广4–5 × 厚2分, pinning ang to gong (入栱身之半或三分之一).
- 昂尾 (interior): 至下平槫; 彻上明造用挑斡; 用平棊者安蜀柱叉昂尾; 当柱头以草栿/丁栿压之.
- **Slope: deliberately unfixed in YZF** — [《营造法式》四题议, 建筑师](http://thearchitect.cabp.com.cn/ch/reader/create_pdf.aspx?file_no=20220310&flag=1&journal_id=jzs&year_id=2022).
  Best-documented ideal value **3/11 ≈ 0.273** ([陈彤, 建筑史学刊](https://www.jgcm.ac.cn/jah/cn/article/pdf/preview/10.12329/20969368.2022.01003.pdf), 98–99% agreement with recorded 角昂 lengths);
  measured Jin examples ≈ 0.3 ([故宫 善化寺三圣殿测图](https://www.dpm.org.cn/Uploads/File/2024/09/09/u66de63120d297.pdf)).
  **Model: slope is a parameter, default 3/11.**
- Number of 下昂 per set (总铺作次序): 四铺作 1 (或插昂) · 五铺作 1 · 六铺作 2 · 七铺作 2 · 八铺作 3.

## §5 Global rules — ✅ (总铺作次序)

Sources: [newdu](http://ab.newdu.com/book/s244503.html), [识典古籍](https://www.shidianguji.com/book/SK1192/chapter/1l9lamv8oej3i), [daowen](https://www.daowen.com/lilun/1905382.html).

- **铺作数 = 出跳数 + 3** (constant 3 = 栌斗层 + 耍头层 + 衬方头层): [知乎](https://zhuanlan.zhihu.com/p/702589894), [gujian.vip](https://www.gujian.vip/sys-nd/96.html).
- Jump spacing: 每跳之长，心不过 **30分**；传跳虽多，不过150分 (华栱条).
  Per-图样 realizations (secondary, from [daowen](https://www.daowen.com/lilun/1905382.html)):
  四/五/六铺作 30分/jump 里外同； 七铺作 外30+26+26+26 里28+26+26; 八铺作 外30+26×4 里28+26+26.
- 计心造: 逐跳上（下昂之上亦同）安栱. 偷心造: 逐跳上不安栱而再出跳或出昂.
- 单栱 vs 重栱: 单栱 = 每跳令栱上只用素方一重 = 两材一栔 (**36分**/jump vertical);
  重栱 = 瓜子栱上施慢栱、慢栱上用素方 = 三材两栔 (**57分**/jump vertical).
- 素方 on 泥道栱 = 柱头方; on jumps = 罗汉方; each 素方 = 一材 15×10分
  (inferred from 材-counting clauses; measured corroboration 华严寺壁藏 "高厚如材" [大同古城保护研究会](http://www.dtgcbh.cn/dtgcbhxfyjh/wabs/201701/23851463a5554d17b0195e16cb9fc9eb.shtml)).
- 里跳 rule: 凡铺作并外跳出昂，里跳及平坐只用卷头；铺作数多者里跳减一铺或两铺.

## §6 Layer-by-layer stacking sequences — ✅

Layer lists per [daowen 铺作制度尺寸做法](https://www.daowen.com/lilun/1905382.html) (drawn from YZF 图样七–二十九 analysis);
vertical arithmetic from j.4 (栌斗 20分; 单栱 jump 36分; 重栱 jump 57分). All 重栱计心造 unless noted.

- **四铺作单杪** (出一跳): ①栌斗 → ②一跳华栱 (足材, 与泥道栱十字交于栌斗口) → 跳头交互斗 → 令栱+耍头相交 → 替木/撩檐方. 壁内: 泥道栱+慢栱承柱头方. Vertical: 栌斗20 + 华栱21 + 交互斗10 + 令栱15 (+替木12/撩檐方30).
- **五铺作单杪单下昂** (出两跳): 外 — ①栌斗 ②一跳华栱 ③二跳华栱带华头子+下昂一根 ④耍头 ⑤衬方头; 里转五铺作重栱出两抄并计心. 各跳30分.
- **六铺作单杪双下昂** (出三跳): 外 — ①栌斗 ②一跳华栱 ③第一下昂 ④第二下昂 ⑤耍头 ⑥衬方头; 里转五铺作重栱出两抄并计心.
- **七铺作双杪双下昂** (出四跳): 外 — ①栌斗 ②③两跳华栱 ④⑤两跳下昂 ⑥耍头 ⑦衬方头; 里转六铺作重栱出三抄并计心. 外跳 30/26/26/26, 里跳 28/26/26.
- (八铺作: 双杪三下昂, 里转六铺作三抄; 外 30+26×4.)

Ancillary members:
- 耍头 (爵头): 足材 21×10; 自斗心出长 **25分**, 随跳加长; 开口与华栱同 (底面深5广20); crosses 令栱 above 齐心斗. YZF j.4 爵头条 ([newdu](http://ab.newdu.com/book/s244503.html)).
- 衬方头: 单材 **15×10**; 前至檐方后至昂背或平棊方. [ctext j.5 line 17](https://ctext.org/wiki.pl?if=gb&chapter=628125).
- 替木: 厚10; lengths 单斗上96 / 令栱上104 / 重栱上 **126**; 两头各下杀4、上留8 (→ **高12**), 3瓣×4分卷杀. [ctext j.5 lines 49–51](https://ctext.org/wiki.pl?if=gb&chapter=628125).
  ⚠️ Height conflict: 四库本 reads 高二十一份; four modern sources read 高12分 and 12 is internally consistent (上留8+下杀4=12) — [知乎](https://zhuanlan.zhihu.com/p/12254644108), [moonstone.fun](https://www.moonstone.fun/2024/12/12/%e5%a4%a7%e6%9c%a8%e4%bd%9c-%e6%9b%bf%e6%9c%a8%e3%80%81%e5%8d%b7%e6%9d%80/), [bilibili](https://www.bilibili.com/opus/1010372935929561089). **Model uses 12.**
- 撩檐方: section ≈ **30×10分** (当心间之广加材一倍 = double-height fang). [ctext j.5 line 42](https://ctext.org/wiki.pl?if=gb&chapter=628125), [百度百科](https://baike.baidu.com/item/%E6%A9%81%E6%AA%90%E6%9E%8B/2965595?fromModule=lemma_inlink).

## §7 Joinery & assembly order — ✅

Joint rules (j.4, [newdu](http://ab.newdu.com/book/s244503.html) / [daowen](https://www.daowen.com/lilun/1905382.html)):

- 十字斗口 in the dou ear: 出跳者十字开口四耳; 隔口包耳 tabs lock the gong.
- Half-lap crossing: 华栱 bottom-notch 深5/广20, cross-gongs top-notch 深10/广8 (5+10 = 15分 cai height).
- 昂 seated in 斜开镫口 (上大下小) for 第二昂以上; 昂栓 pins; 耍头 开口与华栱同.

Bottom-up installation order (daowen layer sequences + j.4 平坐 note 柱上安搭头木→普拍方→斗栱):

1. 普拍方/阑额 → 2. 栌斗 → 3. 泥道栱 + 一跳华栱 (十字交入栌斗口; 华栱在下、泥道栱在上)
4. 泥道栱上散斗+慢栱+柱头方 (壁内重栱) → 5. 二跳华栱 或 华头子+第一下昂
6. 跳头交互斗 → 7. 计心横栱 (瓜子栱→慢栱→罗汉方) per jump → 8. 第二下昂 (斜镫口)
9. 最上跳交互斗+令栱 → 10. 耍头 (与令栱交) → 11. 衬方头 → 12. 替木 → 13. 撩檐方 → 昂栓/木削 pinning.

## Modeling decisions (documented, not YZF prescriptions)

1. **卷杀/seat reconciliation**: petal runs are laid from the tip per the 制度; within ±5分 of each end dou-seat centre the bottom edge is flattened to a seat. Inner petal steps fall inside the bearing dou and are hidden, as in built examples.
2. **Cross-gong top-notch width modeled 10分** (原文 reads 广8分): the crossing member is 10 wide, so an 8-wide notch is physically impossible; YZF's own 随所用 ("cut as needed") clause covers fitting the notch to the member. Depths stay per 原文 (top 10 / bottom 5).
3. **绞口 (crossing notches) are computed, not guessed**: wherever a transverse member passes through a longitudinal member above the dou mouths, the longitudinal member gets a bottom notch (随所用 clause). Sizing is direction-aware: hoisting members (昂, 耍头, 衬方头) travel the member's full height during removal → **through-slot**; sliding members (杪) need only their path band (seated band + 5分 lap clearance). 耍头/衬方头 get **stepped 骑槽 undersides** riding over 昂 tails/里跳抄 backs (制度: "骑槽者前后各随跳"); a tail segment vanishes where the barrier's back rises above the rider's top — the real 相绞 outcome.
4. **昂 seats**: the 下昂's underside has a flat bearing seat through the bearing dou/gong zone and out to the dou's outer face (what the 斜开镫口 does in built examples); a genuinely flat level seat is cut in its back under the head dou (昂上坐斗归平 — the head dou gets ~170分² face contact, not a line). The 昂尖 wedge (留厚2, 中䫜2, 琴面/批竹) still needs the 图样 reconstruction — tip is a plumb cut at the documented 23分 reach.
5. **华头子** is modeled as a two-petal wedge whose step heights follow the actual ang underside (computed per jump/slope); emitted only in 计心造 (in 偷心造 the ang rests directly on the 斗口, no wedge gap).
6. **耍头 beak**: the documented 鹊台斜杀 (自上棱斜杀向下6分, from the 令栱's outer face forward) is modeled — it is exactly what lets the 替木 sit flat. 龙牙口 remains unmodeled (text-only attestation).
7. **Install order** (derived from installability, consistent with §7): a jump's dou before anything it carries; cross gong （瓜子栱） into the Y-slot before the transverse member (杪/昂/里跳抄） into the X-slot — so disassembly takes the transverse member out first and the gong lifts/slides free; final order 耍头 → 衬方头 → 替木 → 撩檐方 per §7. 算桯方 sits on 散斗 on the inner 令栱 ends.
8. **Disassembly directions by part class** (all verified collision-free by `verify_paths`): dous, 昂, 华头子， 耍头， 衬方头 hoist straight up (the 骑槽/绞口 notches make vertical paths provably clear; horizontal slides over rising 昂 tails are provably impossible); longitudinal members (gongs, fangs, 替木） slide along their own axis (+Y) — a half-lap cross joint separates that way; transverse 杪 （华栱） lift 5分 lap clearance then slide along their axis (+X outer, −X inner 抄）.
9. **齐心斗** is a registered component but does not appear in the default 柱头铺作 stacks (its documented uses are 平坐出头木/corner cases, j.4 枓 section).
10. **Fine joinery not modeled**: 栱眼 recesses (3分), 隔口包耳 tabs, 欹𥘅 concavity, 昂栓 pins, 斜镫口 diagonal dou notches (the ang's flat seats model their *function*), 闇栔 fillers (the +6 gap emerges from the dou dims instead).
11. mm conversions use 1 宋寸 = 31.2 mm in `units.py`; the literature gives 32.0–32.8 mm (§1) — flagged approximate (fen units are exact regardless).

## Verification tooling

`dougong/verify.py` — converts every part to world-space primitives (AABBs + sloped trapezoids):

- `verify(bs)` — final-fit interpenetration: **all five sets + 偷心/steep-slope variants: zero** (tol 0.01 fen³).
- `verify_paths(bs)` — simulates disassembly in reverse install order along the real paths: **all five sets + variants: zero collisions**.
- `contacts(bs)` — primitive-level face-contact report: **no unsupported parts**; the head-dou↔ang seat measures ~170分².
- `scripts/verify_report.py` prints all three. `tests/` (27 tests): dimensions, layer-by-layer vertical arithmetic, explode semantics, fit, paths, contacts.
- The same summary rides in every viewer payload as `meta.verification`
  (`scripts/export_all.py`), displayed as a status chip in the viewer.

**Scope, stated plainly** (what "CLEAN" does and does not prove): box/box
and trapezoid/box overlap are integrated analytically; trapezoid/trapezoid
overlap is *sampled* against bounding boxes; contacts are computed on
primitive bounding boxes, not full meshes. This is a strong regression
guard over the generated sets — not a general constructive-solid proof.

## Non-claims (modeling defaults, not sourced dimensions)

These numbers are chosen for the viewer/demo and carry **no** YZF or
measured-study authority:

- explode spacing `DEFAULT_GAP = 25分` and the 5分 lap-clearance lifts —
  readability values; the *paths* they serve are verified, the distances
  are not historical.
- viewer family colors, label styling, camera framing angles.
- `SONG_CUN_MM = 31.2` (see Modeling decisions item 11): display-only mm
  ruler; fen is the authoritative unit everywhere.
- context geometry in education mode (column stub, roof slab) — schematic
  teaching aids marked 示意, not generated YZF members.
- `about` texts and role one-liners — authored summaries; the sourced
  numbers are the dims tables and §1–§7 entries.

## Unresolvable / not confirmed (research pass verdict)

1. Exact Song 寸→mm value (32.0 vs 32.8 both attested).
2. 替木 height: 12分 chosen over 四库本 21分 (see §6).
3. 交栿斗 length 24分 (原文) vs 34分 (刘校) — interior variant, not modeled.
4. Explicit 柱头方/罗汉方 section is inferred (15×10), not directly prescribed.
