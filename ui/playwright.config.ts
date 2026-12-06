import { defineConfig } from "@playwright/test";

// If the pinned Playwright can't find its bundled browser, point it at a system Chromium:
//   PW_CHROMIUM_PATH=/opt/pw-browsers/chromium npm run test:e2e
const executablePath = process.env.PW_CHROMIUM_PATH;
const API_PORT = 8765;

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
  webServer: [
    { command: "npx vite preview --port 4173 --strictPort", port: 4173, reuseExistingServer: false },
    // FastAPI backend for e2e/api.spec.ts (API mode). It serves backend/data and keeps operator actions in
    // memory, so every run starts clean. The token's name is what the decision log shows. The default CORS
    // list already allows the preview origin (http://localhost:4173); nothing is loosened for the test.
    // SAANJH_PYTHON picks an interpreter with requirements.txt installed (default: python3).
    {
      command: `${process.env.SAANJH_PYTHON || "python3"} -m uvicorn backend.main:app --host 127.0.0.1 --port ${API_PORT}`,
      cwd: "..",
      url: `http://127.0.0.1:${API_PORT}/api/meta`,
      env: { SAANJH_API_TOKEN: "e2e-token:E2E Operator", SAANJH_CORS_ORIGINS: "" },
      reuseExistingServer: false,
      timeout: 60_000,
    },
  ],
  projects: [{ name: "chromium", use: { browserName: "chromium" } }],
});
