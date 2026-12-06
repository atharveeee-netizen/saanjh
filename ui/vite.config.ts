import { createHash } from "node:crypto";
import { existsSync, readdirSync, readFileSync, rmSync, statSync, writeFileSync } from "node:fs";
import { join, relative, sep } from "node:path";
import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react";
import { viteSingleFile } from "vite-plugin-singlefile";

type ManifestChunk = { file: string; imports?: string[]; dynamicImports?: string[]; css?: string[]; assets?: string[]; isEntry?: boolean };

/** Entry points whose code the operator app needs offline (the entry plus the lazy operator route). */
const OPERATOR_SOURCES = ["index.html", "src/operator/OperatorApp.tsx"];

/**
 * Versions the service worker per build and gives it the precache list.
 *
 * - The precache list is the operator app only: the entry chunk, the lazy OperatorApp chunk and their
 *   static imports (from Vite's build manifest), the CSS and self-hosted woff2 fonts, and the data files
 *   the operator screens read (dts, meta, each DT's days/events/households and its featured replay day).
 *   The rest of the console is cached at runtime when visited, not up front.
 * - The version is a hash of every built file, so any deploy (code or data) produces a byte-different
 *   sw.js. The browser sees the new worker, and the page offers "New version available – reload".
 *
 * public/sw.js is a template: `const VERSION = "dev"` and `const PRECACHE = []` are replaced here.
 */
function serviceWorkerBuild(): Plugin {
  let outDir = "dist";
  return {
    name: "saanjh-sw-version",
    apply: "build",
    configResolved(c) { outDir = c.build.outDir; },
    closeBundle() {
      const files: string[] = [];
      const walk = (dir: string) => {
        for (const name of readdirSync(dir)) {
          const p = join(dir, name);
          if (statSync(p).isDirectory()) walk(p);
          else files.push(relative(outDir, p).split(sep).join("/"));
        }
      };
      walk(outDir);
      const manifestPath = join(outDir, ".vite", "manifest.json");
      const manifest: Record<string, ManifestChunk> = existsSync(manifestPath) ? JSON.parse(readFileSync(manifestPath, "utf8")) : {};

      // Code: closure over static imports from the operator entry points.
      const code = new Set<string>();
      const visit = (key: string) => {
        const c = manifest[key];
        if (!c || code.has(c.file)) return;
        code.add(c.file);
        c.css?.forEach((f) => code.add(f));
        c.assets?.forEach((f) => code.add(f));
        c.imports?.forEach(visit);
      };
      OPERATOR_SOURCES.forEach(visit);
      const fonts = files.filter((f) => f.endsWith(".woff2"));

      // Data: what the operator screens read (ReplayProvider, Today, Payouts).
      const data: string[] = [];
      for (const f of ["data/dts.json", "data/meta.json"]) if (files.includes(f)) data.push(f);
      const dtDirs = [...new Set(files.filter((f) => /^data\/dt_[^/]+\//.test(f)).map((f) => f.split("/").slice(0, 2).join("/")))];
      for (const dir of dtDirs) {
        for (const f of ["days.json", "events.json", "households.json"]) if (files.includes(`${dir}/${f}`)) data.push(`${dir}/${f}`);
        try {
          const days = JSON.parse(readFileSync(join(outDir, dir, "days.json"), "utf8")) as { date: string; featured?: boolean }[];
          const featured = days.find((d) => d.featured) ?? days[0];
          if (featured && files.includes(`${dir}/day_${featured.date}.json`)) data.push(`${dir}/day_${featured.date}.json`);
        } catch { /* no days.json: nothing more to precache for this DT */ }
      }

      // Unique entries only (Cache.addAll rejects duplicates); .woff duplicates .woff2, which every SW-capable browser reads.
      const precache = ["./", ...[...new Set([...code, ...fonts, ...data])].filter((f) => files.includes(f) && !f.endsWith(".woff")).sort().map((f) => `./${f}`)];
      const hashed = files.filter((f) => f !== "sw.js" && !f.startsWith(".vite/") && !f.endsWith(".map")).sort();
      const h = createHash("sha256");
      for (const f of hashed) h.update(f).update(readFileSync(join(outDir, f)));
      const version = h.digest("hex").slice(0, 16);

      const swPath = join(outDir, "sw.js");
      const sw = readFileSync(swPath, "utf8");
      if (!sw.includes('const VERSION = "dev";') || !sw.includes("const PRECACHE = [];")) {
        throw new Error("public/sw.js must contain `const VERSION = \"dev\";` and `const PRECACHE = [];` for the build to version it.");
      }
      writeFileSync(swPath, sw.replace('const VERSION = "dev";', `const VERSION = ${JSON.stringify(version)};`)
        .replace("const PRECACHE = [];", `const PRECACHE = ${JSON.stringify(precache)};`));
      // Kept for tooling and docs; the worker itself no longer fetches it.
      const bytes = precache.filter((f) => f !== "./").reduce((s, f) => s + statSync(join(outDir, f.slice(2))).size, 0);
      writeFileSync(join(outDir, "precache-manifest.json"), JSON.stringify({ version, bytes, files: precache }));
      rmSync(join(outDir, ".vite"), { recursive: true, force: true });
      console.log(`sw.js version ${version}: ${precache.length} files precached, ${(bytes / 1024).toFixed(0)} KB`);
    },
  };
}

export default defineConfig(({ mode }) => ({
  base: "./",
  plugins: [react(), ...(mode === "artifact" ? [viteSingleFile()] : [serviceWorkerBuild()])],
  build: { outDir: mode === "artifact" ? "dist-artifact" : "dist", manifest: mode !== "artifact" },
  // config/city_grid.json (shared with dashboard/city_sim.py) sits outside ui/.
  server: { port: 5173, fs: { allow: [".."] } },
}));
