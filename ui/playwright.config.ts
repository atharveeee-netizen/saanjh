import { defineConfig } from "@playwright/test";

// If the pinned Playwright can't find its bundled browser, point it at a system Chromium:
//   PW_CHROMIUM_PATH=/opt/pw-browsers/chromium npm run test:e2e
const executablePath = process.env.PW_CHROMIUM_PATH;

export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  use: {
    baseURL: "http://localhost:4173",
    viewport: { width: 1440, height: 900 },
    // Service workers are blocked by default so request routing in tests is deterministic;
    // the offline test opts back in.
    serviceWorkers: "block",
    ...(executablePath ? { launchOptions: { executablePath } } : {}),
  },
  webServer: { command: "npx vite preview --port 4173 --strictPort", port: 4173, reuseExistingServer: false },
  projects: [{ name: "chromium", use: { browserName: "chromium" } }],
});
