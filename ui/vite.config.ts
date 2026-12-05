import { createHash } from "node:crypto";
import { readdirSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { join, relative, sep } from "node:path";
import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react";
import { viteSingleFile } from "vite-plugin-singlefile";

/**
 * Writes dist/precache-manifest.json: every built file (app shell, chunks, fonts, replay data) for the
 * service worker in public/sw.js to precache. The version is a content hash, so a rebuild with new data
 * or code replaces the offline cache.
 */
function precacheManifest(): Plugin {
  let outDir = "dist";
  return {
    name: "saanjh-precache-manifest",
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
      // .woff duplicates .woff2 for old browsers; every browser that runs a service worker reads woff2.
      const list = files.filter((f) => f !== "sw.js" && f !== "precache-manifest.json" && !f.endsWith(".map") && !f.endsWith(".woff")).sort();
      const h = createHash("sha256");
      for (const f of list) h.update(f).update(readFileSync(join(outDir, f)));
      const manifest = { version: h.digest("hex").slice(0, 16), files: ["./", ...list.map((f) => `./${f}`)] };
      writeFileSync(join(outDir, "precache-manifest.json"), JSON.stringify(manifest));
    },
  };
}

export default defineConfig(({ mode }) => ({
  base: "./",
  plugins: [react(), ...(mode === "artifact" ? [viteSingleFile()] : [precacheManifest()])],
  build: { outDir: mode === "artifact" ? "dist-artifact" : "dist" },
  server: { port: 5173 },
}));
