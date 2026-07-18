# Next-phase prompt (paste after /goal, or send directly)

**Project: Dougong viewer — production-grade frontend, parametric API, educational redesign**

Work in `C:/Users/housh/dougong` (read its AGENTS.md first — layout, conventions, how to test/verify/export/serve, current state). The procedural core is complete and fully verified: 27 pytest tests pass; all five bracket-set presets plus variants report zero interpenetration, zero path collisions, and full support contacts. Do NOT regress any of that. This phase is frontend + access + education.

**1. Frontend overhaul (viewer/index.html + whatever structure you choose)**
The current viewer is untested and UX-weak. Rebuild it properly:
- Real layout & states: loading indicator, clear error surface when a dataset is missing, legend (colors by part family), responsive down to laptop widths.
- Selection sync that cannot go stale: clicking a part in the list OR in the 3D scene highlights it in both places and opens its info panel; dataset switches reset selection cleanly; camera framing is sensible per set and does not fight the user.
- Keep and polish: explode slider + play-through (real assembly paths), part list with install order, per-part info panel (name/hanzi/step/role/dimension table/source links).
- Bilingual UI (中文 names + English gloss).
- E2E-test it headlessly in a real browser (install Playwright or Puppeteer into a project-local isolated env, e.g. `tools/e2e/` with its own package.json — downloads stay inside the project). Drive the page, click parts, switch datasets, move the slider, and assert on the DOM/canvas state; capture screenshots and iterate until they actually look right. If the browser download fails in this network, say so and fall back to node-level payload/logic tests, stating the limitation plainly.

**2. Parametric generation API + UI**
The backend already generates and verifies any parameters — expose it:
- Add a small local server (e.g. `tools/serve.py`, stdlib or minimal deps) serving the viewer and `/api/build?miao=&ang=&runs=&jixin=&slope=&grade=&fang_length=` which builds the set, runs verify (fit + paths + contacts), and returns payload + verification report.
- UI: parameter form (jumps 1–5, 杪 0–2, 昂 0–3, per-jump spacing, 计心/偷心, slope, cai grade) with presets as quick-fill.
- Strict by default: parameter combos that fail verification are rejected with the rule/reason shown. An "expert / allow illegal" toggle generates anyway and displays the verifier's warnings inline. Keep the static pre-generated datasets working when the API server isn't running.

**3. Educational mode redesign**
First review the current mode headlessly (data + screenshots) and document what's confusing, then redesign for clarity:
- Load path: show the PRIMARY load chain (roof → 撩檐方 → 替木/令栱 → 昂/华栱 → 交互斗 → 栌斗 → 柱), not every edge at once; let the user step through the chain or follow load from any clicked part down to the column. Support edges are already computed (`verify.support_edges`).
- Labels: name key parts directly in the 3D view (toggleable), in 中文+EN.
- A guided step-through: assemble one step at a time with a one-line explanation per part (from its role text).
- Column/roof context clearly marked as context. Schematic/technical visual language, layered so a realism pass can come later.

**Constraints**
- Keep the procedural core pure: no viewer/UI logic inside `dougong/`; education and server layers live in `viewer/` and `tools/`.
- Keep every part a first-class object with sources; keep references/REFERENCES.md and AGENTS.md current with anything you change.
- Everything file-based inside the project; no global installs.
- Done when: `python -m pytest` and `scripts/verify_report.py` are green; the e2e suite passes (or its limitation is reported); the parametric API+UI demonstrably generates, rejects, and warns correctly; the redesigned educational mode is verified by headless screenshots; docs updated.
