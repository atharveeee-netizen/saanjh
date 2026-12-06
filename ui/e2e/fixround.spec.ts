import { expect, Page, test } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

// Fix-round checks (D1, D2, D3, D5, D6, F1, F2, H1, J1, J3). Event IDs and expectations come from the
// synced data bundle (run `python scripts/sync_ui_data.py` first), never hard-coded.
type Ev = {
  id: string; date: string; start: string; end: string; start_block?: number; end_block?: number; duration_min: number; status: string;
  plan: { homes_shed_max: number; homes_tripped_max?: number };
};
const PUB = path.resolve(process.cwd(), "public/data");
const read = (p: string) => JSON.parse(fs.readFileSync(`${PUB}/${p}`, "utf8"));
const events = (dt: string) => ((raw) => (Array.isArray(raw) ? raw : raw.events))(read(`dt_${dt}/events.json`)) as Ev[];
const DAYS = read("dt_DT-0423/days.json") as { date: string; featured: boolean }[];
const FEATURED = DAYS.find((d) => d.featured)!.date;
const EVENTS = events("DT-0423");
const toBlock = (hhmm: string) => (hhmm === "24:00" ? 96 : Number(hhmm.slice(0, 2)) * 4 + Number(hhmm.slice(3)) / 15);
const startB = (e: Ev) => e.start_block ?? toBlock(e.start);
const endB = (e: Ev) => e.end_block ?? startB(e) + e.duration_min / 15;
const DAY_EVENTS = EVENTS.filter((e) => e.date === FEATURED);
const FEATURED_ID = (JSON.parse(fs.readFileSync(path.resolve(process.cwd(), "public/data/dt_DT-0423/days.json"), "utf8")) as { date: string; featured_event?: string | null }[])
  .find((d) => d.date === FEATURED)?.featured_event;
const EVO = (FEATURED_ID ? DAY_EVENTS.find((e) => e.id === FEATURED_ID) : undefined) ?? DAY_EVENTS.find((e) => startB(e) >= 68) ?? DAY_EVENTS[0];
const EV = EVO.id;
const PAST = [...EVENTS].filter((e) => e.date < FEATURED).pop()!.id;
const hhmm = (b: number) => `${String(Math.floor((b % 96) / 4)).padStart(2, "0")}:${String((b % 4) * 15).padStart(2, "0")}`;
const OPERATOR = "A. Verma, JE-0423";
const KEYS = ["saanjh.actions.v1", "saanjh.operator", "saanjh.sldc.log.v1", "saanjh.household.demo.v1", "saanjh.dt"];

async function fresh(page: Page, hash: string, operator?: string) {
  await page.goto(`/${hash}`);
  await page.evaluate(([keys, op]) => {
    (keys as string[]).forEach((k) => localStorage.removeItem(k));
    if (op) localStorage.setItem("saanjh.operator", op as string);
  }, [KEYS, operator ?? ""] as const);
  await page.reload();
}

