# Educational mode — headless review (pre-redesign)

Reviewed: 2026-07-18, via the rebuilt E2E harness (Playwright chromium headless,
`tools/e2e/shots/j-edu.png`, plus payload analysis of `viewer/data.js` = 五铺作).

## What the current mode does

Toggle 教育模式 load path → for every part, its single strongest support edge
(max contact area from `meta.support_edges`) is drawn as an arrow from the
part's center to its supporter's center; a grey cylinder ("column") and a
translucent slab ("roof") appear as context; `eduNote` explains the colors.

## What's confusing (evidence)

1. **Arrows are invisible.** They connect part *centers*, so the shafts are
   buried inside solid timber. In `shots/j-edu.png` (edu mode ON) not one
   arrow is discernible — the old test only asserted the group's visibility
   flag, never that anything can be seen.
2. **No readable path.** Even if visible, "best edge per part" is a forest of
   disconnected hops, not the primary chain (roof → 撩檐方 → 替木/令栱 →
   昂/华栱 → 交互斗 → 栌斗 → 柱) the explainer text describes. The user
   cannot trace load from eave to column.
3. **Context geometry reads wrong.** The "column" renders as an unlabeled grey
   rod floating off the set's lower side; the "roof" is a dark streak
   top-left. Neither says what it is; nothing marks them as 示意/context.
4. **The support graph is sparse and does NOT reach the column.**
   五铺作: 21 edges over 39 parts; no edge has 栌斗 as supporter, so a pure
   graph-walk from any part can never arrive at 栌斗/柱. ~18 parts have no
   support edge at all (they are held sideways by half-laps, not stacked by
   gravity). A redesign must therefore build the primary chain from the edges
   *plus* the canonical assembly structure (types + install steps), and say so.
5. **No labels, no guidance.** Parts are unnamed in 3D; there is no way to
   step through the assembly or the chain one piece at a time; the only
   explanation is one static paragraph for the whole mode.

## Redesign requirements (from the phase spec)

- Show the PRIMARY load chain, not every edge; step through it, and follow
  load from any clicked part down to the column.
- Toggleable bilingual (中文+EN) labels on key parts in the 3D view.
- Guided step-through assembly: one part at a time, one-line explanation per
  part from its `role` text.
- Column/roof clearly marked as context. Schematic/technical visual language,
  layered so a realism pass can come later.

*(Redesign notes appended below after implementation.)*

## Redesign notes (2026-07-18, implemented)

Edu mode was rebuilt around the **primary load chain** instead of the raw
support-edge forest. New pure module `viewer/src/educhain.js` (no three.js/DOM,
node-tested) computes routes; `viewer/src/scene3d.js` renders them; `main.js`
wires the UI; `index.html` adds the 标注 labels / 导览 guide buttons, the
`#chainBar` / `#guideBar` caption bars and label CSS. Labels use the single
vendored `viewer/vendor/three/addons/renderers/CSS2DRenderer.js` (three r160).
How each review point was resolved:

1. **Invisible arrows → raised arc tubes outside the timber.** Each link is a
   quadratic-bezier arc whose control point is pushed horizontally away from
   the model axis (lift 18–30 fen, scaled by hop length) and lifted, with a
   cone arrowhead at the supporter end. Recorded contacts are solid tubes,
   inferred links dashed tube segments (8 dashes), the active link pulses
   (yellow ↔ light yellow, yellow band chosen so pixel tests match at any
   phase). Endpoints come from the two parts' AABBs (`contactPoints`), not
   part centers. Test (v) proves visibility by GL pixel readback along the
   projected arc (`sampleActiveLink()` hook: arrow-colored pixels along the
   shaft, apex third sampled separately). Evidence: `shots/edu-chain-step.png`,
   `shots/edu-overview.png`.
2. **No readable path → primary chain + step-through.** `primaryChain()`
   yields roof(示意) → 撩檐方 → 替木 → outer 令栱 → 交互斗 → 昂/华栱 → … →
   栌斗 → 柱(示意) for every dataset (四–八铺作, 偷心, slope03; ang-less sets
   pass 华栱). ◀ ▶ buttons and ← → keys walk link by link: current part
   emissive-highlighted (cool blue 0x2f6fb0, distinct from selection
   0x7a4a12), the edge flowing into it pulses, `#chainBar` shows
   `n / N · name` plus a bilingual one-line caption (hanzi + type + EN gloss +
   one-line `role`) and the link kind (实线 recorded / 虚线 inferred / 示意
   context). Clicking any part in edu mode traces **its** load path
   (`followLoad`) as an animated route with a sweeping highlight; clicking it
   again or empty space returns to the chain. Evidence: `shots/edu-chain-step.png`,
   `shots/edu-follow-load.png`; tests (q), (s).
3. **Context geometry reads wrong → marked schematic context.** The column is
   now a square post (26×26×100) standing directly under the 栌斗 (top face at
   z = 0 = 栌斗 bottom; verified in screenshots, model is Z-up), flat
   desaturated semi-transparent material + dashed 12-edge outline, labelled
   `柱 column · 示意 context (非 YZF 构件 not a YZF member)`; the roof is a
   small translucent slab held clearly above the eave tie (no more dipping
   into the set) with dashed outline and `屋面 roof · 示意 context` label; a
   subtle grid floor sits at the column base; camera framing includes the
   context in edu mode. Evidence: `shots/edu-overview.png`; test (u).
4. **Sparse graph → canonical bridging, marked as such.** The chain/follow
   routes use recorded `support_edges` where they exist (solid) and bridge
   dead-ends via the canonical assembly structure: per-type descent rules
   (令栱→its jump-head 交互斗 by x-line, 交互斗→the 华栱/昂 whose back carries
   it, member→next head block inward on the eave side, else 栌斗), then a
   geometric fallback (flush / 斗口-seat / slot-wrap contact search over
   AABBs). Follow-load walks recorded edges first (max area), then the chain
   rule, then the geometric fallback; visited-set + cap guarantee termination.
   Inferred links are dashed and the caption says so
   (`虚线环节由铺作结构推断 · dashed links inferred`). Node tests assert chain
   shape for all 7 datasets and follow-load termination at 栌斗→柱 from
   assorted parts including no-edge parts. Evidence: `shots/edu-follow-load.png`;
   `tools/e2e/educhain.test.mjs`.
5. **No labels, no guidance → bilingual 3D labels + guide mode.** 标注 labels
   toggle (independent, on by default in edu mode): CSS2D labels
   `中文 pinyin · EN gloss` anchored to each part (eave face for most parts,
   inner tail for 华栱/昂), fanned left/right via inner-div transforms so they
   never pile up; in edu mode chain parts only, outside edu mode the major
   type representatives (栌斗/华栱/昂/令栱/替木/撩檐方/耍头) plus the selected
   part. 导览 guide mode assembles one part at a time in install order
   (quantized wrapper over the existing `applyT` slider machinery) with a
   bilingual one-line caption per part from its `role`; prev/next + play/pause
   + exit (exit restores t=1). Schematic visual language in edu mode:
   non-chain parts desaturate to grey, chain parts keep warm family colors,
   background slightly lighter + grid floor — all material swaps + overlay
   groups, no shaders/textures. Evidence: `shots/edu-labels-on.png`,
   `shots/guide-step.png`; tests (r), (t).

Test state after redesign: `tools/e2e/run_tests.js` = **44/44** (32 previous +
6 node-level educhain tests + 6 browser tests q–v; test (j) updated to assert
the primary-chain route). `python -m pytest tests/ -q` = 27 passed;
`python scripts/verify_report.py` = all CLEAN; `node --check` clean on all JS.

