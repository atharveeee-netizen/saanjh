// postbuild guard for GitHub Pages: the site is served from a sub-path (https://<owner>.github.io/saanjh/),
// so dist/ must not reference anything from the server root. index.html, the CSS (fonts), the service
// worker's precache list and the JS chunks must all use relative paths ("./assets/…", "./data/…").
// This script only checks; run it after `vite build` (npm run build:pages does both).
import { readFileSync, readdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const dist = join(dirname(fileURLToPath(import.meta.url)), "..", "dist");
const problems = [];
const html = readFileSync(join(dist, "index.html"), "utf8");
for (const m of html.matchAll(/(?:src|href)="([^"]+)"/g)) if (m[1].startsWith("/")) problems.push(`index.html: ${m[1]}`);
for (const f of readdirSync(join(dist, "assets"))) {
  if (!f.endsWith(".css") && !f.endsWith(".js")) continue;
  const text = readFileSync(join(dist, "assets", f), "utf8");
  for (const m of text.matchAll(/url\((["']?)(\/[^)"']*)\1\)/g)) problems.push(`assets/${f}: url(${m[2]})`);
  for (const m of text.matchAll(/["'`](\/(?:assets|data)\/[^"'`]*)/g)) problems.push(`assets/${f}: ${m[1]}`);
}
const sw = readFileSync(join(dist, "sw.js"), "utf8");
const pre = JSON.parse(sw.match(/const PRECACHE = (\[.*?\]);/s)?.[1] ?? "null");
if (!Array.isArray(pre) || !pre.length) problems.push("sw.js: PRECACHE list missing or empty");
else for (const f of pre) if (!f.startsWith("./")) problems.push(`sw.js precache: ${f}`);
if (problems.length) {
  console.error(["dist/ has root-relative paths that break a sub-path deploy (GitHub Pages):", ...problems.map((p) => `  ${p}`)].join("\n"));
  process.exit(1);
}
console.log(`dist/ is sub-path safe: relative asset, font, data and precache paths (${pre.length} precached files).`);
