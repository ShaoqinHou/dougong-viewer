// One-off audit probe for the comparison project (NOT part of run_tests.js).
// Drives their dev server UI via window.dougong + DOM, saves screenshots to shots/theirs-*.png.
const { chromium } = require('playwright');
const path = require('path');

const BASE = process.argv[2] || 'http://localhost:3002/';
const SHOTS = path.join(__dirname, 'shots');

async function shot(page, name) {
  await page.screenshot({ path: path.join(SHOTS, `theirs-${name}.png`) });
  console.log(`shot: theirs-${name}.png`);
}

async function dumpControls(page, tag) {
  const info = await page.evaluate(() => {
    const btns = [...document.querySelectorAll('button, [role="button"], input[type="search"], input:not([type=hidden])')]
      .map(b => ({ text: (b.textContent || '').trim().slice(0, 40), testid: b.getAttribute('data-testid'), type: b.getAttribute('type'), placeholder: b.getAttribute('placeholder') }))
      .filter(b => b.text || b.testid || b.placeholder);
    return btns.slice(0, 60);
  });
  console.log(`--- controls (${tag}):`, JSON.stringify(info, null, 1));
}

async function main() {
  const browser = await chromium.launch();
  const errors = [];

  // ---------- desktop ----------
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  page.on('pageerror', e => errors.push('pageerror: ' + e));
  page.on('console', m => { if (m.type() === 'error') errors.push('console: ' + m.text()); });
  await page.goto(BASE, { waitUntil: 'load', timeout: 60000 });
  await page.waitForFunction(() => window.dougong && window.dougong.getAssembly, null, { timeout: 60000 });
  await page.waitForTimeout(2500);
  const asm = await page.evaluate(() => {
    const a = window.dougong.getAssembly();
    return { parts: a.parts.length, config: window.dougong.getConfig ? window.dougong.getConfig() : null };
  });
  console.log('assembly:', JSON.stringify(asm).slice(0, 400));
  await shot(page, 'desktop-first-load');
  await dumpControls(page, 'desktop');

  // variant switch to 8 puzuo
  await page.evaluate(() => window.dougong.setVariant({ puzuo: 8 }));
  await page.waitForTimeout(1500);
  await shot(page, 'desktop-8puzuo');
  console.log('8-puzuo parts:', await page.evaluate(() => window.dougong.getAssembly().parts.length));

  // explode
  await page.evaluate(() => window.dougong.setAssemblyProgress(0.0));
  await page.waitForTimeout(800);
  await shot(page, 'desktop-exploded');
  await page.evaluate(() => window.dougong.setAssemblyProgress(1.0));
  await page.waitForTimeout(800);

  // try to find + use step guide / search via DOM heuristics
  const guideBtn = await page.locator('button:has-text("guide"), button:has-text("Guide"), button:has-text("step"), button:has-text("Step")').first();
  if (await guideBtn.count()) { await guideBtn.click(); await page.waitForTimeout(1200); await shot(page, 'desktop-step-guide'); }
  else console.log('no step-guide button found by text');
  const search = await page.locator('input[placeholder*="earch"], input[type="search"]').first();
  if (await search.count()) { await search.fill('xiaang'); await page.waitForTimeout(600); await shot(page, 'desktop-search-xiaang'); }
  else console.log('no search input found');
  // select a part via API for inspector
  await page.evaluate(() => {
    const a = window.dougong.getAssembly();
    const xa = a.parts.find(p => p.type === 'xiaang') || a.parts[10];
    window.dougong.selectPart && window.dougong.selectPart(xa.id);
  });
  await page.waitForTimeout(900);
  await shot(page, 'desktop-inspector');
  await page.close();

  // ---------- mobile ----------
  const mob = await browser.newPage({ viewport: { width: 390, height: 844 } });
  mob.on('pageerror', e => errors.push('mobile pageerror: ' + e));
  await mob.goto(BASE, { waitUntil: 'load', timeout: 60000 });
  await mob.waitForFunction(() => window.dougong && window.dougong.getAssembly, null, { timeout: 60000 });
  await mob.waitForTimeout(2500);
  await shot(mob, 'mobile-first-load');
  await dumpControls(mob, 'mobile');
  const ledgerBtn = await mob.locator('button:has-text("ledger"), button:has-text("Ledger"), button:has-text("parts"), button:has-text("Parts")').first();
  if (await ledgerBtn.count()) { await ledgerBtn.click(); await mob.waitForTimeout(700); await shot(mob, 'mobile-ledger'); }
  await mob.close();

  console.log('console/page errors:', errors.length ? errors.slice(0, 10) : 'none');
  await browser.close();
}
main().catch(e => { console.error('PROBE FAIL:', e.message); process.exit(1); });
