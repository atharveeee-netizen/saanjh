import AxeBuilder from "@axe-core/playwright";
import { expect, Page, test } from "@playwright/test";

import fs from "node:fs";
import path from "node:path";
import { clockRange } from "../src/i18n";

// Everything about the featured event is read from the synced data bundle, so the tests
// survive a regenerated export (run `python scripts/sync_ui_data.py` first).
type Ev = { id: string; date: string; start: string; end: string; start_block?: number; end_block?: number; duration_min: number };
const DATA = path.resolve(process.cwd(), "public/data/dt_DT-0423");
const DAYS = JSON.parse(fs.readFileSync(`${DATA}/days.json`, "utf8")) as { date: string; featured: boolean; events: string[]; featured_event?: string | null }[];
const EVENTS = ((raw) => (Array.isArray(raw) ? raw : raw.events))(JSON.parse(fs.readFileSync(`${DATA}/events.json`, "utf8"))) as Ev[];
const FEATURED_DAY = DAYS.find((d) => d.featured)!;
const toBlock = (hhmm: string) => (hhmm === "24:00" ? 96 : Number(hhmm.slice(0, 2)) * 4 + Number(hhmm.slice(3)) / 15);
// The event the UI opens by default: the first event on the featured day starting at or after 17:00
// (same rule as the replay clock's default block and pickEvent()).
const DAY_EVENTS = EVENTS.filter((e) => e.date === FEATURED_DAY.date);
const EVO = (FEATURED_DAY.featured_event ? DAY_EVENTS.find((e) => e.id === FEATURED_DAY.featured_event) : undefined)
  ?? DAY_EVENTS.find((e) => (e.start_block ?? toBlock(e.start)) >= 68) ?? DAY_EVENTS[0];
const EV = EVO.id;
const hhmm = (b: number) => (b >= 96 ? "24:00" : `${String(Math.floor(b / 4)).padStart(2, "0")}:${String((b % 4) * 15).padStart(2, "0")}`);
const START_B = EVO.start_block ?? toBlock(EVO.start);
const END_B = EVO.end_block ?? START_B + EVO.duration_min / 15;
const WINDOW = `${hhmm(START_B)}-${hhmm(Math.min(END_B, 96))}`;
const X_FROM = hhmm(Math.max(0, START_B - 8));
// Replay clock: one hour before the event, but never inside an earlier event that day (same rule as replay.tsx).
const PRIOR_END = Math.max(0, ...DAY_EVENTS.filter((e) => e.id !== EV && (e.start_block ?? toBlock(e.start)) < START_B)
  .map((e) => e.end_block ?? (e.start_block ?? toBlock(e.start)) + e.duration_min / 15));
const DEFAULT_B = Math.max(0, START_B - 4, PRIOR_END);
const DAY_LABEL = new Date(`${FEATURED_DAY.date}T00:00:00Z`).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
const END_LABEL = END_B >= 96 ? "24:00" : hhmm(END_B);
// A past event (earlier date) and, if any, an earlier event on the featured day.
const PAST = [...EVENTS].filter((e) => e.date < FEATURED_DAY.date).pop()!.id;
const SAME_DAY_EARLIER = EVENTS.find((e) => e.date === FEATURED_DAY.date && (e.start_block ?? toBlock(e.start)) < START_B)?.id;
const SAVED_KEYS = ["saanjh.actions.v1", "saanjh.operator", "saanjh.sldc.log.v1", "saanjh.household.demo.v1", "saanjh.dt"];
export const OPERATOR = "A. Verma, JE-0423";

/** Clear this browser's stored actions; with `operator`, also sign in under that name (approval needs one). */
async function fresh(page: Page, hash = "#/", operator?: string) {
  await page.goto(`/${hash}`);
  await page.evaluate(([keys, op]) => {
    (keys as string[]).forEach((k) => localStorage.removeItem(k));
    if (op) localStorage.setItem("saanjh.operator", op as string);
  }, [SAVED_KEYS, operator ?? ""] as const);
  await page.reload();
}

function trackErrors(page: Page) {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(`pageerror: ${e.message}`));
  page.on("console", (m) => { if (m.type() === "error") errors.push(`console: ${m.text()}`); });
  return errors;
}

