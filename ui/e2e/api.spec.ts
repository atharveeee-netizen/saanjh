import { expect, Page, Request, Route, test } from "@playwright/test";

import fs from "node:fs";
import path from "node:path";

// API mode: the console and the operator app talk to the FastAPI backend that playwright.config.ts
// starts on 127.0.0.1:8765 with SAANJH_API_TOKEN="e2e-token:E2E Operator". Operator actions live in
// the backend's memory, so these tests run in order within one backend process and do not reset it.
const API_URL = "http://127.0.0.1:8765";
const TOKEN = "e2e-token";
const SERVER_NAME = "E2E Operator";
// Approval in the UI needs a local operator name; in API mode the server ignores it and logs the
// name that belongs to the token. The local name must therefore never reach the decision log.
const LOCAL_NAME = "Local Name, not the token";

// The featured event, read from the synced bundle (same rule as remediation.spec.ts).
type Ev = { id: string; date: string; start: string; start_block?: number };
const DATA = path.resolve(process.cwd(), "public/data/dt_DT-0423");
const DAYS = JSON.parse(fs.readFileSync(`${DATA}/days.json`, "utf8")) as { date: string; featured: boolean }[];
const EVENTS = ((raw) => (Array.isArray(raw) ? raw : raw.events))(JSON.parse(fs.readFileSync(`${DATA}/events.json`, "utf8"))) as Ev[];
const FEATURED = DAYS.find((d) => d.featured)!.date;
const toBlock = (hhmm: string) => (hhmm === "24:00" ? 96 : Number(hhmm.slice(0, 2)) * 4 + Number(hhmm.slice(3)) / 15);
const DAY_EVENTS = EVENTS.filter((e) => e.date === FEATURED);
const EV = (DAY_EVENTS.find((e) => (e.start_block ?? toBlock(e.start)) >= 68) ?? DAY_EVENTS[0]).id;

test.describe.configure({ mode: "serial" });

/**
 * Point every page of this browser context at the API before any app script runs (Settings stores
 * the same two keys), so nothing is ever read from the bundled data. Then open `hash` and reload.
 */
async function useApi(page: Page, hash: string) {
  await page.context().addInitScript(([url, tok, name]) => {
    localStorage.setItem("saanjh.api", url);
    localStorage.setItem("saanjh.api_token", tok);
    localStorage.setItem("saanjh.operator", name);
  }, [API_URL, TOKEN, LOCAL_NAME] as const);
  await page.goto(`/${hash}`);
  await page.reload();
}

test("the console reads the Overview from the API, and Settings says so", async ({ page }) => {
  const apiCalls: string[] = [];
  page.on("request", (r) => { if (r.url().startsWith(API_URL)) apiCalls.push(new URL(r.url()).pathname); });
  const staticData: string[] = [];
  page.on("request", (r) => { if (/\/data\/dt_/.test(new URL(r.url()).pathname)) staticData.push(r.url()); });
  await useApi(page, "#/");
  await expect(page.getByTestId("next-window")).toHaveAttribute("data-event-id", EV, { timeout: 20_000 });
  expect(apiCalls).toContain("/api/events");
  expect(apiCalls).toContain("/api/dts");
  expect(staticData).toEqual([]);
  await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: /Settings/ }).click();
  await expect(page.getByText("Now reading:")).toContainText("SAANJH API");
});

