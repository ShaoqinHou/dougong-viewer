# Viewer manual — 斗拱 Dougong exploded-assembly viewer

Open (from the project root):

```bash
python tools/serve.py        # statics + parametric API, default port 8017
# then browse to http://127.0.0.1:8017/viewer/index.html
# (static-only fallback: python -m http.server 8017 --bind 127.0.0.1)
```

(The viewer vendors three.js locally under `viewer/vendor/` — no internet
needed. If datasets are missing, run `python scripts/export_all.py` first.)

## Datasets (set switcher, top-left)

| option | what it is |
|---|---|
| 四铺作 单杪 | 1 jump, no ang — the simplest cantilevered set |
| 五铺作 单杪单下昂 | 2 jumps: one 抄 + one 下昂 (default) |
| 六铺作 单杪双下昂 | 3 jumps: one 抄 + two 下昂 |
| 七铺作 双杪双下昂 | 4 jumps: two 抄 + two 下昂 (30/26/26/26 spacing) |
| 八铺作 双杪三下昂 | 5 jumps: two 抄 + three 下昂 — the YZF maximum |
| 五铺作 · 偷心造 | variant: no cross-gongs on the jumps (计心造 vs 偷心造) |
| 六铺作 · 昂斜率 0.3 | variant: measured ang slope ≈0.3 vs the 3/11 "ideal" — YZF deliberately leaves slope unfixed |

Deep links: `index.html?set=7`, `index.html?variant=touxin`, `index.html?variant=slope03`.

## Controls

- **Explode slider / ▶ assemble** — one progress parameter drives every part
  along its real disassembly path (verified collision-free): reverse install
  order, half-lapped members lift 5分 to clear the lap before sliding out.
- **Part list (right)** — install order, top to bottom. Parts still in flight
  are greyed; click to inspect. A **search box** on top filters the rows by
  hanzi, pinyin, EN gloss, type or id (view-only: numbering/greying are
  untouched; `Esc` or clearing restores, no-match shows 无匹配 no match).
- **Click any part** — info panel shows: name (hanzi + pinyin), install step,
  documented role, full dimension table (分°), a **传力路径 support path**
  section (the part's load route down to 栌斗 → 柱, solid = recorded contact,
  dashed = inferred — same marking as the edu arcs), and **source links** for
  every number (《营造法式》 chapters, collations, measured studies — the same
  links as `references/REFERENCES.md`). The **分°⇄mm** toggle in the panel
  header adds a display-only `mm ≈` column (converted via the dataset's cai
  grade; counts/ratios stay unitless) — fen stays authoritative 分°为准.
- **关于 about** — what this bracket-set type is, with the counting rule
  (铺作数 = 出跳数 + 3) and reference links.
- **图例 legend (top-left)** — part counts by family (斗 blocks / 栱 arms /
  昂 cantilevers / 方 ties / 其他 other), keyed to the part colors.
- **校验 chip (HUD)** — verification state of the current dataset: green
  `校验 CLEAN ✓` (tooltip: fit / paths / contacts, checked date, scope) for
  the static datasets; amber `警告 warnings ⚠` for expert-loaded illegal API
  builds; grey `未校验 unverified` for legacy payloads without the field.
- **内→外 indicator** — the small overlay chip under the HUD marks the
  interior (−X) → eave (+X) direction, bilingual.
- **格网 grid** — toggleable jump-lattice floor grid: schematic lines every
  30分 along X (the jump rhythm) on the base plane, the column line x = 0
  highlighted. Off by default, ON by default in edu mode (still toggleable).
- **取景 frame** — re-frame the camera on the assembled set (auto-framed once
  per dataset load, elevated exterior-front quarter overview; the slider
  never moves the camera).
- **Layout states** — loading overlay while a dataset builds; a clear error
  panel if a dataset file is missing; below ~1100 px the part list collapses
  into a ☰ drawer, and at ≤760 px the HUD becomes a single scrollable row
  and the part list a drag-to-close bottom sheet (max 55 vh).

## 参数 param (parametric build)

Requires the API server (`python tools/serve.py`; with plain `http.server`
the panel says so and the static datasets keep working).

- Form: 杪 hua-gong jumps 0–2, 昂 count 0–3, per-jump runs (comma list),
  计心/偷心, 昂斜率 slope (ideal 3/11 ≈ 0.2727), 材等 cai grade 1–8,
  方长 fang length; preset buttons （四–八铺作 + 偷心) quick-fill the form.