test.describe("hash routing", () => {
  test("deep link, refresh, Back and URL updates", async ({ page }) => {
    await page.goto(`/#/events/${EV}`);
    await expect(page.getByRole("heading", { level: 1, name: EV })).toBeVisible({ timeout: 20_000 });
    await page.reload();
    await expect(page.getByRole("heading", { level: 1, name: EV })).toBeVisible({ timeout: 20_000 });

    await page.goto("/#/");
    await expect(page.getByText("Single-line diagram")).toBeVisible({ timeout: 20_000 });
    await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: /Events/ }).click();
    await expect(page).toHaveURL(/#\/events\?dt=DT-\d+$/);
    await page.getByRole("row", { name: new RegExp(EV) }).click();
    await expect(page).toHaveURL(new RegExp(`#/events/${EV}$`));
    await page.goBack();
    await expect(page).toHaveURL(/#\/events\?dt=DT-\d+$/);
    await expect(page.getByRole("heading", { level: 1, name: /Shortfall events/ })).toBeVisible();
    await page.goBack();
    await expect(page).toHaveURL(/#\/\?dt=DT-\d+$/);
    await expect(page.getByText("Single-line diagram")).toBeVisible();
  });

  test("legacy short hashes redirect, hashchange is honoured", async ({ page }) => {
    await page.goto("/#ussd");
    await expect(page).toHaveURL(/#\/household\/ussd$/);
    await expect(page.getByRole("heading", { level: 1, name: /USSD menu/ })).toBeVisible({ timeout: 20_000 });
    await page.evaluate(() => { window.location.hash = "#whatif"; });
    await expect(page).toHaveURL(/#\/what-if$/);
    await expect(page.getByRole("heading", { level: 1, name: /What-if/ })).toBeVisible();
    await page.evaluate(() => { window.location.hash = "#/reports"; });
    await expect(page.getByRole("heading", { level: 1, name: /Reports/ })).toBeVisible();
  });
});

test.describe("charts use the block offset", () => {
  test("event-detail tooltip at the left edge shows the event's own time window", async ({ page }) => {
    await page.goto(`/#/events/${EV}`);
    const fig = page.getByTestId("event-chart").locator("figure");
    await expect(fig).toHaveAttribute("data-windows", new RegExp(WINDOW), { timeout: 20_000 });
    await expect(fig).toHaveAttribute("data-x-from", X_FROM);
    const over = page.getByTestId("event-chart").locator(".u-over");
    await over.scrollIntoViewIfNeeded();
    const box = (await over.boundingBox())!;
    await page.mouse.move(box.x + 2, box.y + box.height / 2);
    const tip = page.getByTestId("event-chart").locator("[data-chart-tooltip] [data-time]");
    await expect(tip).toBeVisible();
    const time = (await tip.getAttribute("data-time"))!;
    expect(time).not.toBe("00:00");
    expect(time >= X_FROM && time <= "24:00").toBeTruthy();
  });

  test("zoomed Overview keeps the shortfall shading", async ({ page }) => {
    await page.goto("/#/");
    const host = page.getByTestId("overview-chart");
    const fig = host.locator("figure");
    await expect(fig).toHaveAttribute("data-windows", new RegExp(WINDOW), { timeout: 20_000 });
    const over = host.locator(".u-over");
    await over.scrollIntoViewIfNeeded();
    // A replay step only redraws the chart; it must not rebuild the uPlot instance.
    const builds = await host.locator("[data-chart-host]").getAttribute("data-builds");
    await page.getByRole("button", { name: "Forward 15 minutes" }).click();
    await expect(fig).toHaveAttribute("data-now", hhmm(DEFAULT_B + 1));
    expect(await host.locator("[data-chart-host]").getAttribute("data-builds")).toBe(builds);
    await over.scrollIntoViewIfNeeded();
    const box = (await over.boundingBox())!;
    await page.mouse.move(box.x + box.width * 0.7, box.y + box.height / 2);
    await page.mouse.down();
    await page.mouse.move(box.x + box.width * 0.85, box.y + box.height / 2, { steps: 8 });
    await page.mouse.move(box.x + box.width * 0.98, box.y + box.height / 2, { steps: 8 });
    await page.mouse.up();
    await expect(page.getByRole("button", { name: "Reset zoom" })).toBeVisible();
    const from = (await fig.getAttribute("data-x-from"))!;
    expect(from > "12:00").toBeTruthy();
    // The featured window's shading survives the zoom (earlier events may appear clipped to the zoom start).
    await expect(fig).toHaveAttribute("data-windows", new RegExp(`(^|,)${hhmm(START_B)}-`));
  });
});

test.describe("operator actions", () => {
  test("approve on Overview shows as approved (and disabled) on the event detail, with the operator's name", async ({ page }) => {
    await fresh(page, "#/settings");
    await page.getByLabel("Operator name / ID").fill("A. Verma, JE-0423");
    await page.getByRole("button", { name: "Save operator" }).click();
    await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: /Overview/ }).click();
    const panel = page.getByTestId("next-window");
    await expect(panel).toHaveAttribute("data-event-id", EV, { timeout: 20_000 });
    await panel.getByRole("button", { name: "Approve plan" }).click();
    await expect(panel.getByRole("button", { name: "Plan approved" })).toBeDisabled();
    await panel.getByRole("button", { name: "Open event" }).click();
    await expect(page.getByTestId("event-detail")).toHaveAttribute("data-status", "Approved");
    await expect(page.getByRole("button", { name: "Plan approved" })).toBeDisabled();
    await expect(page.getByTestId("decision-log")).toContainText("Plan approved by A. Verma, JE-0423");
    await expect(page.getByTestId("decision-log")).toContainText(`${DAY_LABEL}, ${hhmm(DEFAULT_B)} IST`);
  });

  test("modify: empty reserve disables Save; a modification is not an approval", async ({ page }) => {
    await fresh(page, `#/events/${EV}`, OPERATOR);
    const modify = page.getByRole("button", { name: "Modify plan" });
    await modify.click();
    const reserve = page.getByLabel("Community battery energy kept for this window (kWh)");
    await reserve.fill("");
    const save = page.getByRole("button", { name: "Save modified plan" });
    await expect(save).toBeDisabled();
    await reserve.fill("999");
    await expect(save).toBeDisabled();
    await reserve.fill("30");
    await expect(save).toBeEnabled();
    await save.click();
    await expect(page.getByRole("dialog")).toBeHidden();
    await expect(modify).toBeFocused();
    await expect(page.getByTestId("event-detail")).toHaveAttribute("data-status", "Modified, awaiting approval");
    await expect(page.getByRole("button", { name: "Approve plan" })).toBeEnabled();
    await expect(page.getByText("Community battery energy kept (modified)")).toBeVisible();
    await expect(page.getByText("30.0 kWh").first()).toBeVisible();
    // D7: the projection is the original plan's, and says so; no 300 W band (the ladder is 1000/750/500).
    await expect(page.getByTestId("mv-not-recalculated")).toBeVisible();
    await modify.click();
    await expect(page.getByRole("radio", { name: "300 W" })).toHaveCount(0);
    await expect(page.getByRole("radio", { name: "500 W" })).toBeVisible();
    // F6: one Escape closes the dialog (no tooltip on the auto-focused Close button to swallow it).
    await page.keyboard.press("Escape");
    await expect(page.getByRole("dialog")).toBeHidden();
    await page.getByRole("button", { name: "Approve plan" }).click();
    await expect(page.getByTestId("event-detail")).toHaveAttribute("data-status", "Approved");
  });

  test("bulk approve across transformers", async ({ page }) => {
    await fresh(page, "#/fleet", OPERATOR);
    await page.getByLabel("Select DT-0423 for bulk approval").check();
    await page.getByLabel("Select DT-0187 for bulk approval").check();
    await page.getByRole("button", { name: /Approve pending plans \(2 DTs\)/ }).click();
    const list = page.getByTestId("bulk-pending");
    await expect(list).toContainText("DT-0423");
    // D8: per-DT impact (band, banded, off) before approving.
    await expect(page.getByTestId("bulk-DT-0423")).toContainText(/Lowest band (\d[\d,]* W|not needed)/);
    await expect(page.getByTestId("bulk-DT-0423")).toContainText(/homes banded/);
    await expect(page.getByTestId("bulk-DT-0423")).toContainText(/homes off/);
    const confirm = page.getByRole("button", { name: /^Approve \d+ plans$/ });
    await expect(confirm).toBeEnabled();
    const n = Number((await confirm.textContent())!.match(/\d+/)![0]);
    expect(n).toBeGreaterThan(0);
    await confirm.click();
    await expect(page.getByText(`${n} plans approved`, { exact: true })).toBeVisible();
    await page.goto(`/#/events/${EV}`);
    await expect(page.getByTestId("event-detail")).toHaveAttribute("data-status", "Approved");
  });
});

test("events list status agrees with event detail", async ({ page }) => {
  await fresh(page, "#/events");
  const ids = [...(SAME_DAY_EARLIER ? [SAME_DAY_EARLIER] : []), EV, PAST];
  const list: Record<string, string> = {};
  for (const id of ids) {
    const cell = page.getByTestId(`status-${id}`);
    await expect(cell).toBeVisible({ timeout: 20_000 });
    list[id] = (await cell.textContent())!.trim();
  }
  expect(list[PAST]).toBe("Verified");
  expect(list[EV]).toBe("Planned");
  for (const id of ids) {
    await page.goto(`/#/events/${id}`);
    await expect(page.getByTestId("event-detail")).toHaveAttribute("data-status", list[id], { timeout: 20_000 });
  }
});

test("an event ending at midnight is still the next shortfall at 23:30", async ({ page }) => {
  // Older bundles write midnight as "00:00" and carry no end_block: the UI must not treat it as over.
  await page.route("**/data/dt_DT-0423/events.json", async (route) => {
    const res = await route.fetch();
    const events = (await res.json()) as { id: string; end: string; duration_min: number; end_block?: number }[];
    for (const e of events) if (e.id === EV) { e.end = "00:00"; e.duration_min = (96 - START_B) * 15; delete e.end_block; }
    await route.fulfill({ response: res, json: events });
  });
  await page.goto("/#/");
  const panel = page.getByTestId("next-window");
  await expect(panel).toHaveAttribute("data-event-id", EV, { timeout: 20_000 });
  await page.locator("#replay-slider").fill("94");
  await expect(page.getByTestId("replay-time")).toHaveText("23:30 IST");
  await expect(panel).toHaveAttribute("data-event-id", EV);
  await expect(panel).toContainText(`${hhmm(START_B)}–24:00 IST`);
  await expect(page.getByText("No shortfall expected for the rest of this day")).toHaveCount(0);
});

test("language switch to Marathi changes the household text", async ({ page }) => {
  await page.goto("/#/household/messages");
  const chat = page.getByTestId("chat");
  await expect(chat).toContainText("बिजली कटौती", { timeout: 20_000 });
  await page.getByRole("radio", { name: "मराठी" }).click();
  await expect(chat).toHaveAttribute("lang", "mr");
  await expect(chat).toContainText("भारनियमन");
  await expect(chat).toContainText("चालतील");
  await expect(page.getByTestId("sms-dayahead")).toContainText("STOP");
  await expect(page.getByTestId("sms-dayahead")).toHaveAttribute("data-parts", /^[12]$/); // the no-inverter full-cut warning may need a second UCS-2 part
});

test("SLDC instruction: per-DT cuts add up to the requested MW", async ({ page }) => {
  // The SAANJH DTs on DT-0423's feeder, from the bundle; request 25% of their combined forecast at 20:00.
  const dts = JSON.parse(fs.readFileSync(path.resolve(process.cwd(), "public/data/dts.json"), "utf8")) as { id: string; feeder_11kv: string }[];
  const fleet = JSON.parse(fs.readFileSync(path.resolve(process.cwd(), "public/data/fleet.json"), "utf8")) as { rows: { dt_id: string; drillable: boolean; forecast_p50: number[]; feeder_11kv?: string }[] };
  const feeder = dts.find((d) => d.id === "DT-0423")!.feeder_11kv;
  const onFeeder = fleet.rows.filter((r) => r.drillable && (r.feeder_11kv ?? dts.find((d) => d.id === r.dt_id)?.feeder_11kv) === feeder);
  const kw = Math.floor(onFeeder.reduce((s, r) => s + r.forecast_p50[20], 0) * 0.25);
  await fresh(page, "#/fleet");
  await page.getByLabel("From (IST)").fill("20:00");
  await page.getByLabel("To (IST)").fill("21:00");
  await page.getByLabel("Reduce by (MW)").fill(String(kw / 1000));
  const res = page.getByTestId("sldc-result");
  await expect(res).toHaveAttribute("data-requested-kw", kw.toFixed(3), { timeout: 20_000 });
  await expect(res).toHaveAttribute("data-total-cut-kw", kw.toFixed(3));
  const cuts = await res.locator("[data-cut-kw]").evaluateAll((els) => els.map((e) => Number(e.getAttribute("data-cut-kw"))));
  expect(cuts.length).toBe(onFeeder.length);
  expect(Math.abs(cuts.reduce((a, b) => a + b, 0) - kw)).toBeLessThan(0.01);
  await page.getByText("Whole feeder open").click();
  await expect(page.getByText(/community batteries are locked out/)).toBeVisible();
  // The summary no longer reads "N kW of M kW requested" when the feeder is open.
  await expect(page.getByTestId("sldc-summary")).toContainText("Feeder open: all of");
});

test.describe("accessibility (axe)", () => {
  const ROUTES = ["#/", "#/events", `#/events/${EV}`, "#/what-if", "#/reports", "#/fleet", "#/household/ussd", "#/operator", "#/household/status", "#/household/messages"];
  for (const r of ROUTES) {
    test(`no critical or serious violations on ${r}`, async ({ page }) => {
      await page.goto(`/${r}`);
      await expect(page.locator("#main")).toBeVisible({ timeout: 20_000 });
      await expect(page.locator("[aria-busy=true]")).toHaveCount(0, { timeout: 20_000 });
      await page.waitForTimeout(500);
      const results = await new AxeBuilder({ page }).analyze();
      const bad = results.violations.filter((v) => v.impact === "critical" || v.impact === "serious")
        .map((v) => `${v.id}: ${v.help} (${v.nodes.map((n) => n.target.join(" ")).slice(0, 3).join(", ")})`);
      expect(bad).toEqual([]);
    });
  }
});

test.describe("no console errors", () => {
  const ROUTES = ["#/", "#/events", `#/events/${EV}`, "#/forecast", "#/households", "#/reports", "#/fleet", "#/portfolio", "#/what-if",
    "#/settings", "#/design", "#/design/service-blueprint", "#/operator", "#/household/messages", "#/household/status", "#/household/ussd"];
  for (const width of [1440, 360]) {
    test(`all routes at ${width} px`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 });
      const errors = trackErrors(page);
      for (const r of ROUTES) {
        await page.goto(`/${r}`);
        await expect(page.locator("#main, h1").first()).toBeVisible({ timeout: 20_000 });
        await expect(page.locator("[aria-busy=true]")).toHaveCount(0, { timeout: 20_000 });
      }
      await page.waitForTimeout(300);
      expect(errors).toEqual([]);
    });
  }
});

