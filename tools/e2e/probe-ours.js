// probe-ours.js — fast visual iteration: key screenshots of the new UI.
// Run from tools/e2e/ with the dev server up on :8017:
//   PLAYWRIGHT_BROWSERS_PATH="$PWD/browsers" node probe-ours.js [only ...]
const { chromium } = require('playwright');
const path = require('path');
const fs = require('fs');

const BASE = 'http://127.0.0.1:8017/viewer/index.html';
const SHOTS = path.join(__dirname, 'shots');
const only = process.argv.slice(2);
const want = n => !only.length || only.includes(n);

function waitDataset(page, n) {
  return page.waitForFunction(
    k => window.__viewer && window.__viewer.nParts > 0 && (!k || window.__viewer.nParts === k),
    n || 0, { timeout: 15000 });
}

// SwiftShader can present the first frames late — force a GL readback (which
// renders synchronously) before trusting a screenshot.
function waitFramed(page) {
  return page.waitForFunction(() => {
    const s = window.__viewer && window.__viewer.frameStats();
    return !!(s && s.variance > 20 && s.bgFraction < 0.95);
  }, null, { timeout: 10000 });
}

async function main() {
  fs.mkdirSync(SHOTS, { recursive: true });
  const browser = await chromium.launch();
  const errors = [];

  if (want('desktop')) {
    const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
    page.on('pageerror', e => errors.push('desktop: ' + e));
    await page.goto(BASE, { waitUntil: 'load' });
    await waitDataset(page, 39);
    await waitFramed(page);
    await page.waitForTimeout(600);
    await page.screenshot({ path: path.join(SHOTS, 'probe-desktop.png') });
    // guide focus
    await page.click('#guide');
    await page.waitForFunction(() => window.__viewer.guideOn, null, { timeout: 3000 });
    await page.evaluate(() => window.__viewer.guideTo(10));
    await page.waitForTimeout(900);
    await page.screenshot({ path: path.join(SHOTS, 'probe-guide-focus.png') });
    await page.evaluate(() => window.__viewer.exitGuide());
    await page.waitForTimeout(400);
    // edu declutter + grid + dirchip
    await page.click('#edu');
    await page.waitForTimeout(700);
    await page.screenshot({ path: path.join(SHOTS, 'probe-edu-declutter.png') });
    // peek
    await page.click('#eduNote');
    await page.waitForTimeout(400);
    await page.screenshot({ path: path.join(SHOTS, 'probe-edu-peek.png') });
    await page.click('#edu');   // edu off
    await page.waitForTimeout(400);
    // info: support path + mm
    const id = await page.evaluate(() => window.ASSEMBLY.parts.find(p => p.type === 'xiaang').id);
    await page.evaluate(i => window.__viewer.selectPart(i), id);
    await page.evaluate(() => window.__viewer.setMm(true));
    await page.waitForTimeout(300);
    await page.screenshot({ path: path.join(SHOTS, 'probe-info-mm.png') });
    await page.close();
  }

  if (want('mobile')) {
    const page = await browser.newPage({ viewport: { width: 390, height: 844 } });
    page.on('pageerror', e => errors.push('mobile: ' + e));
    await page.goto(BASE, { waitUntil: 'load' });
    await waitDataset(page, 39);
    await waitFramed(page);
    await page.waitForTimeout(700);
    await page.screenshot({ path: path.join(SHOTS, 'probe-mobile-first.png') });
    const bounds = await page.evaluate(() => window.__viewer.screenBounds());
    console.log('mobile screenBounds:', JSON.stringify(bounds));
    const stats = await page.evaluate(() => window.__viewer.frameStats());
    console.log('mobile frameStats:', JSON.stringify(stats));
    // sheet
    await page.click('#listToggle');
    await page.waitForTimeout(400);
    await page.screenshot({ path: path.join(SHOTS, 'probe-mobile-sheet.png') });
    await page.click('#listToggle');
    await page.waitForTimeout(300);
    // guide at 390
    await page.click('#guide');
    await page.waitForFunction(() => window.__viewer.guideOn, null, { timeout: 3000 });
    await page.evaluate(() => window.__viewer.guideTo(6));
    await page.waitForTimeout(900);
    await page.screenshot({ path: path.join(SHOTS, 'probe-mobile-guide.png') });
    await page.close();
  }

  if (want('guideframe')) {
    const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
    page.on('pageerror', e => errors.push('guideframe: ' + e));
    await page.goto(BASE, { waitUntil: 'load' });
    await waitDataset(page, 39);
    await waitFramed(page);
    await page.click('#guide');
    await page.waitForFunction(() => window.__viewer.guideOn, null, { timeout: 3000 });
    // step 1 (栌斗, big) and step 24 (散斗, small) — follow framing stress cases
    await page.waitForTimeout(1100);
    await page.screenshot({ path: path.join(SHOTS, 'probe-guide-step1.png') });
    await page.evaluate(() => window.__viewer.guideTo(24));
    await page.waitForTimeout(1100);
    await page.screenshot({ path: path.join(SHOTS, 'probe-guide-step24.png') });
    await page.close();
  }

  await browser.close();
  if (errors.length) { console.log('PAGE ERRORS:\n' + errors.join('\n')); process.exit(1); }
  console.log('probe done');
}
main().catch(e => { console.error(e); process.exit(1); });
