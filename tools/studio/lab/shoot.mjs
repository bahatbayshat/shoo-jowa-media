// shoot.mjs: screenshot local HTML files headless (one browser for many pages).
//   node shoot.mjs <width> <height> <a.html> [b.html ...]   -> a.png, b.png next to each file
import { createRequire } from "node:module";
const require = createRequire("/home/claude/hf/node_modules/");
const puppeteer = require("puppeteer-core");
const [w, h, ...files] = process.argv.slice(2);
const browser = await puppeteer.launch({ executablePath: process.env.HYPERFRAMES_CHROME_PATH || "/usr/bin/google-chrome",
  headless: true, args: ["--no-sandbox", "--allow-file-access-from-files", "--font-render-hinting=none"] });
const page = await browser.newPage();
await page.setViewport({ width: +w, height: +h, deviceScaleFactor: 1 });
for (const f of files) {
  await page.goto("file://" + f, { waitUntil: "load" });
  await page.evaluate(async () => { await document.fonts.ready; });
  await page.screenshot({ path: f.replace(/\.html$/, ".png") });
}
await browser.close();