test.describe("offline operator app", () => {
  test.use({ serviceWorkers: "allow" });
  test("works offline after the first load and keeps queued enrolments across reloads", async ({ page, context }) => {
    await page.goto("/#/operator");
    await expect(page.getByRole("heading", { level: 1, name: "Local operator app" })).toBeVisible({ timeout: 20_000 });
    await page.evaluate(async () => { await navigator.serviceWorker.ready; });
    await page.reload();
    await expect.poll(() => page.evaluate(() => !!navigator.serviceWorker.controller), { timeout: 20_000 }).toBe(true);

    const missed: string[] = [];
    page.on("response", (r) => { if (r.status() >= 500 && /\.(woff2|js|css)$/.test(new URL(r.url()).pathname)) missed.push(r.url()); });
    await context.setOffline(true);
    await page.reload();
    await expect(page.getByRole("heading", { level: 1, name: "Local operator app" })).toBeVisible({ timeout: 20_000 });
    // 12-hour local time, period word once (Hindi is the operator app's default language).
    await expect(page.getByTestId("op-next-window")).toHaveAttribute("data-start", EVO.start);
    await expect(page.getByTestId("op-next-window")).toHaveAttribute("data-end", END_LABEL);
    await expect(page.getByTestId("op-next-window")).toHaveText(clockRange(EVO.start, END_LABEL, "hi", true));
    // Fonts and scripts come from the precache even though they are CORS requests (Vary: Origin).
    expect(missed).toEqual([]);
    const badge = page.getByTestId("sync-badge");
    await expect(badge).toHaveAttribute("data-state", "offline");

    await page.getByRole("button", { name: "नामांकन" }).click();
    await page.locator("#op-consent").check();
    await page.locator("#op-meter").fill("4291 0063 77");
    await page.getByRole("button", { name: "घर का नामांकन करें" }).click();
    await expect(badge).toHaveAttribute("data-queued", "1");
    await expect(badge).not.toContainText("सब भेज दिया गया");

    await page.reload();
    await expect(page.getByTestId("sync-badge")).toHaveAttribute("data-queued", "1", { timeout: 20_000 });
    await expect(page.getByTestId("sync-badge")).toHaveAttribute("data-state", "offline");
    await page.getByRole("button", { name: "भुगतान" }).click();
    await expect(page.getByTestId("payouts")).toContainText("₹");

    await context.setOffline(false);
    // Bundled-data demo: no server, so the item moves to the phone's sent log, labelled as such (never "synced").
    await expect(page.getByTestId("sync-badge")).toHaveAttribute("data-state", "sent-local", { timeout: 20_000 });
    await expect(page.getByTestId("sync-badge")).toHaveAttribute("data-queued", "0");
    await expect(page.getByTestId("sync-badge")).toHaveAttribute("data-sent", "1");
    await expect(page.getByTestId("sync-badge")).toContainText("डेमो");
  });
});

test("tab rows never widen the page on a narrow phone (Reports at 320 px after a desktop load)", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.goto("/#/reports");
  await expect(page.getByRole("tablist").first()).toBeVisible({ timeout: 20_000 });
  await page.setViewportSize({ width: 320, height: 700 });
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true);
});
