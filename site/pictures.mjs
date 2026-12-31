// The pictures of the gallery at /examples/: the first canvas of each example's page, light and dark, on a
// transparent background, in site/pictures/. Run by just site-pictures, after just site-build.
import { mkdirSync, readFileSync, readdirSync } from "node:fs";
import { createServer } from "node:http";
import { createRequire } from "node:module";
import { dirname, extname, join, normalize } from "node:path";
import { fileURLToPath } from "node:url";

const SITE = dirname(fileURLToPath(import.meta.url));
const { chromium } = createRequire(join(SITE, "../web/package.json"))("playwright");

// What happens before the picture, for the figures that are nearly empty at the start.
const click = (name) => (page) => page.locator(`[name="${name}"]`).locator("button, input").first().evaluate((e) => e.click());
const BEFORE = {
  "three-body": [click("run"), 2600],
  "triangle-lines": [async (page) => { for (const t of ["show-medians", "show-euler"]) await click(t)(page); }, 900],
  "sorting-race": [click("run"), 4200],
};

const TYPES = { ".html": "text/html", ".js": "text/javascript", ".png": "image/png" };
const server = createServer((request, answer) => {
  let path = normalize(decodeURIComponent(new URL(request.url, "http://x").pathname));
  if (path.endsWith("/")) path += "index.html";
  try {
    const body = readFileSync(join(SITE, path));
    answer.setHeader("content-type", TYPES[extname(path)] ?? "application/json");
    answer.end(body);
  } catch {
    answer.statusCode = 404;
    answer.end();
  }
});
await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
const url = `http://127.0.0.1:${server.address().port}`;

mkdirSync(join(SITE, "pictures"), { recursive: true });
const names = readdirSync(join(SITE, "examples"), { withFileTypes: true }).filter((e) => e.isDirectory()).map((e) => e.name);
const browser = await chromium.launch();
for (const name of names) for (const colorScheme of ["light", "dark"]) {
  const page = await browser.newPage({ viewport: { width: 1200, height: 1000 }, deviceScaleFactor: 1.25, colorScheme });
  await page.goto(`${url}/examples/${name}/`);
  await page.waitForFunction(() => document.querySelector("mtp-model")?.hasAttribute("data-mtp-ready"));
  await page.waitForTimeout(2600);
  const [act, wait] = BEFORE[name] ?? [];
  if (act) {
    await act(page);
    await page.waitForTimeout(wait);
  }
  await page.addStyleTag({ content: "body, .figure { background: transparent !important; } .fabs { display: none !important; }" });
  await page.locator(".canvases mtp-canvas").first().screenshot({ path: join(SITE, "pictures", `${name}-${colorScheme}.png`), omitBackground: true });
  await page.close();
}
await browser.close();
server.close();