test("approve logs the token's operator; a stale second approve gets the server's 409; modify awaits approval", async ({ context }) => {
  const a = await context.newPage();
  await useApi(a, `#/events/${EV}`);
  const b = await context.newPage();
  await b.goto(`/#/events/${EV}`);
  for (const p of [a, b]) await expect(p.getByTestId("event-detail")).toHaveAttribute("data-status", "Planned", { timeout: 20_000 });

  const approved = a.waitForResponse((r) => r.url() === `${API_URL}/api/events/${EV}/approve`);
  await a.getByRole("button", { name: "Approve plan" }).click();
  expect((await approved).status()).toBe(200);
  await expect(a.getByTestId("event-detail")).toHaveAttribute("data-status", "Approved");
  const log = a.getByTestId("decision-log");
  await expect(log).toContainText(SERVER_NAME);
  await expect(log).toContainText("Plan approved.");
  await expect(log).not.toContainText(LOCAL_NAME);

  // Tab B still shows the plan as Planned (API mode has no cross-tab event); the server refuses.
  await expect(b.getByTestId("event-detail")).toHaveAttribute("data-status", "Planned");
  const again = b.waitForResponse((r) => r.url() === `${API_URL}/api/events/${EV}/approve`);
  await b.getByRole("button", { name: "Approve plan" }).click();
  expect((await again).status()).toBe(409);
  await expect(b.getByText(`Event ${EV} is already approved by ${SERVER_NAME}.`).first()).toBeVisible();
  // The error refreshes the stale tab; the server holds one approval.
  await expect(b.getByTestId("event-detail")).toHaveAttribute("data-status", "Approved");
  await expect(b.getByTestId("decision-log").getByText("Plan approved.", { exact: true })).toHaveCount(1);

  await a.getByRole("button", { name: "Modify plan" }).click();
  await a.getByLabel("Community battery energy kept for this window (kWh)").fill("30");
  const modified = a.waitForResponse((r) => r.url() === `${API_URL}/api/events/${EV}/modify`);
  await a.getByRole("button", { name: "Save modified plan" }).click();
  expect((await modified).status()).toBe(200);
  await expect(a.getByTestId("event-detail")).toHaveAttribute("data-status", "Modified, awaiting approval");
  await expect(a.getByTestId("decision-log")).toContainText("battery reserve set to 30 kWh");
  await expect(a.getByRole("button", { name: "Approve plan" })).toBeEnabled();
});

test("the operator app uploads consent audio, syncs one enrolment and says synced only after the server acknowledged it", async ({ page }) => {
  await useApi(page, "#/operator");
  await expect(page.getByRole("heading", { level: 1, name: "Local operator app" })).toBeVisible({ timeout: 20_000 });
  const badge = page.getByTestId("sync-badge");
  await expect(badge).toHaveAttribute("data-queued", "0");

  // Hold the sync request until the test lets it through, to see the badge before the server answers.
  let release!: () => void;
  const held = new Promise<void>((r) => { release = r; });
  let syncRequest: Request | undefined;
  await page.route(`${API_URL}/api/operator/sync`, async (route: Route) => {
    syncRequest = route.request();
    await held;
    await route.continue();
  });
  const media = page.waitForResponse((r) => r.url() === `${API_URL}/api/operator/media` && r.request().method() === "POST");

  await page.getByRole("button", { name: "नामांकन" }).click();
  await page.locator("#op-consent").check();
  await page.locator("#op-consent-audio").setInputFiles({ name: "consent.webm", mimeType: "audio/webm", buffer: Buffer.from("e2e consent recording") });
  await expect(page.getByTestId("op-consent-audio-attached")).toContainText("consent.webm");
  await page.locator("#op-meter").fill("4291 0063 77");
  await page.getByRole("button", { name: "घर का नामांकन करें" }).click();

  const mediaRes = await media;
  expect(mediaRes.status()).toBe(200);
  expect(mediaRes.request().headers()["content-type"]).toBe("audio/webm");
  const { media_id } = await mediaRes.json() as { media_id: string };
  expect(media_id).toMatch(/^[0-9a-f]{64}$/);

  // The upload is in flight but not acknowledged: the item is still queued, nothing is "synced".
  await expect.poll(() => syncRequest !== undefined, { timeout: 20_000 }).toBe(true);
  await expect(badge).toHaveAttribute("data-state", "syncing");
  await expect(badge).toHaveAttribute("data-queued", "1");
  await expect(badge).toHaveAttribute("data-sent", "0");
  const items = syncRequest!.postDataJSON() as { id: string; kind: string; payload: Record<string, any> }[];
  expect(items).toHaveLength(1);
  expect(items[0].kind).toBe("enrol");
  expect(items[0].payload.meter).toBe("4291006377");
  expect(items[0].payload.consent_audio).toMatchObject({ media_id, type: "audio/webm", name: "consent.webm" });
  expect(syncRequest!.headers()["authorization"]).toBe(`Bearer ${TOKEN}`);

  const ack = page.waitForResponse((r) => r.url() === `${API_URL}/api/operator/sync`);
  release();
  const ackRes = await ack;
  expect(ackRes.status()).toBe(200);
  expect((await ackRes.json()).accepted).toEqual([items[0].id]);
  await expect(badge).toHaveAttribute("data-state", "synced");
  await expect(badge).toHaveAttribute("data-queued", "0");
  await expect(badge).toHaveAttribute("data-sent", "1");
});
