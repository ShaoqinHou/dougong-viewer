// One-off: verify the GitHub Pages deployment renders (NOT part of run_tests.js).
const { chromium } = require('playwright');
(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
  const errors = [];
  page.on('pageerror', e => errors.push(String(e)));
  await page.goto('https://shaoqinhou.github.io/dougong-viewer/viewer/index.html', { waitUntil: 'load', timeout: 60000 });
  await page.waitForFunction(() => window.ASSEMBLY && document.querySelector('canvas'), null, { timeout: 30000 });
  await page.waitForTimeout(2000);
  const info = await page.evaluate(() => ({ parts: window.ASSEMBLY.parts.length, verif: window.__viewer.verification, framed: !!window.__viewer.frameStats() }));
  await page.screenshot({ path: 'shots/live-deploy.png' });
  console.log(JSON.stringify(info), '| pageErrors:', errors.length ? errors.slice(0, 2) : 0);
  await browser.close();
})().catch(e => { console.error('FAIL:', e.message); process.exit(1); });
