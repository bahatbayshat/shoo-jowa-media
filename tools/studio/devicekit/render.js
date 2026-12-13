// devicekit render: node render.js '<cfg json>' out.mp4 [--still t]
// Steps the scene's clock frame by frame (30 fps), JPEG q92 screenshots, ffmpeg -> H.264 1080x1920.
// Measured cost here (13 Dec): ~0.3-0.5 s per frame, so a 4 s shot is about 40-60 s.
const {spawn, execFileSync} = require('child_process');
const fs = require('fs'), path = require('path'), os = require('os');
const puppeteer = require('/home/claude/hf/node_modules/puppeteer-core');
const CHROME = process.env.HYPERFRAMES_CHROME_PATH || '/usr/bin/google-chrome';
(async () => {
  const [cfgJson, out, flag, tStill] = process.argv.slice(2);
  const cfg = Object.assign({dur: 4}, JSON.parse(cfgJson || '{}'));
  const port = 8800 + Math.floor(Math.random() * 100);
  const srv = spawn('python3', ['-m', 'http.server', String(port), '--bind', '127.0.0.1'], {cwd: __dirname, stdio: 'ignore'});
  await new Promise(r => setTimeout(r, 700));
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'dk-'));
  const browser = await puppeteer.launch({executablePath: CHROME, headless: true, args: ['--no-sandbox', '--ignore-gpu-blocklist', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']});
  try {
    const page = await browser.newPage(); await page.setViewport({width: 1080, height: 1920, deviceScaleFactor: 1});
    await page.goto(`http://127.0.0.1:${port}/scene.html?cfg=${encodeURIComponent(JSON.stringify(cfg))}`, {waitUntil: 'load'});
    await page.waitForFunction('window.ready===true', {timeout: 90000});
    if (flag === '--still') {
      await page.evaluate(`renderAt(${+tStill})`); await page.screenshot({path: out, type: 'jpeg', quality: 92}); return;
    }
    const n = Math.round(cfg.dur * 30), t0 = Date.now();
    for (let i = 0; i < n; i++) {
      await page.evaluate(`renderAt(${i / 30})`);
      await page.screenshot({path: path.join(tmp, `f${String(i).padStart(4, '0')}.jpg`), type: 'jpeg', quality: 92});
    }
    console.log(`frames ${n} in ${((Date.now() - t0) / 1000).toFixed(1)} s`);
    const part = out.replace(/\.mp4$/, '.part.mp4');
    execFileSync('ffmpeg', ['-v', 'error', '-y', '-framerate', '30', '-i', path.join(tmp, 'f%04d.jpg'), '-c:v', 'libx264', '-crf', '16', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', part]);
    fs.renameSync(part, out); console.log(out);
  } finally { await browser.close(); srv.kill(); fs.rmSync(tmp, {recursive: true, force: true}); }
})().catch(e => { console.error(e); process.exit(1); });
