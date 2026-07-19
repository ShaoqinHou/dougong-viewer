// One-off: orbit the model via __viewer.setCam and screenshot (NOT part of run_tests.js).
const { chromium } = require('playwright');
const { spawn } = require('child_process');
const path = require('path');
const ROOT = path.resolve(__dirname, '..', '..');
const PORT = 8053;

async function main() {
  const server = spawn('python', ['tools/serve.py', String(PORT)], { cwd: ROOT, stdio: 'ignore' });
  await new Promise(r => setTimeout(r, 2000));
  try {
    const browser = await chromium.launch();
    const page = await browser.newPage({ viewport: { width: 1100, height: 750 } });
    await page.goto(`http://127.0.0.1:${PORT}/viewer/index.html`, { waitUntil: 'load' });
    await page.waitForFunction(() => window.__viewer && window.__viewer.nParts > 0, null, { timeout: 30000 });
    await page.waitForTimeout(1500);
    for (let i = 0; i < 8; i++) {
      await page.evaluate(az => window.__viewer.setCam(az, 22, 1), i * 45);
      await page.waitForTimeout(300);
      await page.screenshot({ path: path.join(__dirname, 'shots', `orbit-${i}.png`) });
    }
    // low angle + top-ish + close zoom on the joint cluster
    await page.evaluate(() => window.__viewer.setCam(30, 4, 1));
    await page.waitForTimeout(300);
    await page.screenshot({ path: path.join(__dirname, 'shots', 'orbit-low.png') });
    await page.evaluate(() => window.__viewer.setCam(30, 65, 1));
    await page.waitForTimeout(300);
    await page.screenshot({ path: path.join(__dirname, 'shots', 'orbit-top.png') });
    await page.evaluate(() => window.__viewer.setCam(15, 18, 0.32));
    await page.waitForTimeout(300);
    await page.screenshot({ path: path.join(__dirname, 'shots', 'orbit-joint-zoom.png') });
    // re-frame first: distFactor multiplies the CURRENT distance, so calling
    // setCam again at 0.32 right after the first zoom would compound to
    // ~0.10 and park the camera inside the timber (culled backfaces).
    await page.evaluate(() => window.__viewer.frame());
    await page.waitForTimeout(300);
    await page.evaluate(() => window.__viewer.setCam(195, 12, 0.32));
    await page.waitForTimeout(300);
    await page.screenshot({ path: path.join(__dirname, 'shots', 'orbit-joint-zoom-back.png') });
    console.log('orbit shots saved');
    await browser.close();
  } finally { server.kill(); }
}
main().catch(e => { console.error('FAIL:', e.message); process.exit(1); });
