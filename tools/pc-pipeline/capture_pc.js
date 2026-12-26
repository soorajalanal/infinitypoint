// Render an animation page to JPEG frames using the already-running Chrome (CDP port 9333).
// usage: node capture_pc.js <page.html> <outdir> <fps> [t0] [t1]
const { chromium } = require('playwright-core'); const fs = require('fs'); const path = require('path');
(async () => {
  const [pageFile, out, fpsArg, t0Arg, t1Arg] = process.argv.slice(2); const fps = +fpsArg || 30;
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.connectOverCDP('http://127.0.0.1:9333');
  const ctx = browser.contexts()[0]; const p = await ctx.newPage();
  await p.setViewportSize({ width: 1280, height: 720 });
  await p.goto('file:///' + path.resolve(pageFile).replace(/\\/g, '/')); await p.waitForFunction(() => document.getElementById('logo').complete); await p.evaluate(() => window.ready);
  const TOTAL = await p.evaluate(() => window.TOTAL); const t0 = t0Arg != null ? +t0Arg : 0, t1 = t1Arg != null ? +t1Arg : TOTAL;
  const n0 = Math.round(t0 * fps), n1 = Math.min(Math.round(t1 * fps), Math.ceil(TOTAL * fps)); const start = Date.now();
  for (let n = n0; n < n1; n++) {
    const fp = path.join(out, `f_${String(n).padStart(5, '0')}.jpg`); if (fs.existsSync(fp)) continue;
    const d = await p.evaluate(t => window.frame(t), n / fps); fs.writeFileSync(fp, Buffer.from(d.split(',')[1], 'base64'));
    if (n % 500 === 0) console.log('frame', n, '/', n1, ((Date.now() - start) / 1000).toFixed(0) + 's');
  }
  console.log('DONE', n1 - n0, 'frames', 'TOTAL', TOTAL); await p.close(); await browser.close();
})().catch(e => { console.error('ERR', e.message); process.exit(1); });
