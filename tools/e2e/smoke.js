// Smoke test: can we launch chromium, load the viewer, and see a canvas?
const { chromium } = require('playwright');
const { spawn } = require('child_process');
const path = require('path');

const ROOT = path.resolve(__dirname, '..', '..');
const PORT = 8031;

async function main() {
  const server = spawn('python', ['-m', 'http.server', String(PORT), '--bind', '127.0.0.1'],
    { cwd: ROOT, stdio: 'ignore' });
  await new Promise(r => setTimeout(r, 1500));
  try {
    const browser = await chromium.launch();
    const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
    const errors = [];
    page.on('pageerror', e => errors.push(String(e)));
    await page.goto(`http://127.0.0.1:${PORT}/viewer/index.html`, { waitUntil: 'load' });
    await page.waitForFunction(() => window.ASSEMBLY && document.querySelector('canvas'), null, { timeout: 15000 });
    await page.waitForTimeout(1500);
    const nParts = await page.evaluate(() => window.ASSEMBLY.parts.length);
    const canvasCount = await page.evaluate(() => document.querySelectorAll('canvas').length);
    await page.screenshot({ path: path.join(__dirname, 'shots', 'smoke.png') });
    console.log(`OK: canvas=${canvasCount} parts=${nParts} pageErrors=${errors.length}`);
    if (errors.length) console.log('pageerrors:', errors.slice(0, 3));
    await browser.close();
  } finally {
    server.kill();
  }
}
main().catch(e => { console.error('FAIL:', e.message); process.exit(1); });
