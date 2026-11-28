// Builds the Architecture tab's drawing: lays out scene.js in headless Chromium with Excalidraw,
// writes architecture-<lang>.excalidraw here (open it on excalidraw.com to edit by hand) and
// src/suva/web/assets/arch/architecture-<lang>.svg for the app (fonts embedded, nothing loaded from outside).
//   pnpm install && node make.mjs [http://localhost:8765/api/meta]
import { build } from "esbuild";
import { chromium } from "playwright";
import { createServer } from "node:http";
import { readFile, writeFile, mkdir, cp } from "node:fs/promises";
import { dirname, join, extname } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const www = join(here, ".www");
const outSvg = join(here, "../../src/suva/web/assets/arch");
const metaUrl = process.argv[2] || "http://localhost:8765/api/meta";

// live counts for "{n} rulings" and "{e} example briefs"
const meta = await fetch(metaUrl).then((r) => r.json()).catch(() => null);
if (!meta) { console.error(`no counts: start the app or pass the /api/meta URL (${metaUrl})`); process.exit(1); }
const LOCALE = { en: "en-US", de: "de-CH", fr: "fr-CH" };
// fr-CH groups with a narrow no-break space that Excalifont lacks
const num = (v, l) => v.toLocaleString(LOCALE[l]).replace(/[  ]/g, " ");

await mkdir(www, { recursive: true });
await writeFile(join(www, "entry.js"), `
  import { exportToSvg, convertToExcalidrawElements, serializeAsJSON } from "@excalidraw/excalidraw";
  import { build } from "../scene.js";
  import { TEXT } from "../text.mjs";
  window.X = { exportToSvg, convertToExcalidrawElements, serializeAsJSON, build, TEXT };`);
await build({ entryPoints: [join(www, "entry.js")], bundle: true, format: "esm", outfile: join(www, "bundle.js"),
  define: { "process.env.NODE_ENV": '"production"' }, loader: { ".woff2": "file", ".css": "empty" }, logLevel: "warning",
  nodePaths: [join(here, "node_modules")] });
await cp(join(here, "node_modules/@excalidraw/excalidraw/dist/prod/fonts"), join(www, "fonts"), { recursive: true });
const latin = "Excalifont-Regular-a88b72a24fb54c9f94e3b5fdaa7481c9.woff2";   // the subset with Latin and accents
await writeFile(join(www, "index.html"), `<!doctype html><meta charset="utf-8">
  <style>@font-face { font-family: Excalifont; src: url(fonts/Excalifont/${latin}); }</style>
  <script>window.EXCALIDRAW_ASSET_PATH = location.origin + "/";</script>
  <script type="module" src="bundle.js"></script><body>`);

const TYPES = { ".html": "text/html", ".js": "text/javascript", ".woff2": "font/woff2" };
const server = createServer(async (req, res) => {
  try {
    const body = await readFile(join(www, decodeURIComponent(new URL(req.url, "http://x").pathname)));
    res.writeHead(200, { "content-type": TYPES[extname(req.url)] || "application/octet-stream" }).end(body);
  } catch { res.writeHead(404).end(); }
}).listen(0);
const origin = `http://localhost:${server.address().port}`;

const browser = await chromium.launch();
const page = await browser.newPage();
page.on("pageerror", (e) => console.error(e));
await page.goto(origin + "/index.html");
await page.waitForFunction(() => window.X);
await page.evaluate(() => document.fonts.load("20px Excalifont", "Aéä"));
await mkdir(outSvg, { recursive: true });

for (const lang of ["en", "de", "fr"]) {
  const vars = { n: num(meta.counts.decisions, lang), e: num(meta.counts.examples, lang) };
  const { svg, json } = await page.evaluate(async ({ lang, vars }) => {
    const { build, TEXT, convertToExcalidrawElements, exportToSvg, serializeAsJSON } = window.X;
    const elements = convertToExcalidrawElements(build(TEXT[lang], vars), { regenerateIds: false });
    const appState = { exportBackground: false, viewBackgroundColor: "#ffffff", exportWithDarkMode: false, exportScale: 1 };
    const el = await exportToSvg({ elements, appState, files: {}, exportPadding: 16 });
    return { svg: el.outerHTML, json: serializeAsJSON(elements, appState, {}, "local") };
  }, { lang, vars });
  await writeFile(join(outSvg, `architecture-${lang}.svg`), svg);
  await writeFile(join(here, `architecture-${lang}.excalidraw`), json);
  console.log(lang, `${Math.round(svg.length / 1024)} KB`);
}
await browser.close();
server.close();
