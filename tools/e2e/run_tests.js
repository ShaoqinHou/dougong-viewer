// run_tests.js — headless E2E suite for the dougong viewer.
// Run from tools/e2e/:
//   PLAYWRIGHT_BROWSERS_PATH="$PWD/browsers" node run_tests.js        (or: npm test)
// Exits non-zero on any failure and prints a summary.
const { chromium } = require('playwright');
const { spawn } = require('child_process');
const path = require('path');
const fs = require('fs');

const ROOT = path.resolve(__dirname, '..', '..');
const PORT = 8037;
const BASE = `http://127.0.0.1:${PORT}/viewer/index.html`;
const SHOTS = path.join(__dirname, 'shots');

const results = [];
function report(name, ok, detail = '') {
  results.push({ name, ok });
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${ok || !detail ? '' : ' — ' + detail}`);
}
function assert(cond, msg) { if (!cond) throw new Error(msg); }
async function test(name, fn) {
  try { await fn(); report(name, true); }
  catch (e) { report(name, false, String(e.message || e).split('\n')[0]); }
}

async function waitForServer(url, ms = 15000) {
  const t0 = Date.now();
  while (Date.now() - t0 < ms) {
    try { const r = await fetch(url); if (r.ok) return; } catch {}
    await new Promise(r => setTimeout(r, 300));
  }
  throw new Error(`server not ready at ${url}`);
}

// Wait until the viewer has a dataset fully loaded and (optionally) n parts.
function waitDataset(page, nParts) {
  return page.waitForFunction(
    n => window.__viewer && window.__viewer.nParts > 0 &&
         (!n || window.__viewer.nParts === n),
    nParts || 0, { timeout: 15000 });
}

// Wait until the model is genuinely on screen (GL readback can transiently
// return null right after a headless browser starts — hence polling).
function waitFramed(page) {
  return page.waitForFunction(() => {
    const s = window.__viewer && window.__viewer.frameStats();
    return !!(s && s.variance > 20 && s.bgFraction < 0.95);
  }, null, { timeout: 10000 });
}

async function newPage(browser, width = 1280, height = 800) {
  const page = await browser.newPage({ viewport: { width, height } });
  page.errors = [];
  page.on('pageerror', e => page.errors.push(String(e)));
  return page;
}

async function main() {
  fs.mkdirSync(SHOTS, { recursive: true });

  // ---- 0. pure logic tests (no browser) -----------------------------------
  const { runLogicTests } = await import('./logic.test.mjs');
  for (const r of runLogicTests()) {
    report(`logic: ${r.name}`, r.ok, r.detail);
  }
  const { runEduChainTests } = await import('./educhain.test.mjs');
  for (const r of runEduChainTests()) {
    report(r.name, r.ok, r.detail);
  }

  // ---- server --------------------------------------------------------------
  // serve.py provides the static files AND the parametric build API.
  const server = spawn('python', ['tools/serve.py', String(PORT)],
    { cwd: ROOT, stdio: 'ignore' });
  await waitForServer(`http://127.0.0.1:${PORT}/viewer/index.html`);

  // ---- node-level API tests (fetch against the live server) -----------------
  const API = `http://127.0.0.1:${PORT}/api`;
  await test('api: /api/health responds', async () => {
    const r = await fetch(`${API}/health`);
    const d = await r.json();
    assert(r.ok && d.ok === true, `bad health response: ${JSON.stringify(d)}`);
  });

  await test('api: static index served through serve.py', async () => {
    const r = await fetch(`http://127.0.0.1:${PORT}/viewer/index.html`);
    assert(r.ok && (await r.text()).includes('斗拱'), 'static viewer not served');
  });

  await test('api: valid build returns viewer payload shape', async () => {
    const r = await fetch(`${API}/build?miao=1&ang=1`);
    const d = await r.json();
    assert(r.ok && d.ok === true, `build not ok: ${JSON.stringify(d.errors)}`);
    const m = d.payload.meta;
    for (const k of ['name', 'puzuo', 'jumps', 'miao', 'ang', 'inner_jumps',
                     'jixin', 'grade', 'about', 'support_edges', 'parts_by_type'])
      assert(m[k] !== undefined, `payload.meta missing ${k}`);
    assert(d.payload.parts.length === m.n_parts, 'parts length != meta.n_parts');
    assert(d.report.fit.ok && d.report.paths.ok && d.report.contacts.ok,
      'default build should verify clean');
  });

  await test('api: out-of-range params -> HTTP 400 with violations', async () => {
    for (const [q, frag] of [
      ['miao=9', 'miao'],
      ['grade=9', 'grade'],
      ['miao=0&ang=0', '1..5'],
      ['miao=1&ang=2&runs=30,26', 'one entry per jump'],
      ['slope=abc', 'slope'],
    ]) {
      const r = await fetch(`${API}/build?${q}`);
      assert(r.status === 400, `${q}: expected 400, got ${r.status}`);
      const d = await r.json();
      assert(d.ok === false && Array.isArray(d.violations) && d.violations.length,
        `${q}: no violations in body`);
      assert(JSON.stringify(d).includes(frag), `${q}: violation missing "${frag}"`);
    }
  });

  await test('api: strict rejects illegal set, allow_illegal loads it', async () => {
    const bad = 'miao=1&ang=1&runs=30,1';   // jump spacing 1 fen -> interpenetration
    const r1 = await fetch(`${API}/build?${bad}`);
    const d1 = await r1.json();
    assert(r1.status === 200 && d1.ok === false && d1.payload === null,
      'strict mode should reject with ok:false, payload:null');
    assert(d1.report.fit.ok === false && d1.report.fit.clips.length > 0,
      'expected fit clips in report');
    assert(d1.errors.length > 0, 'expected error reasons');
    const r2 = await fetch(`${API}/build?${bad}&allow_illegal=1`);
    const d2 = await r2.json();
    assert(d2.ok === true && d2.payload.parts.length > 0,
      'allow_illegal should return the payload');
    assert(d2.errors.length > 0 && d2.report.fit.ok === false,
      'warnings should be inline in report');
  });

  const browser = await chromium.launch();
  try {
    // ---- (a) page loads, canvas renders the framed model -------------------
    await test('a: page loads, no page errors, model actually framed', async () => {
      const page = await newPage(browser);
      await page.goto(BASE, { waitUntil: 'load' });
      await waitDataset(page, 39);
      assert(await page.isVisible('canvas'), 'canvas not visible');
      await waitFramed(page);   // throws "canvas flat / mostly background" on timeout
      assert(page.errors.length === 0, `page errors: ${page.errors.join(' | ')}`);
      await page.screenshot({ path: path.join(SHOTS, 'a-default.png') });
      await page.close();
    });

    // ---- (b) loading indicator appears/disappears --------------------------
    await test('b: loading indicator shows during load, hides after', async () => {
      const page = await newPage(browser);
      await page.route('**/data_puzuo7.js', async route => {
        await new Promise(r => setTimeout(r, 900));
        route.continue();
      });
      await page.goto(BASE, { waitUntil: 'load' });
      await waitDataset(page, 39);
      assert(await page.isHidden('#loading'), 'loading visible after initial load');
      await page.selectOption('#setSel', 'puzuo7');
      await page.waitForSelector('#loading', { state: 'visible', timeout: 3000 });
      await page.waitForFunction(() => window.__viewer.datasetKey === 'puzuo7', null, { timeout: 15000 });
      await page.waitForSelector('#loading', { state: 'hidden', timeout: 5000 });
      await page.close();
    });

    // ---- (c) list click: highlight + info panel + 3D mark ------------------
    await test('c: clicking part-list item selects everywhere', async () => {
      const page = await newPage(browser);
      await page.goto(BASE, { waitUntil: 'load' });
      await waitDataset(page, 39);
      const id = await page.evaluate(() => window.ASSEMBLY.parts[1].id);
      const hanzi = await page.evaluate(() => window.ASSEMBLY.parts[1].hanzi);
      await page.click(`#partlist div[data-part-id="${id}"]`);
      assert(await page.evaluate(() => window.__viewer.selectedId) === id, 'selectedId mismatch');
      assert(await page.evaluate(i =>
        document.querySelector(`#partlist div[data-part-id="${i}"]`).classList.contains('sel'), id),
        'list item missing .sel');
      const info = await page.evaluate(() => document.getElementById('info').innerText);
      assert(info.includes(hanzi), `info panel missing hanzi ${hanzi}`);
      assert(await page.getAttribute('#info', 'data-state') === 'part', 'info not in part state');
      await page.close();
    });

    // ---- (d) 3D click: selects same part in the list, scrolled into view ---
    await test('d: clicking a part in the 3D scene syncs the list', async () => {
      const page = await newPage(browser);
      await page.goto(BASE, { waitUntil: 'load' });
      await waitDataset(page, 39);
      // eave tie (撩檐方): outermost top member — an unoccluded click target
      const id = await page.evaluate(() =>
        window.ASSEMBLY.parts.find(p => p.type === 'liaoyanfang').id);
      const pos = await page.evaluate(i => window.__viewer.screenPos(i), id);
      assert(pos && pos.inFront, `no screen position for ${id}`);
      await page.mouse.click(pos.x, pos.y);
      await page.waitForFunction(i => window.__viewer.selectedId === i, id, { timeout: 3000 });
      assert(await page.evaluate(i =>
        document.querySelector(`#partlist div[data-part-id="${i}"]`).classList.contains('sel'), id),
        'list item not highlighted');
      const inView = await page.evaluate(i => {
        const r = document.querySelector(`#partlist div[data-part-id="${i}"]`).getBoundingClientRect();
        const lr = document.getElementById('partlist').getBoundingClientRect();
        return r.top >= lr.top - 1 && r.bottom <= lr.bottom + 1;
      }, id);
      assert(inView, 'selected list item not scrolled into view');
      await page.screenshot({ path: path.join(SHOTS, 'd-selected.png') });
      await page.close();
    });

    // ---- (e) dataset switch resets selection -------------------------------
    await test('e: switching datasets resets selection and part count', async () => {
      const page = await newPage(browser);
      await page.goto(BASE, { waitUntil: 'load' });
      await waitDataset(page, 39);
      await page.click('#partlist div[data-index="0"]');
      assert(await page.evaluate(() => window.__viewer.selectedId) !== null, 'precondition: selected');
      await page.selectOption('#setSel', 'puzuo4');
      await page.waitForFunction(() => window.__viewer.datasetKey === 'puzuo4', null, { timeout: 15000 });
      await waitDataset(page, 20);
      assert(await page.evaluate(() => window.__viewer.selectedId) === null, 'selection not reset');
      assert(await page.getAttribute('#info', 'data-state') === 'empty', 'info panel not reset');
      assert(page.errors.length === 0, `page errors: ${page.errors.join(' | ')}`);
      await page.close();
    });

    // ---- (f) missing dataset shows the error surface ------------------------
    for (const [query, key] of [['?set=999', 'puzuo999'], ['?variant=bogus', 'bogus']]) {
      await test(`f: missing dataset ${query} shows error surface`, async () => {
        const page = await newPage(browser);
        await page.goto(BASE + query, { waitUntil: 'load' });
        await page.waitForSelector('#error', { state: 'visible', timeout: 8000 });
        const txt = await page.evaluate(() => document.getElementById('error').innerText);
        assert(txt.includes(key), `error does not name dataset ${key}`);
        assert(txt.includes('export_all.py'), 'error missing regenerate hint');
        assert(await page.isHidden('#loading'), 'loading stuck visible');
        if (key === 'puzuo999') await page.screenshot({ path: path.join(SHOTS, 'f-error.png') });
        await page.close();
      });
    }

    // ---- (g) slider: pending parts greyed, t label updates -----------------
    await test('g: applyT(0.5) greys pending parts and updates t label', async () => {
      const page = await newPage(browser);
      await page.goto(BASE, { waitUntil: 'load' });
      await waitDataset(page, 39);
      await page.evaluate(() => window.__viewer.applyT(0.5));
      assert((await page.evaluate(() => window.__viewer.t)) === 0.5, 't not applied');
      assert((await page.innerText('#tval')).includes('0.50'), 't label not updated');
      const pending = await page.$$eval('#partlist div.pending', els => els.length);
      assert(pending > 0 && pending < 39, `pending count ${pending} out of range`);
      await page.screenshot({ path: path.join(SHOTS, 'g-exploded-t05.png') });
      await page.close();
    });

    // ---- (h) legend: 5 families, counts sum to n_parts ----------------------
    await test('h: legend has 5 families with counts summing to n_parts', async () => {
      const page = await newPage(browser);
      await page.goto(BASE, { waitUntil: 'load' });
      await waitDataset(page, 39);
      const rows = await page.$$eval('#legend .row',
        els => els.map(e => ({ fam: e.dataset.family, count: +e.dataset.count })));
      assert(rows.length === 5, `expected 5 family rows, got ${rows.length}`);
      assert(new Set(rows.map(r => r.fam)).size === 5, 'duplicate families');
      const sum = rows.reduce((a, r) => a + r.count, 0);
      assert(sum === 39, `counts sum ${sum} != n_parts 39`);
      await page.close();
    });

    // ---- (i) responsive: 1000px drawer + canvas still renders --------------
    await test('i: at 1000px the part list is a toggleable drawer', async () => {
      const page = await newPage(browser, 1000, 700);
      await page.goto(BASE, { waitUntil: 'load' });
      await waitDataset(page, 39);
      assert(await page.isVisible('#listToggle'), 'drawer toggle not visible at 1000px');
      const tucked = await page.evaluate(() => {
        const m = getComputedStyle(document.getElementById('partlist')).transform;
        return m !== 'none';
      });
      assert(tucked, 'part list not tucked away at 1000px');
      await waitFramed(page);   // canvas still renders at 1000px
      await page.click('#listToggle');
      await page.waitForSelector('#partlist.open', { timeout: 3000 });
      await page.waitForTimeout(350);   // let the drawer transition settle
      await page.screenshot({ path: path.join(SHOTS, 'i-responsive-1000.png') });
      await page.close();
    });

    // ---- (j) edu mode toggle shows the primary-chain route -----------------
    await test('j: edu mode toggles the primary-chain route', async () => {
      const page = await newPage(browser);
      await page.goto(BASE, { waitUntil: 'load' });
      await waitDataset(page, 39);
      assert((await page.evaluate(() => window.__viewer.edgesVisible())) === false,
        'route visible before edu mode');
      await page.click('#edu');
      assert((await page.evaluate(() => window.__viewer.edgesVisible())) === true,
        'route not visible in edu mode');
      assert(await page.isVisible('#eduNote'), 'edu note not shown');
      assert(await page.isVisible('#chainBar'), 'chain bar not shown');
      const links = await page.evaluate(() => window.__viewer.chainLinks());
      assert(links.length >= 5, `primary chain too short: ${links.length}`);
      assert(links.some(l => l.kind === 'graph') && links.some(l => l.kind === 'inferred'),
        'chain should mix recorded (solid) and inferred (dashed) links');
      await page.screenshot({ path: path.join(SHOTS, 'j-edu.png') });
      await page.click('#edu');
      assert((await page.evaluate(() => window.__viewer.edgesVisible())) === false,
        'route still visible after toggle off');
      await page.close();
    });

    // ---- (k) full-page screenshots per dataset ------------------------------
    await test('k: capture screenshots per dataset', async () => {
      const page = await newPage(browser);
      const sets = [['?set=4', 'puzuo4', 20], ['?set=5', 'puzuo5', 39],
                    ['?set=8', 'puzuo8', 74], ['?variant=touxin', 'touxin', 24]];
      for (const [query, name, n] of sets) {
        await page.goto(BASE + query, { waitUntil: 'load' });
        await waitDataset(page, n);
        await page.waitForTimeout(400);
        await page.screenshot({ path: path.join(SHOTS, `k-${name}.png`) });
      }
      // one with a part selected + info panel open
      await page.goto(BASE + '?set=5', { waitUntil: 'load' });
      await waitDataset(page, 39);
      const id = await page.evaluate(() =>
        window.ASSEMBLY.parts.find(p => p.type === 'xiaang').id);
      await page.evaluate(i => window.__viewer.selectPart(i), id);
      await page.waitForTimeout(300);
      await page.screenshot({ path: path.join(SHOTS, 'k-selected-info.png') });
      await page.close();
    });

    // ---- (l) parametric panel opens, preset quick-fill sets form values -----
    await test('l: parametric panel opens, presets fill the form', async () => {
      const page = await newPage(browser);
      await page.goto(BASE, { waitUntil: 'load' });
      await waitDataset(page, 39);
      assert(await page.isHidden('#param'), 'param panel visible before toggle');
      await page.click('#paramBtn');
      assert(await page.isVisible('#param'), 'param panel did not open');
      // default form = 五铺作 preset
      assert((await page.inputValue('#pMiao')) === '1', 'default miao != 1');
      assert((await page.inputValue('#pRuns')) === '30,30', 'default runs mismatch');
      await page.click('#param [data-preset="8"]');
      assert((await page.inputValue('#pMiao')) === '2', 'preset 8: miao != 2');
      assert((await page.inputValue('#pAng')) === '3', 'preset 8: ang != 3');
      assert((await page.inputValue('#pRuns')) === '30,26,26,26,26',
        `preset 8: runs = ${await page.inputValue('#pRuns')}`);
      await page.click('#param [data-preset="touxin"]');
      assert((await page.inputValue('#pJixin')) === '0', 'touxin preset: jixin != 0');
      assert((await page.inputValue('#pSlope')) === '0.2727', 'slope default mismatch');
      await page.screenshot({ path: path.join(SHOTS, 'param-form.png') });
      await page.close();
    });

    // ---- (m) valid build via the form loads like a static dataset -----------
    await test('m: valid build loads parts, registers 参数 custom dataset', async () => {
      const page = await newPage(browser);
      await page.goto(BASE, { waitUntil: 'load' });
      await waitDataset(page, 39);
      // select a part first — the build must reset the selection
      await page.click('#partlist div[data-index="0"]');
      assert(await page.evaluate(() => window.__viewer.selectedId) !== null,
        'precondition: selected');
      await page.click('#paramBtn');
      await page.click('#param [data-preset="touxin"]');   // quick-fill base
      await page.fill('#pMiao', '2');
      await page.fill('#pAng', '0');
      await page.selectOption('#pJixin', '1');
      await page.fill('#pRuns', '30,30');
      await page.click('#pBuild');
      await page.waitForFunction(() =>
        window.__viewer.datasetKey === 'custom' && window.__viewer.nParts === 37,
        null, { timeout: 20000 });
      assert(await page.evaluate(() => window.__viewer.selectedId) === null,
        'selection not reset after build');
      const opt = await page.$eval('#setSel option[value="custom"]', o => o.textContent);
      assert(opt.includes('参数 custom'), `switcher missing custom entry: ${opt}`);
      // switcher round-trip: away to a static set and back to custom
      await page.selectOption('#setSel', 'puzuo4');
      await page.waitForFunction(() => window.__viewer.datasetKey === 'puzuo4',
        null, { timeout: 15000 });
      await page.selectOption('#setSel', 'custom');
      await page.waitForFunction(() =>
        window.__viewer.datasetKey === 'custom' && window.__viewer.nParts === 37,
        null, { timeout: 15000 });
      const legend = await page.innerText('#legend');
      assert(legend.includes('37'), 'legend not updated to 37 parts');
      assert(page.errors.length === 0, `page errors: ${page.errors.join(' | ')}`);
      await page.close();
    });

    // ---- (n) invalid params (miao=9) surface the 400 in the panel -----------
    await test('n: invalid params show HTTP 400 violations in the panel', async () => {
      const page = await newPage(browser);
      await page.goto(BASE, { waitUntil: 'load' });
      await waitDataset(page, 39);
      await page.click('#paramBtn');
      await page.fill('#pMiao', '9');
      await page.click('#pBuild');
      await page.waitForFunction(() =>
        document.getElementById('pStatus').innerText.includes('400'),
        null, { timeout: 10000 });
      const txt = await page.innerText('#pStatus');
      assert(txt.includes('miao') && txt.includes('0..2'),
        `violation detail missing: ${txt}`);
      assert((await page.evaluate(() => window.__viewer.datasetKey)) === 'default',
        'dataset changed despite rejected build');
      await page.close();
    });

    // ---- (o) illegal combo: strict rejects, expert loads with warnings ------
    await test('o: verification-failing set — strict reject, expert override', async () => {
      const page = await newPage(browser);
      await page.goto(BASE, { waitUntil: 'load' });
      await waitDataset(page, 39);
      await page.click('#paramBtn');
      await page.fill('#pMiao', '1');
      await page.fill('#pAng', '1');
      await page.fill('#pRuns', '30,1');   // 1 fen jump spacing -> interpenetration
      await page.click('#pBuild');
      await page.waitForFunction(() =>
        document.getElementById('pStatus').innerText.includes('校验未通过'),
        null, { timeout: 20000 });
      let txt = await page.innerText('#pStatus');
      assert(txt.includes('最终贴合') && txt.includes('interpenetration')
        || txt.includes('fit'), `rule not rendered: ${txt}`);
      assert((await page.evaluate(() => window.__viewer.datasetKey)) === 'default',
        'illegal set loaded in strict mode');
      await page.screenshot({ path: path.join(SHOTS, 'param-rejected.png') });
      // expert toggle: loads the set AND shows the warnings inline
      await page.check('#pAllow');
      await page.click('#pBuild');
      await page.waitForFunction(() =>
        window.__viewer.datasetKey === 'custom' && window.__viewer.nParts === 39,
        null, { timeout: 20000 });
      txt = await page.innerText('#pStatus');
      assert(txt.includes('警告') && txt.includes('warning'),
        `warnings not rendered inline: ${txt}`);
      assert(txt.includes('fen³'), 'warning details missing volumes');
      await page.screenshot({ path: path.join(SHOTS, 'param-expert-warnings.png') });
      await page.close();
    });

    // ---- (q) edu mode: chain step-through advances -------------------------
    await test('q: edu chain step-through advances caption and highlight', async () => {
      const page = await newPage(browser);
      await page.goto(BASE, { waitUntil: 'load' });
      await waitDataset(page, 39);
      await page.click('#edu');
      await page.waitForFunction(() => window.__viewer.eduMode, null, { timeout: 3000 });
      const len = await page.evaluate(() => window.__viewer.chainLength);
      assert(len === 10, `五铺作 chain should have 10 nodes, got ${len}`);
      assert((await page.evaluate(() => window.__viewer.chainStep)) === 1,
        'chain should start at step 1 (撩檐方)');
      const cap1 = await page.innerText('#chainCap');
      assert(cap1.includes('撩檐方'), `step 1 caption missing 撩檐方: ${cap1}`);
      const emissiveOf = id => page.evaluate(i => {
        const g = window.__viewer._view.groups.find(g => g.userData.id === i);
        return g ? g.children[0].material.emissive.getHex() : null;
      }, id);
      const nodeAt = i => page.evaluate(i => window.__viewer.chainNode(i).id, i);
      assert((await emissiveOf(await nodeAt(1))) === 0x2f6fb0,
        'step-1 part should carry the chain glow');
      // advance via the button: caption and highlight must move
      await page.click('#chainNext');
      assert((await page.evaluate(() => window.__viewer.chainStep)) === 2, 'next did not advance');
      const cap2 = await page.innerText('#chainCap');
      assert(cap2.includes('替木') && cap2 !== cap1, `step 2 caption wrong: ${cap2}`);
      assert((await emissiveOf(await nodeAt(2))) === 0x2f6fb0, 'glow did not move to step 2');
      assert((await emissiveOf(await nodeAt(1))) === 0x000000, 'step-1 glow not cleared');
      assert((await page.innerText('#chainProg')).includes('3 / 10'), 'progress not updated');
      // keyboard ← → walk
      await page.keyboard.press('ArrowRight');
      assert((await page.evaluate(() => window.__viewer.chainStep)) === 3, 'ArrowRight failed');
      await page.keyboard.press('ArrowLeft');
      assert((await page.evaluate(() => window.__viewer.chainStep)) === 2, 'ArrowLeft failed');
      // caption is bilingual: hanzi + pinyin + EN gloss
      assert(/替木/.test(cap2) && /timu/.test(cap2) && /bracket cap plank/.test(cap2),
        `caption not bilingual: ${cap2}`);
      await page.evaluate(() => window.__viewer.setChainStep(4));
      await page.waitForTimeout(250);
      await page.screenshot({ path: path.join(SHOTS, 'edu-chain-step.png') });
      await page.close();
    });

    // ---- (r) labels toggle shows/hides bilingual 3D labels -----------------
    await test('r: labels toggle shows/hides 3D label DOM', async () => {
      const page = await newPage(browser);
      await page.goto(BASE, { waitUntil: 'load' });
      await waitDataset(page, 39);
      const visibleLabels = () => page.$$eval('#labelLayer .lbl',
        els => els.filter(e => e.offsetParent !== null).length);
      assert((await visibleLabels()) === 0, 'labels visible before any toggle');
      // edu mode: labels on by default, but only the ACTIVE step's part (and
      // the 2 context labels) — the all-labels sub-state reveals the chain
      await page.click('#edu');
      await page.waitForTimeout(250);
      assert((await visibleLabels()) === 3,
        `edu default should label only the active part + 2 context, got ${await visibleLabels()}`);
      await page.evaluate(() => window.__viewer.setAllLabels(true));
      await page.waitForTimeout(250);
      const inEdu = await visibleLabels();
      assert(inEdu >= 8, `expected >=8 visible labels with 全部标注 on, got ${inEdu}`);
      await page.screenshot({ path: path.join(SHOTS, 'edu-labels-on.png') });
      await page.click('#labels');            // independent toggle off
      await page.waitForTimeout(200);
      assert((await visibleLabels()) === 0, 'labels did not hide');
      assert((await page.evaluate(() => window.__viewer.labelsOn)) === false, 'labelsOn flag');
      // outside edu mode: only the major type representatives
      await page.click('#edu');               // edu off
      await page.click('#labels');            // labels back on
      await page.waitForTimeout(200);
      const reps = await visibleLabels();
      assert(reps === 7, `expected 7 major-type labels outside edu, got ${reps}`);
      // selected part gets a label too
      await page.evaluate(() => window.__viewer.selectPart(window.ASSEMBLY.parts[5].id));
      await page.waitForTimeout(200);
      assert((await visibleLabels()) === 8, 'selected part should add a label');
      const txt = await page.$$eval('#labelLayer .lbl',
        els => els.filter(e => e.offsetParent !== null).map(e => e.innerText).join(' | '));
      assert(txt.includes('栌斗') && txt.includes('cap block'), 'labels not bilingual');
      await page.close();
    });

    // ---- (s) follow-load from a clicked part down to the column ------------
    await test('s: clicking a part in edu mode traces its load path to 栌斗/柱', async () => {
      const page = await newPage(browser);
      await page.goto(BASE, { waitUntil: 'load' });
      await waitDataset(page, 39);
      await page.click('#edu');
      await page.waitForFunction(() => window.__viewer.eduMode, null, { timeout: 3000 });
      // 瓜子栱 now has recorded support edges (the richer graph) — its route
      // walks recorded hops all the way down; assert the semantics, not a
      // specific solid/dashed split
      const gz = await page.evaluate(() =>
        window.ASSEMBLY.parts.find(p => p.type === 'guazigong').id);
      await page.evaluate(i => window.__viewer.followPart(i), gz);
      const r = await page.evaluate(() => window.__viewer.followRoute());
      assert(r && r.source === gz, 'follow route not started');
      assert(r.links.length >= 2, `route too short: ${r.links.length}`);
      assert(r.nodes[r.nodes.length - 1] === 'ctx:column', 'route must end at 柱 context');
      const lastReal = await page.evaluate(
        id => window.ASSEMBLY.parts.find(p => p.id === id).type, r.nodes[r.nodes.length - 2]);
      assert(lastReal === 'ludou', `route must pass 栌斗, ended at ${lastReal}`);
      const graphLinksReal = await page.evaluate(rt =>
        rt.links.filter(l => l.kind === 'graph').every(l =>
          window.ASSEMBLY.meta.support_edges.some(
            e => e.part === l.from && e.supporter === l.to)), r);
      assert(graphLinksReal, 'a graph-tagged link has no matching meta edge');
      const prog = await page.innerText('#chainProg');
      assert(prog.includes('荷载路径') && prog.includes('load path'),
        `follow progress line wrong: ${prog}`);
      const cap = await page.innerText('#chainCap');
      assert(cap.includes('瓜子栱') && cap.includes('guazigong'), `follow caption wrong: ${cap}`);
      // real canvas click on the eave tie (an unoccluded target)
      const lyf = await page.evaluate(() =>
        window.ASSEMBLY.parts.find(p => p.type === 'liaoyanfang').id);
      const pos = await page.evaluate(i => window.__viewer.screenPos(i), lyf);
      await page.mouse.click(pos.x, pos.y);
      await page.waitForFunction(i => window.__viewer.followSource === i, lyf, { timeout: 3000 });
      const r2 = await page.evaluate(() => window.__viewer.followRoute());
      assert(r2.links.length >= 5, 'eave-tie route should walk the whole chain');
      await page.waitForTimeout(250);
      await page.screenshot({ path: path.join(SHOTS, 'edu-follow-load.png') });
      // clicking empty space returns to the primary-chain view
      const empty = await page.evaluate(() => {
        const v = window.__viewer._view;
        for (let y = 150; y < 700; y += 40) {
          for (let x = 60; x < 1220; x += 40) {
            if (document.elementFromPoint(x, y) !== v.renderer.domElement) continue;
            if (v.pick(x, y) === null) return { x, y };
          }
        }
        return null;
      });
      assert(empty, 'no empty canvas point found');
      await page.mouse.click(empty.x, empty.y);
      await page.waitForFunction(() => window.__viewer.followSource === null, null, { timeout: 3000 });
      assert((await page.innerText('#chainProg')).includes('/ 10'), 'did not return to chain view');
      await page.close();
    });

    // ---- (t) guide mode: one part at a time, focused, with captions --------
    await test('t: guide mode assembles one part at a time with explanation', async () => {
      const page = await newPage(browser);
      await page.goto(BASE, { waitUntil: 'load' });
      await waitDataset(page, 39);
      await page.click('#guide');
      await page.waitForFunction(() => window.__viewer.guideOn, null, { timeout: 3000 });
      assert((await page.evaluate(() => window.__viewer.guideStep)) === 1, 'guide must start at 1');
      const t1 = await page.evaluate(() => window.__viewer.t);
      assert(Math.abs(t1 - 1 / 39) < 1e-6, `guide t should be 1/39, got ${t1}`);
      // focused: only the installed parts are visible at step k
      assert((await page.evaluate(() => window.__viewer.guideVisibleCount())) === 1,
        'step 1 should show only 栌斗');
      const cap1 = await page.innerText('#guideCap');
      assert(cap1.includes('栌斗') && cap1.includes('ludou') && cap1.includes('cap block'),
        `guide caption for part 1 wrong: ${cap1}`);
      assert((await page.innerText('#guideProg')).includes('1 / 39'), 'guide progress wrong');
      await page.click('#guideNext');
      const cap2 = await page.innerText('#guideCap');
      assert((await page.evaluate(() => window.__viewer.guideStep)) === 2, 'next did not advance');
      assert((await page.evaluate(() => window.__viewer.guideVisibleCount())) === 2,
        'step 2 should show 2 parts');
      assert(cap2.includes('泥道栱'), `guide caption for part 2 wrong: ${cap2}`);
      await page.keyboard.press('ArrowRight');
      assert((await page.evaluate(() => window.__viewer.guideStep)) === 3, 'ArrowRight failed');
      await page.evaluate(() => window.__viewer.guideTo(16));
      await page.waitForTimeout(800);   // camera fly-to settles
      assert((await page.evaluate(() => window.__viewer.guideVisibleCount())) === 16,
        'step 16 should show exactly the 16 installed parts');
      await page.screenshot({ path: path.join(SHOTS, 'guide-step.png') });
      // play auto-advances, pause holds (advance is acc-based at ~1.1 s/step;
      // poll instead of a fixed sleep — headless frame rates vary under load)
      await page.click('#guidePlay');
      await page.waitForFunction(s => window.__viewer.guideStep > s, 16, { timeout: 8000 });
      const autoStep = await page.evaluate(() => window.__viewer.guideStep);
      assert(autoStep > 16, `play did not auto-advance (still ${autoStep})`);
      await page.click('#guidePlay');
      const held = await page.evaluate(() => window.__viewer.guideStep);
      await page.waitForTimeout(1300);
      assert((await page.evaluate(() => window.__viewer.guideStep)) === held,
        'pause did not hold the step');
      await page.click('#guideExit');
      assert((await page.evaluate(() => window.__viewer.guideOn)) === false, 'exit failed');
      assert((await page.evaluate(() => window.__viewer.t)) === 1,
        'exit must restore the full assembly');
      assert((await page.evaluate(() => window.__viewer.guideVisibleCount())) === 39,
        'exit must show every part again');
      await page.close();
    });

    // ---- (u) context labels explain column & roof in edu mode --------------
    await test('u: column and roof carry bilingual schematic role labels', async () => {
      const page = await newPage(browser);
      await page.goto(BASE, { waitUntil: 'load' });
      await waitDataset(page, 39);
      await page.click('#edu');
      await page.waitForTimeout(300);
      const ctx = await page.$$eval('#labelLayer .lbl.ctx',
        els => els.filter(e => e.offsetParent !== null).map(e => e.innerText));
      assert(ctx.length === 2, `expected 2 context labels, got ${ctx.length}`);
      const joined = ctx.join(' | ');
      assert(joined.includes('柱') && joined.includes('column'), 'column label missing');
      assert(joined.includes('屋面') && joined.includes('roof'), 'roof label missing');
      assert(joined.includes('示意') && joined.includes('not a YZF member'),
        'schematic marking missing');
      assert(joined.includes('承重') && joined.includes('supporting'),
        'column role (supporting) missing');
      assert(joined.includes('荷载来源') && joined.includes('load source'),
        'roof role (load source) missing');
      await page.screenshot({ path: path.join(SHOTS, 'edu-overview.png') });
      await page.close();
    });

    // ---- (v) arrows are genuinely visible OUTSIDE the timber ---------------
    await test('v: active link arrow pixels exist along its arc (apex clear of parts)', async () => {
      const page = await newPage(browser);
      await page.goto(BASE, { waitUntil: 'load' });
      await waitDataset(page, 39);
      await page.click('#edu');
      // canonical view for this pixel test: the short cluster-core links are
      // foreshortened from the default eave-side camera, so sample from a
      // defined frontal quarter (the arc geometry is what is being tested)
      await page.evaluate(() => {
        window.__viewer._view.frameDir.set(0.7, -0.9, 0.5).normalize();
        window.__viewer.frame();
      });
      // step 1 -> the long context hop roof -> 撩檐方 arcs across open space
      await page.evaluate(() => window.__viewer.setChainStep(1));
      await page.waitForTimeout(300);
      const s1 = await page.evaluate(() => window.__viewer.sampleActiveLink());
      assert(s1 && s1.kind === 'ctx', `expected the roof ctx hop, got ${s1 && s1.kind}`);
      assert(s1.hit >= 10, `roof arrow barely visible: ${s1.hit}/${s1.total}`);
      assert(s1.midHit >= 5,
        `arc apex (raised clear of the timber) not visible: ${s1.midHit}/${s1.midTotal}`);
      // step 3 -> the recorded (solid) 替木→令栱 hop
      await page.evaluate(() => window.__viewer.setChainStep(3));
      await page.waitForTimeout(200);
      const s3 = await page.evaluate(() => window.__viewer.sampleActiveLink());
      assert(s3 && s3.kind === 'graph', `expected a graph link, got ${s3 && s3.kind}`);
      assert(s3.hit >= 5, `solid link not visibly drawn: ${s3.hit}/${s3.total}`);
      // step 6 -> the inferred (dashed) 下昂→交互斗 hop (the one true gap left:
      // the sloping 昂 registers no flush face contact onto the inner block)
      await page.evaluate(() => window.__viewer.setChainStep(6));
      await page.waitForTimeout(200);
      const s6 = await page.evaluate(() => window.__viewer.sampleActiveLink());
      assert(s6 && s6.kind === 'inferred', `expected an inferred link, got ${s6 && s6.kind}`);
      assert(s6.hit >= 3, `dashed link not visibly drawn: ${s6.hit}/${s6.total}`);
      await page.close();
    });

    // ---- (w) guide focus: future parts hidden, camera-follow toggle --------
    await test('w: guide hides future parts; camera follow can be toggled off', async () => {
      const page = await newPage(browser);
      await page.goto(BASE, { waitUntil: 'load' });
      await waitDataset(page, 39);
      await page.click('#guide');
      await page.waitForFunction(() => window.__viewer.guideOn, null, { timeout: 3000 });
      const camTarget = () => page.evaluate(() =>
        window.__viewer._view.controls.target.toArray().map(x => +x.toFixed(2)));
      // follow is ON by default: the camera flies to the active part
      assert((await page.evaluate(() => window.__viewer.guideFollowOn)) === true,
        'follow should default to on');
      const before = await camTarget();
      await page.evaluate(() => window.__viewer.guideTo(20));
      await page.waitForTimeout(900);          // fly-to tween (~0.55 s) settles
      const after = await camTarget();
      assert(Math.abs(after[0] - before[0]) + Math.abs(after[2] - before[2]) > 5,
        `camera did not follow the active part: ${before} -> ${after}`);
      // exactly the 20 installed parts visible; everything else hidden
      assert((await page.evaluate(() => window.__viewer.guideVisibleCount())) === 20,
        'step 20 should show 20 parts');
      const hiddenOk = await page.evaluate(() =>
        window.__viewer._view.groups.every(g => g.visible || g.userData.step >= 20));
      assert(hiddenOk, 'a not-yet-installed part is still visible');
      // canonical guide-focus shot at the stress case: step 24, a small 散斗
      // on the interior side — follow framing must show it with context
      await page.evaluate(() => window.__viewer.guideTo(24));
      await page.waitForTimeout(900);
      assert((await page.evaluate(() => window.__viewer.guideVisibleCount())) === 24,
        'step 24 should show 24 parts');
      await page.screenshot({ path: path.join(SHOTS, 'guide-focus-step.png') });
      // follow OFF: stepping must not touch the camera (user orbit preserved)
      await page.click('#guideFollow');
      assert((await page.evaluate(() => window.__viewer.guideFollowOn)) === false,
        'follow toggle did not switch off');
      const t2 = await camTarget();
      await page.evaluate(() => window.__viewer.guideTo(27));
      await page.waitForTimeout(700);
      const t3 = await camTarget();
      assert(JSON.stringify(t2) === JSON.stringify(t3),
        `camera moved with follow off: ${t2} -> ${t3}`);
      assert((await page.evaluate(() => window.__viewer.guideVisibleCount())) === 27,
        'step 27 should show 27 parts');
      await page.close();
    });

    // ---- (x) edu ↔ guide mutual exclusivity --------------------------------
    await test('x: edu and guide modes tear each other down (exclusive)', async () => {
      const page = await newPage(browser);
      await page.goto(BASE, { waitUntil: 'load' });
      await waitDataset(page, 39);
      await page.click('#edu');
      await page.waitForFunction(() => window.__viewer.eduMode, null, { timeout: 3000 });
      assert((await page.evaluate(() => window.__viewer.edgesVisible())) === true,
        'precondition: edu overlays running');
      assert((await page.evaluate(() => window.__viewer.eduDecluttered)) === true,
        'precondition: edu declutter active');
      // edu -> guide: chain bar, declutter and the edu button state all torn down
      await page.click('#guide');
      await page.waitForFunction(() => window.__viewer.guideOn, null, { timeout: 3000 });
      assert((await page.evaluate(() => window.__viewer.eduMode)) === false, 'edu still on');
      assert((await page.evaluate(() => window.__viewer.edgesVisible())) === false,
        'edu route still visible');
      assert((await page.evaluate(() => window.__viewer.eduDecluttered)) === false,
        'declutter class not removed');
      assert(await page.isHidden('#chainBar'), 'chain bar not hidden');
      assert(await page.isHidden('#eduNote'), 'edu note not hidden');
      assert(!(await page.$eval('#edu', b => b.classList.contains('on'))),
        'edu button still pressed');
      assert(await page.$eval('#guide', b => b.classList.contains('on')),
        'guide button not pressed');
      // guide -> edu: guide bar, part focus and the guide button state torn down
      await page.click('#edu');
      await page.waitForFunction(() => window.__viewer.eduMode, null, { timeout: 3000 });
      assert((await page.evaluate(() => window.__viewer.guideOn)) === false, 'guide still on');
      assert(await page.isHidden('#guideBar'), 'guide bar not hidden');
      assert((await page.evaluate(() => window.__viewer.guideVisibleCount())) === 39,
        'guide part focus not restored');
      assert((await page.evaluate(() => window.__viewer.t)) === 1,
        'assembly progress not restored to 1');
      assert(!(await page.$eval('#guide', b => b.classList.contains('on'))),
        'guide button still pressed');
      assert(await page.$eval('#edu', b => b.classList.contains('on')),
        'edu button not pressed');
      await page.close();
    });

    // ---- (y) ledger search ---------------------------------------------------
    await test('y: ledger search filters rows and restores', async () => {
      const page = await newPage(browser);
      await page.goto(BASE, { waitUntil: 'load' });
      await waitDataset(page, 39);
      const visibleRows = () => page.$$eval('#listRows div:not(.nomatch)',
        els => els.filter(e => e.style.display !== 'none').map(e => e.textContent));
      // pinyin (from part.name)
      await page.fill('#partsearch', 'xiaang');
      let rows = await visibleRows();
      assert(rows.length === 1 && rows[0].includes('下昂'),
        `xiaang should match only 下昂, got ${rows.length}`);
      assert((await page.innerText('#partcount')).trim() === '1 / 39', 'match count wrong');
      // EN gloss (glossary)
      await page.fill('#partsearch', 'bracket cap plank');
      rows = await visibleRows();
      assert(rows.length === 1 && rows[0].includes('替木'), 'gloss search failed');
      // hanzi + type
      await page.fill('#partsearch', 'sandou');
      rows = await visibleRows();
      assert(rows.length === 14 && rows.every(r => r.includes('散斗')),
        `sandou should match 14 rows, got ${rows.length}`);
      // no match -> empty state
      await page.fill('#partsearch', 'zzz');
      assert((await visibleRows()).length === 0, 'zzz should match nothing');
      assert(await page.isVisible('#listRows .nomatch'), 'no-match line missing');
      assert((await page.innerText('#listRows .nomatch')).includes('无匹配'),
        'no-match line not bilingual');
      // clearing restores all rows
      await page.fill('#partsearch', '');
      assert((await visibleRows()).length === 39, 'clearing did not restore');
      // Esc restores too
      await page.fill('#partsearch', 'xiaang');
      await page.press('#partsearch', 'Escape');
      assert((await visibleRows()).length === 39, 'Esc did not restore');
      assert((await page.inputValue('#partsearch')) === '', 'Esc did not clear the input');
      await page.close();
    });

    // ---- (z) info panel: support path + display-only mm ruler ----------------
    await test('z: info panel support path reaches 栌斗→柱; mm toggle converts', async () => {
      const page = await newPage(browser);
      await page.goto(BASE, { waitUntil: 'load' });
      await waitDataset(page, 39);
      const id = await page.evaluate(() =>
        window.ASSEMBLY.parts.find(p => p.type === 'xiaang').id);
      await page.evaluate(i => window.__viewer.selectPart(i), id);
      // support path section
      const nodes = await page.$$eval('#info .sp-node', els => els.map(e => e.innerText));
      assert(nodes.length >= 2, `support path too short: ${nodes.length}`);
      assert(nodes[nodes.length - 1].includes('柱'), `path must end at 柱: ${nodes}`);
      assert(nodes[nodes.length - 2].includes('栌斗'), `path must pass 栌斗: ${nodes}`);
      assert(nodes[0].includes('下昂'), `path must start at the selected part: ${nodes}`);
      const kinds = await page.$$eval('#info .sp-link',
        els => els.map(e => e.classList.contains('inf')));
      assert(kinds.length === nodes.length - 1, 'link markers != nodes-1');
      assert(kinds.some(Boolean) && kinds.some(k => !k),
        'path should mix solid (recorded) and dashed (inferred) links');
      const hook = await page.evaluate(i => window.__viewer.supportPath(i), id);
      assert(hook && hook.nodes.length >= 3 &&
             hook.nodes[hook.nodes.length - 1] === 'ctx:column',
        'supportPath hook broken');
      // mm ruler: hidden by default
      const mmDisplay = () => page.$eval('#info td.mm',
        e => getComputedStyle(e).display);
      assert((await mmDisplay()) === 'none', 'mm column should start hidden');
      await page.click('#mmToggle');
      assert((await mmDisplay()) === 'table-cell', 'mm column did not open');
      assert((await page.evaluate(() => window.__viewer.mmMode)) === true, 'mmMode hook');
      // grade 3 → 1 fen = 7.5/15 × 31.2 = 15.6 mm; 下昂 run 30 → 468
      const mmOf = key => page.evaluate(k => {
        for (const tr of document.querySelectorAll('#info table tr')) {
          const tds = tr.querySelectorAll('td');
          if (tds.length === 3 && tds[0].textContent === k) return tds[2].textContent;
        }
        return null;
      }, key);
      assert((await mmOf('run')) === '468',
        `run 30 fen should be 468 mm, got ${await mmOf('run')}`);
      assert((await mmOf('section')) === '[234, 156]',
        `section [15,10] should convert element-wise, got ${await mmOf('section')}`);
      assert((await mmOf('slope')) === '—', 'slope is a ratio — must stay unitless');
      assert((await mmOf('jumps')) === '—', 'jumps is a count — must stay unitless');
      const note = await page.innerText('#info');
      assert(note.includes('分°为准') && note.includes('fen authoritative'),
        'fen-authoritative label missing');
      await page.screenshot({ path: path.join(SHOTS, 'info-supportpath-mm.png') });
      // toggle back off
      await page.click('#mmToggle');
      assert((await mmDisplay()) === 'none', 'mm column did not close');
      await page.close();
    });

    // ---- (aa) mobile 390×844 -------------------------------------------------
    await test('aa: 390x844 — model fully framed, sheet rows clear, guide bar docked', async () => {
      const page = await newPage(browser, 390, 844);
      await page.goto(BASE, { waitUntil: 'load' });
      await waitDataset(page, 39);
      await waitFramed(page);
      // single-row HUD
      const hudH = await page.$eval('#hud', e => e.offsetHeight);
      assert(hudH < 60, `mobile HUD should be one row, got ${hudH}px`);
      // the whole model inside the canvas bounds (projection + pixel readback)
      const b = await page.evaluate(() => window.__viewer.screenBounds());
      assert(b.minX >= 0 && b.maxX <= 390 && b.minY >= 0 && b.maxY <= 844,
        `model cropped: ${JSON.stringify(b)}`);
      const st = await page.evaluate(() => window.__viewer.frameStats());
      assert(st.edgeBg > 0.9, `canvas border not clean (edgeBg ${st.edgeBg}) — model cropped`);
      await page.screenshot({ path: path.join(SHOTS, 'mobile-390-first-load.png') });
      // bottom sheet: rows 00/01 genuinely visible (nothing fixed covers them)
      await page.click('#listToggle');
      await page.waitForSelector('#partlist.open', { timeout: 3000 });
      await page.waitForTimeout(350);
      for (const idx of [0, 1]) {
        const ok = await page.evaluate(i => {
          const row = document.querySelector(`#listRows div[data-index="${i}"]`);
          const r = row.getBoundingClientRect();
          const sheet = document.getElementById('partlist').getBoundingClientRect();
          if (r.top < sheet.top || r.bottom > innerHeight || r.height === 0) return false;
          const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
          return hit === row || row.contains(hit);
        }, idx);
        assert(ok, `sheet row 0${idx} is obscured or out of view`);
      }
      await page.screenshot({ path: path.join(SHOTS, 'mobile-390-sheet.png') });
      await page.click('#listToggle');
      await page.waitForTimeout(300);
      // guide caption bar stays off the canvas centre
      await page.click('#guide');
      await page.waitForFunction(() => window.__viewer.guideOn, null, { timeout: 3000 });
      await page.evaluate(() => window.__viewer.guideTo(6));
      await page.waitForTimeout(900);
      const clash = await page.evaluate(() => {
        const r = document.getElementById('guideBar').getBoundingClientRect();
        const cx = { x0: innerWidth * 0.25, x1: innerWidth * 0.75,
                     y0: innerHeight * 0.32, y1: innerHeight * 0.68 };
        return !(r.right < cx.x0 || r.left > cx.x1 || r.bottom < cx.y0 || r.top > cx.y1);
      });
      assert(!clash, 'guide caption bar overlaps the canvas centre');
      assert((await page.evaluate(() => window.__viewer.guideVisibleCount())) === 6,
        'mobile guide focus broken');
      await page.screenshot({ path: path.join(SHOTS, 'mobile-390-guide.png') });
      assert(page.errors.length === 0, `page errors: ${page.errors.join(' | ')}`);
      await page.close();
    });

    // ---- (ab) edu declutter + lattice grid toggle ----------------------------
    await test('ab: edu declutters into a ? toggle; lattice grid toggles', async () => {
      const page = await newPage(browser);
      await page.goto(BASE, { waitUntil: 'load' });
      await waitDataset(page, 39);
      await page.click('#edu');
      await page.waitForFunction(() => window.__viewer.eduMode, null, { timeout: 3000 });
      assert((await page.evaluate(() => window.__viewer.eduDecluttered)) === true,
        'declutter not active in edu mode');
      assert(await page.isHidden('#legend'), 'legend should be collapsed');
      assert(await page.isVisible('#eduNote'), 'the ? toggle should stay visible');
      // lattice grid defaults ON in edu
      assert((await page.evaluate(() => window.__viewer.gridVisible)) === true,
        'grid should default on in edu');
      assert((await page.evaluate(() => window.__viewer._view.gridGroup.visible)) === true,
        'grid group not visible');
      await page.screenshot({ path: path.join(SHOTS, 'edu-declutter.png') });
      // ? reopens legend + note, and collapses again
      await page.click('#eduNote');
      assert(await page.isVisible('#legend'), '? did not reopen the legend');
      const noteTxt = await page.innerText('#eduNote');
      assert(noteTxt.includes('互斥') && noteTxt.includes('mutually exclusive'),
        'edu note should state the edu/guide exclusivity');
      await page.click('#eduNote');
      assert(await page.isHidden('#legend'), '? did not collapse again');
      // grid toggle via the HUD button
      await page.click('#gridBtn');
      assert((await page.evaluate(() => window.__viewer.gridVisible)) === false,
        'grid did not switch off');
      assert((await page.evaluate(() => window.__viewer._view.gridGroup.visible)) === false,
        'grid group still visible');
      await page.click('#gridBtn');
      assert((await page.evaluate(() => window.__viewer.gridVisible)) === true,
        'grid did not switch back on');
      await page.click('#edu');   // edu off -> grid off by default
      assert((await page.evaluate(() => window.__viewer.gridVisible)) === false,
        'grid should default off outside edu');
      // grid + direction indicator shot (grid toggled on manually outside edu)
      await page.click('#gridBtn');
      await page.waitForTimeout(300);
      assert(await page.isVisible('#dirChip'), 'direction chip missing');
      const dir = await page.innerText('#dirChip');
      assert(dir.includes('内') && dir.includes('interior') && dir.includes('外') &&
             dir.includes('eave'), 'direction chip not bilingual');
      await page.screenshot({ path: path.join(SHOTS, 'grid-direction.png') });
      await page.close();
    });

    // ---- (ac) verification chip ----------------------------------------------
    await test('ac: verification chip — static CLEAN, expert warnings, legacy neutral', async () => {
      const page = await newPage(browser);
      await page.goto(BASE, { waitUntil: 'load' });
      await waitDataset(page, 39);
      // static dataset: green CLEAN chip from meta.verification
      assert((await page.evaluate(() => window.__viewer.verification)) === 'clean',
        'default static dataset should verify clean');
      assert((await page.getAttribute('#vchip', 'data-state')) === 'clean', 'chip state');
      const chipTxt = await page.innerText('#vchip');
      assert(chipTxt.includes('校验') && chipTxt.includes('CLEAN'), `chip text: ${chipTxt}`);
      const tip = await page.getAttribute('#vchip', 'title');
      assert(tip.includes('fit') && tip.includes('paths') && tip.includes('contacts') &&
             tip.includes('checked') && tip.includes('scope'),
        `chip tooltip missing detail: ${tip}`);
      await page.screenshot({ path: path.join(SHOTS, 'chip-clean.png'),
        clip: { x: 0, y: 0, width: 1280, height: 120 } });
      // expert-loaded illegal API build -> amber warnings (same combo as (o))
      await page.click('#paramBtn');
      await page.fill('#pMiao', '1');
      await page.fill('#pAng', '1');
      await page.fill('#pRuns', '30,1');
      await page.check('#pAllow');
      await page.click('#pBuild');
      await page.waitForFunction(() =>
        window.__viewer.datasetKey === 'custom' && window.__viewer.nParts === 39,
        null, { timeout: 20000 });
      assert((await page.evaluate(() => window.__viewer.verification)) === 'warnings',
        'expert illegal build should show warnings');
      assert((await page.getAttribute('#vchip', 'data-state')) === 'warnings', 'chip not amber');
      assert((await page.innerText('#vchip')).includes('警告'), 'chip text not warnings');
      await page.screenshot({ path: path.join(SHOTS, 'chip-warnings.png'),
        clip: { x: 0, y: 0, width: 1280, height: 120 } });
      // (strict-rejected sets never load — covered by test o; a clean API build
      // would report clean through the same kept report)
      // legacy payload without meta.verification -> neutral unverified
      const neutral = await page.evaluate(() => window.__viewer.verifyState(null, null));
      assert(neutral.status === 'unverified' && neutral.text.includes('未校验'),
        `legacy payload should be neutral: ${JSON.stringify(neutral)}`);
      await page.close();
    });

    // ---- (ad) edu progressive disclosure: active-part labeling --------------
    await test('ad: edu labels only the active step; all-labels toggle reveals chain', async () => {
      const page = await newPage(browser);
      await page.goto(BASE, { waitUntil: 'load' });
      await waitDataset(page, 39);
      await page.click('#edu');
      await page.waitForFunction(() => window.__viewer.eduMode, null, { timeout: 3000 });
      const visiblePartLabels = () => page.$$eval('#labelLayer .lbl:not(.ctx)',
        els => els.filter(e => e.offsetParent !== null).map(e => e.dataset.partId));
      // default: only the active chain step's part (hard limit ~3 incl. selection)
      let ids = await visiblePartLabels();
      assert(ids.length <= 3 && ids.length >= 1,
        `edu default must show ~1 active part label, got ${ids.length}`);
      assert((await page.evaluate(() => window.__viewer.allLabelsOn)) === false,
        'all-labels must default to off');
      // advancing the chain moves the label to the next part
      await page.click('#chainNext');
      await page.waitForTimeout(300);
      const ids2 = await visiblePartLabels();
      assert(ids2.length === ids.length && ids2[0] !== ids[0],
        `label did not follow the chain step: ${ids} -> ${ids2}`);
      // 全部标注 reveals the whole chain, and hides again
      await page.click('#chainAllLbl');
      await page.waitForTimeout(300);
      const all = await visiblePartLabels();
      assert(all.length === 8, `全部标注 should label all 8 chain parts, got ${all.length}`);
      assert((await page.evaluate(() => window.__viewer.allLabelsOn)) === true,
        'allLabelsOn flag not set');
      await page.screenshot({ path: path.join(SHOTS, 'edu-labels-all.png') });
      await page.click('#chainAllLbl');
      await page.waitForTimeout(300);
      assert((await visiblePartLabels()).length === ids.length,
        'all-labels did not collapse back to the active part');
      // follow-load labels the route nodes only
      const gz = await page.evaluate(() =>
        window.ASSEMBLY.parts.find(p => p.type === 'guazigong').id);
      await page.evaluate(i => window.__viewer.followPart(i), gz);
      await page.waitForTimeout(300);
      const routeIds = await page.evaluate(() =>
        window.__viewer.followRoute().nodes.filter(i => !i.startsWith('ctx:')));
      const lblIds = await visiblePartLabels();
      assert(lblIds.length === routeIds.length &&
             lblIds.every(i => routeIds.includes(i)),
        `follow labels must be exactly the route nodes: ${lblIds} vs ${routeIds}`);
      await page.close();
    });

    // ---- (ae) leader lines + anchor dots ------------------------------------
    await test('ae: every visible part label has a leader line and anchor dot', async () => {
      const page = await newPage(browser);
      await page.goto(BASE, { waitUntil: 'load' });
      await waitDataset(page, 39);
      await page.click('#edu');
      await page.waitForFunction(() => window.__viewer.eduMode, null, { timeout: 3000 });
      await page.evaluate(() => window.__viewer.setAllLabels(true));
      await page.waitForTimeout(400);          // frames update the SVG lines
      const viz = await page.evaluate(() => window.__viewer.labelViz());
      assert(viz.parts.length >= 8, `expected >=8 labeled parts, got ${viz.parts.length}`);
      for (const p of viz.parts) {
        assert(p.dotVisible, `anchor dot not visible for ${p.id}`);
        assert(p.line, `leader line missing for ${p.id}`);
        const len = Math.hypot(p.line.x2 - p.line.x1, p.line.y2 - p.line.y1);
        assert(len > 3, `leader line degenerate for ${p.id}`);
        for (const [x, y] of [[p.line.x1, p.line.y1], [p.line.x2, p.line.y2]]) {
          assert(x >= -4 && x <= viz.w + 4 && y >= -4 && y <= viz.h + 4,
            `leader endpoint off-viewport for ${p.id}: ${x},${y}`);
        }
      }
      assert(viz.ctxLines === 2, `expected 2 context leader lines, got ${viz.ctxLines}`);
      // leaders hide with their labels
      await page.click('#labels');
      await page.waitForTimeout(300);
      const off = await page.evaluate(() => window.__viewer.labelViz());
      assert(off.parts.length === 0 && off.ctxLines === 0,
        'leader lines/dots did not hide with the labels');
      await page.close();
    });

    // ---- (af) roof/column context: flush contact + load-entry + facts --------
    await test('af: roof bears on 撩檐方, column meets 栌斗, entry arrow + facts', async () => {
      const page = await newPage(browser);
      await page.goto(BASE, { waitUntil: 'load' });
      await waitDataset(page, 39);
      await page.click('#edu');
      await page.waitForFunction(() => window.__viewer.eduMode, null, { timeout: 3000 });
      const g = await page.evaluate(() => window.__viewer.ctxGeometry());
      assert(Math.abs(g.roofBottom - g.tieTop) <= 0.5,
        `slab underside ${g.roofBottom} must sit on the tie top ${g.tieTop}`);
      assert(Math.abs(g.columnTop - g.ludouBottom) <= 0.5,
        `column top ${g.columnTop} must meet the 栌斗 bottom ${g.ludouBottom}`);
      assert(g.entryArrow, 'load-entry arrow missing');
      assert(g.roofSpan && g.roofSpan[2] === 4 && g.roofSpan[0] > 0 && g.roofSpan[1] > 0,
        `schematic slab size missing: ${g.roofSpan}`);
      // context labels are two-liners with role + schematic marking
      const ctx = await page.$$eval('#labelLayer .lbl.ctx',
        els => els.filter(e => e.offsetParent !== null).map(e => e.innerText));
      const roof = ctx.find(t => t.includes('roof')) || '';
      assert(roof.includes('示意') && /荷载来源|load source/.test(roof),
        `roof label wrong: ${roof}`);
      const col = ctx.find(t => t.includes('column')) || '';
      assert(col.includes('示意') && /承重|supporting/.test(col),
        `column label wrong: ${col}`);
      // roof caption: what it is, how big in fen, where it connects
      await page.evaluate(() => window.__viewer.setChainStep(0));
      const cap = await page.innerText('#chainCap');
      assert(/≈?\d+×\d+×\d+ 分 fen/.test(cap), `roof caption missing fen size: ${cap}`);
      assert(cap.includes('撩檐方') && /bears flush/.test(cap),
        `roof caption missing connection: ${cap}`);
      assert(/arrow|箭头/.test(cap), `roof caption missing load entry: ${cap}`);
      // column caption: role + connection
      await page.evaluate(() => window.__viewer.setChainStep(window.__viewer.chainLength - 1));
      const cap2 = await page.innerText('#chainCap');
      assert(cap2.includes('栌斗') && /承|support/.test(cap2),
        `column caption wrong: ${cap2}`);
      // closeup: slab flush on the tie + entry arrow (front, near tie level)
      await page.evaluate(() => window.__viewer.setChainStep(0));
      await page.evaluate(() => {
        const v = window.__viewer._view;
        v.camera.position.set(10, -240, 155);
        v.controls.target.set(30, -5, 108);
        v.controls.update();
      });
      await page.waitForTimeout(400);
      await page.screenshot({ path: path.join(SHOTS, 'edu-roof-closeup.png') });
      await page.close();
    });
  } finally {
    await browser.close();
    server.kill();
  }

  // ---- (p) graceful degradation without the API server ----------------------
  // Serve the viewer from a plain http.server (no /api) on a second port.
  const PORT2 = PORT + 10;
  const staticOnly = spawn('python', ['-m', 'http.server', String(PORT2),
    '--bind', '127.0.0.1'], { cwd: ROOT, stdio: 'ignore' });
  try {
    await waitForServer(`http://127.0.0.1:${PORT2}/viewer/index.html`);
    const browser2 = await chromium.launch();
    try {
      await test('p: no API server — clear hint, static datasets unaffected', async () => {
        const page = await newPage(browser2);
        await page.goto(`http://127.0.0.1:${PORT2}/viewer/index.html`,
          { waitUntil: 'load' });
        await waitDataset(page, 39);          // static dataset loads fine
        await page.click('#paramBtn');
        await page.click('#pBuild');
        await page.waitForFunction(() => {
          const s = document.getElementById('pStatus');
          return s.dataset.kind === 'err' && s.innerText.includes('serve.py');
        }, null, { timeout: 10000 });
        const txt = await page.innerText('#pStatus');
        assert(txt.includes('python tools/serve.py'), `hint missing: ${txt}`);
        // static datasets still work after the failed API call
        await page.selectOption('#setSel', 'puzuo4');
        await page.waitForFunction(() => window.__viewer.datasetKey === 'puzuo4',
          null, { timeout: 15000 });
        await waitDataset(page, 20);
        assert(page.errors.length === 0, `page errors: ${page.errors.join(' | ')}`);
        await page.screenshot({ path: path.join(SHOTS, 'param-server-down.png') });
        await page.close();
      });
    } finally {
      await browser2.close();
    }
  } finally {
    staticOnly.kill();
  }

  // ---- summary ---------------------------------------------------------------
  const failed = results.filter(r => !r.ok);
  console.log('\n' + '='.repeat(60));
  for (const r of results) console.log(`${r.ok ? 'PASS' : 'FAIL'}  ${r.name}`);
  console.log('='.repeat(60));
  console.log(`${results.length - failed.length}/${results.length} tests passed` +
    (failed.length ? ` — FAILED: ${failed.map(f => f.name).join('; ')}` : ''));
  process.exit(failed.length ? 1 : 0);
}

main().catch(e => { console.error('SUITE ERROR:', e); process.exit(1); });