- **生成 build** → `GET /api/build?...`: builds and verifies server-side
  (fit + disassembly paths + support contacts), then loads like any dataset
  (registered in the switcher as 参数 custom).
- **Strict by default** — parameter combos that fail verification are
  rejected with the violated rules shown (part × part, fen³). The
  **专家 allow illegal** toggle loads the set anyway with the verifier's
  warnings listed inline. Out-of-range inputs return HTTP 400 with the
  constraint named.

## 教育模式 (load path)

Toggles the educational overlay (routes show only in the assembled state, t = 1).
Edu and guide modes are **mutually exclusive** — entering one exits the other.

- **Primary load chain** — roof → 撩檐方 → 替木 → 令栱 → 交互斗 → 昂/华栱 →
  … → 栌斗 → 柱, computed per dataset from the recorded support edges bridged
  via the canonical assembly structure (`viewer/src/educhain.js`). Solid arcs
  = measured contacts, dashed = inferred (sloping 昂 / slot seats register no
  flush face contact — the recorded graph is otherwise rich enough to reach
  the 栌斗).
- **Step-through** — ◀ ▶ buttons or ← → keys walk the chain link by link:
  the current part glows, the edge into it pulses, and a bilingual caption
  (name + EN gloss + one-line role) shows with a `n / N` progress readout.
  By default only the ACTIVE step's part is labeled (never more than ~3 part
  labels at once); the **全部标注 all** toggle in the chain bar labels the
  whole chain, and a follow-load route labels exactly its route nodes.
- **Label anchors** — every label carries a small anchor dot ON its part plus
  a thin leader line from the dot to the label chip, so the label↔part
  association is unambiguous (SVG overlay, never intercepts clicks).
- **Declutter** — while the chain step-through runs, the legend and the edu
  note collapse into a small floating **?** toggle (top-left); one click
  reopens them, another collapses them again.
- **Follow load** — click any part to trace its own path down to the column
  (animated sweeping route); click it again or empty space to return to the
  primary chain.
- **Context** — a schematic column whose top face meets the 栌斗's bottom
  exactly, and a schematic roof slab (≈1.2× the set's span × 4 fen) whose
  underside bears flush on the 撩檐方's top face, with a short vertical
  **load-entry arrow** from the slab's centre into the tie (the chain's
  zeroth link). Their two-line labels state the role (荷载来源 load source /
  承重 supporting); their chain captions say what each is, its size in fen,
  and where it connects; the same facts live in the edu note. Non-chain parts
  desaturate to grey. The jump-lattice grid （格网 grid) is ON by default in
  edu mode.

## 标注 labels

Bilingual (中文 + pinyin + EN gloss) 3D labels anchored to parts, toggleable
independently of edu mode (on by default in edu mode). Every label has an
anchor dot on its part and a leader line to the chip. In edu mode the default
is the active chain step's part only （全部标注 all in the chain bar reveals
the whole chain; a follow-load route labels its route nodes); outside edu
mode only the major type representatives （栌斗/华栱/昂/令栱/替木/撩檐方/耍头）
and the selected part are labelled.

## 导览 guide

Step-through assembly: one part at a time in install order (a quantized,
captioned wrapper over the explode slider), with a bilingual one-line
explanation per part from its role text. ◀ ▶ / ← → to step, play/pause to
auto-assemble, ✕ exit restores the full assembly and the overview camera.
Guide and edu modes are **mutually exclusive** — entering one exits the other.

- **Focus** — parts not yet installed are hidden; the part being installed is
  highlighted, so the current step always reads clearly.
- **跟随 follow** — the camera flies to a bounding-sphere fit of the active
  part on every step (smooth transition, ~1/4–1/3 of the viewport with a
  minimum distance so tiny parts keep their context), viewed from the part's
  own side (interior parts from the interior). The 跟随 follow toggle in the
  guide bar (default on) disables this; with follow off, your own orbiting
  between steps is untouched.

## Reading the shapes

- 卷杀 petals at gong tips and the 鹊台斜杀 beak on the 耍头 are documented
  carving (《营造法式》卷四), not artifacts.
- Longitudinal members may be interrupted where a transverse member passes
  (绞口, the text's 随所用 clause) — ends butt into the transverse member.
- The 耍头/衬方头 undersides are stepped (骑槽) where they ride over the
  昂's back — documented slotted-riding construction.
