// Turns every diagram into a picture. Run from the frontend folder, which has Playwright:
//   node ../docs/thesis/report/source/shoot.mjs <diagrams.html> <folder for pictures>
import { createRequire } from "node:module";
import { pathToFileURL } from "node:url";

const { chromium } = createRequire(`${process.cwd()}/package.json`)("@playwright/test");
const [source, out] = process.argv.slice(2);
const browser = await chromium.launch({ channel: "chrome" });
const page = await browser.newPage({ viewport: { width: 1160, height: 900 }, deviceScaleFactor: 2 });
await page.goto(pathToFileURL(source).href);
for (const figure of await page.locator(".f").all()) {
  await figure.screenshot({ path: `${out}/${await figure.getAttribute("id")}.png` });
}
await browser.close();
