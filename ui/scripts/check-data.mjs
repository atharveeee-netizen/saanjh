// prebuild guard: the UI bundles the replay data from ui/public/data, which is generated (and gitignored).
// Building without it produces a console that fails on every screen, so stop with a clear message.
// This script only checks; it never runs Python.
import { existsSync, readdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const data = join(dirname(fileURLToPath(import.meta.url)), "..", "public", "data");
const required = ["dts.json", "meta.json", "fleet.json"];
const missing = !existsSync(data) ? ["public/data/"] : required.filter((f) => !existsSync(join(data, f)));
const dtDirs = existsSync(data) ? readdirSync(data).filter((f) => f.startsWith("dt_")) : [];
if (missing.length || !dtDirs.length) {
  console.error([
    "",
    "ui/public/data is missing or incomplete" + (missing.length ? ` (missing: ${missing.join(", ")})` : " (no dt_* folders)") + ".",
    "Build the data bundle first, from the repository root:",
    "",
    "    python scripts/sync_ui_data.py",
    "",
    "then run the build again.",
    "",
  ].join("\n"));
  process.exit(1);
}