test.describe("D2: approval needs a named operator", () => {
  test("approve is blocked until a name is set, with a link to Settings", async ({ page }) => {
    await fresh(page, `#/events/${EV}`);
    await expect(page.getByTestId("event-detail")).toHaveAttribute("data-status", "Planned", { timeout: 20_000 });
    await expect(page.getByRole("button", { name: "Approve plan" })).toBeDisabled();
    const gate = page.getByTestId("name-gate");
    await expect(gate).toBeVisible();
    await gate.getByRole("link", { name: /set your operator name in Settings/ }).click();
    await expect(page).toHaveURL(/#\/settings$/);
    await page.getByLabel("Operator name / ID").fill(OPERATOR);
    await page.getByRole("button", { name: "Save operator" }).click();
    await page.goto(`/#/events/${EV}`);
    await expect(page.getByTestId("name-gate")).toHaveCount(0);
    await expect(page.getByRole("button", { name: "Approve plan" })).toBeEnabled();
    // Overview next-window panel is gated the same way.
    await page.evaluate(() => localStorage.removeItem("saanjh.operator"));
    await page.goto("/#/");
    await page.reload();
    await expect(page.getByTestId("next-window").getByRole("button", { name: "Approve plan" })).toBeDisabled({ timeout: 20_000 });
  });

  test("a past event that ran without an approval says so", async ({ page }) => {
    await fresh(page, `#/events/${PAST}`);
    await expect(page.getByTestId("event-detail")).toHaveAttribute("data-status", "Verified", { timeout: 20_000 });
    await expect(page.getByTestId("auto-run")).toHaveText("Ran automatically (no operator approval recorded).");
    await page.goto("/#/events");
    await expect(page.getByTestId(`auto-${PAST}`)).toBeVisible({ timeout: 20_000 });
  });
});

test.describe("F2: operator actions across tabs", () => {
  test("an approval in one tab shows in another; a second approval says who approved it", async ({ context }) => {
    const a = await context.newPage();
    await fresh(a, `#/events/${EV}`, OPERATOR);
    const b = await context.newPage();
    const c = await context.newPage();
    // Tab B never hears the storage event (as a tab that was asleep would), so it still offers Approve.
    await b.addInitScript(() => {
      const add = window.addEventListener.bind(window);
      window.addEventListener = ((type: string, ...rest: unknown[]) => (type === "storage" ? undefined : (add as (...a: unknown[]) => void)(type, ...rest))) as typeof window.addEventListener;
    });
    await b.goto(`/#/events/${EV}`);
    await c.goto(`/#/events/${EV}`);
    for (const p of [a, b, c]) await expect(p.getByTestId("event-detail")).toHaveAttribute("data-status", "Planned", { timeout: 20_000 });

    await a.getByRole("button", { name: "Approve plan" }).click();
    await expect(a.getByTestId("event-detail")).toHaveAttribute("data-status", "Approved");
    // Tab C follows through the storage event, without a reload.
    await expect(c.getByTestId("event-detail")).toHaveAttribute("data-status", "Approved");
    await expect(c.getByRole("button", { name: "Plan approved" })).toBeDisabled();

    await expect(b.getByTestId("event-detail")).toHaveAttribute("data-status", "Planned");
    await b.getByRole("button", { name: "Approve plan" }).click();
    await expect(b.getByText(new RegExp(`Already approved by ${OPERATOR.replace(/[.,]/g, "\\$&")} at .+ IST`)).first()).toBeVisible();
    await expect(b.getByTestId("event-detail")).toHaveAttribute("data-status", "Approved");
    // Read-modify-write: one approval in the log, not two.
    await expect(b.getByTestId("decision-log").getByText(/Plan approved by/)).toHaveCount(1);
  });
});

test.describe("D1/J7: SLDC intake into plans", () => {
  test("caps go only to gateway DTs on the feeder, warn below the floor, and land on the pending plan", async ({ page }) => {
    await fresh(page, "#/fleet", OPERATOR);
    const from = hhmm(startB(EVO)), to = hhmm(Math.min(endB(EVO), startB(EVO) + 4));
    await page.getByLabel("Instruction reference").fill("ALDC/LKO/TEST/01");
    await page.getByLabel("From (IST)").fill(from);
    await page.getByLabel("To (IST)").fill(to);
    // DTs without a gateway are not offered caps.
    await expect(page.getByTestId("sldc-result")).not.toContainText("DT-0431", { timeout: 20_000 });
    // A cut close to the whole load: below the essential floor → disconnection warning with a count.
    // The cut that pushes a cap below the essential floor depends on the data, so sweep for it.
    const res = page.getByTestId("sldc-result");
    let found = false;
    for (let kw = 5; kw <= 500 && !found; kw += 2.5) {
      await page.getByLabel("Reduce by (MW)").fill((kw / 1000).toFixed(4));
      found = (await page.getByTestId("sldc-floor-warning").count()) > 0;
    }
    expect(found, "some cut below the combined peak must trigger the essential-floor warning").toBe(true);
    await expect(page.getByTestId("sldc-floor-warning")).toContainText(/Cap below essential floor → disconnections/);
    expect(Number(await res.getAttribute("data-homes-off"))).toBeGreaterThan(0);
    // Below the floor, Apply needs the explicit acknowledgement.
    const applyBtn = page.getByRole("button", { name: "Apply caps to pending plans" });
    await expect(applyBtn).toBeDisabled();
    await expect(page.getByTestId("sldc-ack")).toContainText(/I accept about \d+ homes off at DT-/);
    await page.getByTestId("sldc-ack").getByRole("checkbox").click();
    await expect(applyBtn).toBeEnabled();
    // A modest cut holds without disconnections, and is applied to the pending plan.
    await page.getByLabel("Reduce by (MW)").fill("0.01");
    await expect(page.getByTestId("sldc-floor-warning")).toHaveCount(0);
    await expect(res).toHaveAttribute("data-homes-off", "0");
    await expect(page.getByTestId("sldc-ack")).toHaveCount(0);
    await page.getByRole("button", { name: "Apply caps to pending plans" }).click();
    await expect(page.getByTestId("sldc-log")).toContainText("ALDC/LKO/TEST/01");
    await expect(page.getByTestId("sldc-log")).toContainText(EV);
    await page.goto(`/#/events/${EV}`);
    await expect(page.getByTestId("event-detail")).toHaveAttribute("data-status", "Modified, awaiting approval", { timeout: 20_000 });
    await expect(page.getByTestId("plan-dt-cap")).toContainText("kW");
    await expect(page.getByTestId("decision-log")).toContainText("ALDC/LKO/TEST/01");
  });
});

test.describe("D5: shareable event links", () => {
  const EV187 = events("DT-0187")[0].id;
  test("the event ID or ?dt= picks the transformer; Copy link includes it", async ({ page }) => {
    await fresh(page, "#/");
    await page.goto(`/#/events/${EV187}`);
    await expect(page.getByTestId("event-detail")).toHaveAttribute("data-dt", "DT-0187", { timeout: 20_000 });
    await expect(page.getByRole("heading", { level: 1, name: EV187 })).toBeVisible();
    await page.getByRole("button", { name: "Copy link" }).click();
    await expect(page.getByText(new RegExp(`#/events/${EV187}\\?dt=DT-0187`)).first()).toBeVisible();
    await page.goto(`/#/events/${EV}?dt=DT-0423`);
    await expect(page.getByTestId("event-detail")).toHaveAttribute("data-dt", "DT-0423", { timeout: 20_000 });
    await expect(page.getByRole("heading", { level: 1, name: EV })).toBeVisible();
  });
});

test.describe("D3/F4: disconnections and the household list", () => {
  const files = new Set(fs.readdirSync(`${PUB}/dt_DT-0423/event_households`).map((f) => f.replace(/\.json$/, "")));
  const withTrips = EVENTS.filter((e) => files.has(e.id)).map((e) => ({ e, homes: read(`dt_DT-0423/event_households/${e.id}.json`) as { state: string; minutes_banded: number; minutes_shed: number; minutes_tripped: number }[] }))
    .find((x) => x.homes.some((h) => h.state === "tripped" || h.minutes_tripped > 0));
  const missing = EVENTS.find((e) => !files.has(e.id));

  test("meter trips count as disconnections; the title counts affected homes only", async ({ page }) => {
    test.skip(!withTrips, "no exported event with meter trips in this bundle");
    const { e, homes } = withTrips!;
    const tripped = e.plan.homes_tripped_max ?? homes.filter((h) => h.state === "tripped" || h.minutes_tripped > 0).length;
    const affected = homes.filter((h) => h.state !== "normal" || h.minutes_banded > 0 || h.minutes_shed > 0 || h.minutes_tripped > 0).length;
    await page.goto(`/#/events/${e.id}`);
    await expect(page.getByTestId("plan-disconnections")).toHaveAttribute("data-count", String(e.plan.homes_shed_max + tripped), { timeout: 20_000 });
    await expect(page.getByText(`Households affected (${affected})`)).toBeVisible();
  });

  test("an event without a per-home list says so", async ({ page }) => {
    // Current exports have a list for every event, so simulate an older bundle: flag one event as not
    // exported and make its file 404. The panel must say so instead of disappearing.
    const target = missing ?? EVO;
    await page.route("**/data/dt_DT-0423/events.json", async (route) => {
      const res = await route.fetch();
      const raw = await res.json();
      const list = (Array.isArray(raw) ? raw : raw.events) as Record<string, unknown>[];
      for (const ev of list) if (ev.id === target.id) { ev.households_exported = false; delete ev.households; }
      await route.fulfill({ response: res, json: raw });
    });
    await page.route(`**/event_households/${target.id}.json`, (route) => route.fulfill({ status: 404, body: "" }));
    await page.goto(`/#/events/${target.id}`);
    await expect(page.getByTestId("households-not-exported")).toContainText("Household list not exported for this event", { timeout: 20_000 });
  });
});

test("D6: DT alarms state the kVA basis and the assumptions", async ({ page }) => {
  await page.goto("/#/");
  const alarms = page.getByTestId("alarms");
  await expect(alarms).toBeVisible({ timeout: 20_000 });
  await expect(alarms).toContainText(/rated kVA/);
  await expect(alarms).toContainText(/power factor of 0\.\d+/);
  await expect(alarms).toContainText(/Imbalance above 15%/);
});

test("J1/J3: policy text and basis labels", async ({ page }) => {
  await page.goto("/#/portfolio");
  const policy = page.getByTestId("dfpo-policy");
  await expect(policy).toContainText("April 2026", { timeout: 20_000 });
  await expect(policy).toContainText("0.25%");
  await expect(policy).toContainText("2% in FY 2029-30");
  await expect(policy).toContainText(/Karnataka.*March 2026/);
  await expect(policy).not.toContainText("1.5%");
  await expect(policy).not.toContainText("Oct 2025");
  await expect(page.locator("[data-basis]").first()).toBeVisible();
  await page.goto("/#/reports");
  await expect(page.locator("[data-basis=seed0_replay]").first()).toBeVisible({ timeout: 20_000 });
  await expect(page.locator("[data-basis^=mean_]").first()).toBeVisible();
});

test.describe("H1: one opt-out state across USSD, status page and SMS", () => {
  test("a no-inverter home leaves the band by USSD, sees it everywhere, and rejoins with START", async ({ page }) => {
    await fresh(page, "#/household/ussd");
    await page.getByRole("radio", { name: "Without inverter" }).click();
    const screen = page.getByTestId("ussd-screen");
    await expect(screen).toContainText("सीमा बदलें", { timeout: 20_000 });
    await screen.getByRole("button", { name: /सीमा बदलें/ }).click();
    await screen.getByRole("button", { name: /सीमा छोड़ें \(STOP\)/ }).click();
    // The consequence is shown before confirming.
    await expect(page.getByTestId("ussd-body")).toContainText("पूरी कट सकती है");
    while (await screen.getByRole("button", { name: "1 आगे" }).count()) await screen.getByRole("button", { name: "1 आगे" }).click();
    await screen.getByRole("button", { name: "1 पक्का करें" }).click();
    await screen.getByRole("button", { name: "0 मुख्य मेनू" }).click();
    await expect(page.getByTestId("ussd-menu")).toContainText("फिर जुड़ें (START)");
    // Shortfall screen no longer promises the band.
    await screen.getByRole("button", { name: /अगली कटौती/ }).click();
    await expect(screen).not.toContainText("W तक बिजली रहेगी");

    await page.goto("/#/household/status");
    await expect(page.getByTestId("trip-box")).toContainText("आप ज़रूरी-बिजली सीमा से बाहर हैं", { timeout: 20_000 });
    await page.goto("/#/household/messages");
    await expect(page.getByTestId("msgs-opted-out")).toBeVisible({ timeout: 20_000 });
    // The day-ahead SMS for a no-inverter home warns that STOP means full cuts, and shows its part count.
    await expect(page.getByTestId("sms-dayahead")).toContainText("पूरी कट सकती है");
    await expect(page.getByTestId("sms-dayahead")).toHaveAttribute("data-parts", /^[12]$/);

    await page.goto("/#/household/ussd");
    await page.getByTestId("ussd-screen").getByRole("button", { name: /फिर जुड़ें \(START\)/ }).click({ timeout: 20_000 });
    await page.getByTestId("ussd-screen").getByRole("button", { name: "1 पक्का करें" }).click();
    await page.goto("/#/household/status");
    await expect(page.getByTestId("trip-box")).not.toContainText("सीमा से बाहर", { timeout: 20_000 });
  });

  test("the consent script warns no-inverter homes before STOP; USSD footer states both limits", async ({ page }) => {
    await page.goto("/#/operator");
    await page.getByRole("button", { name: "नामांकन" }).click({ timeout: 20_000 });
    await expect(page.getByTestId("consent-script")).toContainText("इन्वर्टर नहीं है");
    await page.goto("/#/household/ussd");
    await expect(page.getByTestId("ussd-footer")).toContainText("80", { timeout: 20_000 });
    await expect(page.getByTestId("ussd-footer")).toContainText("70");
  });
});

test.describe("F1: service worker picks up a deploy", () => {
  test.use({ serviceWorkers: "allow" });
  test.describe.configure({ mode: "serial" });
  const dist = path.resolve(process.cwd(), "dist");
  const swPath = `${dist}/sw.js`, dtsPath = `${dist}/data/dts.json`;

  test("new data after reload, then 'New version available' activates the new worker", async ({ page }) => {
    const sw0 = fs.readFileSync(swPath, "utf8"), dts0 = fs.readFileSync(dtsPath, "utf8");
    const v0 = /const VERSION = "([^"]+)";/.exec(sw0)![1];
    try {
      await page.goto("/#/");
      await page.evaluate(async () => { await navigator.serviceWorker.ready; });
      await page.reload();
      await expect.poll(() => page.evaluate(() => !!navigator.serviceWorker.controller), { timeout: 20_000 }).toBe(true);
      const name0 = (JSON.parse(dts0) as { name: string }[])[0].name;
      await expect(page.getByRole("heading", { level: 1, name: name0 })).toBeVisible({ timeout: 20_000 });

      // "Deploy": new data and a new build (new worker version).
      const dts = JSON.parse(dts0) as { name: string }[];
      dts[0].name = `${name0} (redeployed)`;
      fs.writeFileSync(dtsPath, JSON.stringify(dts));
      fs.writeFileSync(swPath, sw0.replace(`const VERSION = "${v0}";`, `const VERSION = "${v0}-next";`));

      await page.reload();
      // Data is network-first: the reload shows the new data even before the new worker takes over.
      await expect(page.getByRole("heading", { level: 1, name: `${name0} (redeployed)` })).toBeVisible({ timeout: 20_000 });
      const banner = page.getByTestId("sw-update");
      await expect(banner).toContainText("New version available", { timeout: 30_000 });
      await banner.getByRole("button", { name: "Reload" }).click();
      // The page reloads itself once the new worker takes over, so tolerate a navigation mid-poll.
      await expect.poll(() => page.evaluate(async () => (await caches.keys()).filter((k) => k.startsWith("saanjh-precache-"))).catch(() => []), { timeout: 30_000 })
        .toEqual([`saanjh-precache-${v0}-next`]);
      await expect(page.getByRole("heading", { level: 1, name: `${name0} (redeployed)` })).toBeVisible({ timeout: 20_000 });
      await expect(page.getByTestId("sw-update")).toHaveCount(0);
    } finally {
      fs.writeFileSync(swPath, sw0);
      fs.writeFileSync(dtsPath, dts0);
    }
  });
});

test("reports: feeder and sub-division roll-up (SAIDI = customer minutes / homes)", async ({ page }) => {
  await page.goto("/#/reports");
  await page.getByRole("tab", { name: "Feeder & sub-division" }).click();
  const panel = page.getByTestId("rollup");
  await expect(panel).toBeVisible({ timeout: 20_000 });
  await expect(panel.getByRole("row", { name: /Sub-division/ })).toBeVisible();
  await expect(panel.getByRole("row", { name: /Feeder/ }).first()).toBeVisible();
});
