// Renders deck/web/index.html to slide PNG previews and a PDF with selectable text.
// Usage: node scripts/render-deck.mjs [--pdf-only]
import { chromium } from "@playwright/test";
import fs from "node:fs"; import path from "node:path"; import url from "node:url";
const here = path.dirname(url.fileURLToPath(import.meta.url));
const web = path.resolve(here, "../../deck/web");
const prev = path.join(web, "previews"); fs.mkdirSync(prev, { recursive: true });
const pdfOut = path.resolve(here, "../../deck/Sarthi_AI_Deck.pdf");
const b = await chromium.launch({ executablePath: process.env.PW_CHROME || undefined });
const page = await b.newPage({ viewport: { width: 1920, height: 1080 } });
await page.goto(url.pathToFileURL(path.join(web, "index.html")).href + "#1");
await page.evaluate(() => document.fonts.ready);
await page.waitForTimeout(800);
const n = await page.locator(".slide").count();
if (!process.argv.includes("--pdf-only")) {
  for (let k = 1; k <= n; k++) {
    await page.evaluate((k) => { location.hash = "#" + k; }, k);
    await page.keyboard.press(k === 1 ? "Home" : "ArrowRight");
    await page.waitForTimeout(k === 1 ? 1400 : 350);
    await page.screenshot({ path: path.join(prev, `slide-${String(k).padStart(2, "0")}.png`) });
  }
}
await page.emulateMedia({ media: "print" });
await page.pdf({ path: pdfOut, width: "1920px", height: "1080px", printBackground: true, preferCSSPageSize: true });
await b.close();
console.log("slides", n, "pdf", pdfOut, (fs.statSync(pdfOut).size / 1e6).toFixed(2) + " MB");
