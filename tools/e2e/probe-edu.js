// probe-edu.js — visual iteration for the edu UX fixes.
// Run from tools/e2e/ with the dev server up on :8017:
//   PLAYWRIGHT_BROWSERS_PATH="$PWD/browsers" node probe-edu.js
const { chromium } = require('playwright');
const path = require('path');

const BASE = 'http://127.0.0.1:8017/viewer/index.html';
const SHOTS = path.join(__dirname, 'shots');

async function main() {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
  page.on('pageerror', e => console.log('PAGE ERROR:', String(e)));
  await page.goto(BASE, { waitUntil: 'load' });
  await page.waitForFunction(() => window.__viewer && window.__viewer.nParts === 39, null, { timeout: 15000 });
  await page.waitForFunction(() => { const s = window.__viewer.frameStats(); return s && s.variance > 20; }, null, { timeout: 10000 });

  // 1) edu default: active-only labeling
  await page.click('#edu');
  await page.waitForFunction(() => window.__viewer.eduMode, null, { timeout: 3000 });
  await page.evaluate(() => window.__viewer.setChainStep(5));
  await page.waitForTimeout(500);
  await page.screenshot({ path: path.join(SHOTS, 'probe-edu-default.png') });
  const viz1 = await page.evaluate(() => window.__viewer.labelViz());
  console.log('default labels:', JSON.stringify(viz1.parts.map(p => p.id)), 'ctxLines:', viz1.ctxLines);

  // 2) all-labels toggle
  await page.click('#chainAllLbl');
  await page.waitForTimeout(500);
  await page.screenshot({ path: path.join(SHOTS, 'probe-edu-all.png') });
  const viz2 = await page.evaluate(() => window.__viewer.labelViz());
  console.log('all labels count:', viz2.parts.length, 'dots+lines:', viz2.parts.every(p => p.dotVisible && p.line));

  // 3) follow-load
  await page.click('#chainAllLbl');   // back off
  const gz = await page.evaluate(() => window.ASSEMBLY.parts.find(p => p.type === 'guazigong').id);
  await page.evaluate(i => window.__viewer.followPart(i), gz);
  await page.waitForTimeout(500);
  await page.screenshot({ path: path.join(SHOTS, 'probe-edu-follow.png') });

  // 4) roof closeup (chain mode, roof node active — entry arrow + contact)
  await page.evaluate(() => window.__viewer.setChainStep(0));
  await page.waitForTimeout(300);
  await page.evaluate(() => {
    const v = window.__viewer._view;
    const ri = v.roofInfo;
    v.camera.position.set(ri.cx + 100, ri.cy - 170, ri.z + 45);
    v.controls.target.set(ri.cx, ri.cy, ri.z - 10);
    v.controls.update();
  });
  await page.waitForTimeout(400);
  await page.screenshot({ path: path.join(SHOTS, 'probe-edu-roof.png') });
  console.log('ctxGeometry:', JSON.stringify(await page.evaluate(() => window.__viewer.ctxGeometry())));

  await browser.close();
  console.log('probe done');
}
main().catch(e => { console.error(e); process.exit(1); });
