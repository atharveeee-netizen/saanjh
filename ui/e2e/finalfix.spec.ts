import { expect, Page, test } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

// Final-fix checks (X1–X6, Y1, Y2). Expectations come from the synced data bundle
// (run `python scripts/sync_ui_data.py` first), never hard-coded numbers.
type Ev = {
  id: string; date: string; start: string; end: string; start_block?: number; duration_min: number;
  plan: { homes_shed_max: number; homes_tripped_max?: number };
};
const PUB = path.resolve(process.cwd(), "public/data");
const read = (p: string) => JSON.parse(fs.readFileSync(`${PUB}/${p}`, "utf8"));
const DAYS = read("dt_DT-0423/days.json") as { date: string; featured: boolean; featured_event?: string | null }[];
const FEATURED = DAYS.find((d) => d.featured)!;
const EVENTS = read("dt_DT-0423/events.json") as Ev[];
const toBlock = (hhmm: string) => (hhmm === "24:00" ? 96 : Number(hhmm.slice(0, 2)) * 4 + Number(hhmm.slice(3)) / 15);
const DAY_EVENTS = EVENTS.filter((e) => e.date === FEATURED.date);
const EVO = (FEATURED.featured_event ? DAY_EVENTS.find((e) => e.id === FEATURED.featured_event) : undefined)
  ?? DAY_EVENTS.find((e) => (e.start_block ?? toBlock(e.start)) >= 68) ?? DAY_EVENTS[0];
const DTS = read("dts.json") as { id: string; homes: number; name: string }[];
const HOMES_0423 = DTS.find((d) => d.id === "DT-0423")!.homes;
const OPERATOR = "A. Verma, JE-0423";
const KEYS = ["saanjh.actions.v1", "saanjh.operator", "saanjh.sldc.log.v1", "saanjh.household.demo.v1", "saanjh.dt"];
const one = (x: number) => x.toFixed(1);

async function fresh(page: Page, hash: string, operator?: string) {
  await page.goto(`/${hash}`);
  await page.evaluate(([keys, op]) => {
    (keys as string[]).forEach((k) => localStorage.removeItem(k));
    if (op) localStorage.setItem("saanjh.operator", op as string);
  }, [KEYS, operator ?? ""] as const);
  await page.reload();
}

test.describe("X1/Y1: SLDC intake", () => {
  test("the DEMO value holds; an infeasible instruction shows the unmet residual, needs acknowledgement, and the plan carries the estimate", async ({ page }) => {
    await fresh(page, "#/fleet?dt=DT-0423", OPERATOR);
    const res = page.getByTestId("sldc-result");
    await page.getByLabel("Instruction reference").fill("ALDC/LKO/TEST/09");
    await page.getByLabel("From (IST)").fill("19:00");
    await page.getByLabel("To (IST)").fill("22:00");
    // docs/DEMO.md: 0.05 MW on FDR-11kV-07, 19:00–22:00 splits without disconnections or a residual.
    await page.getByLabel("Reduce by (MW)").fill("0.05");
    await expect(res).toHaveAttribute("data-homes-off", "0", { timeout: 20_000 });
    await expect(res).toHaveAttribute("data-total-cut-kw", "50.000");
    await expect(page.getByTestId("sldc-unmet")).toHaveCount(0);
    await expect(page.getByTestId("sldc-floor-warning")).toHaveCount(0);
    const noGw = page.getByTestId("sldc-no-gateway");
    await expect(noGw).toContainText("No SAANJH: share not capped (counts toward the unmet residual)");
    await expect(noGw).not.toContainText("shed by feeder");

    // 0.2 MW is more than the SAANJH DTs carry: the rest is unmet, not a failure screen.
    await page.getByLabel("Reduce by (MW)").fill("0.2");
    const unmet = page.getByTestId("sldc-unmet");
    await expect(unmet).toContainText(/of 200\.0 kW could not be met by SAANJH caps; it needs a manual cut or opening the feeder/);
    const unmetKw = Number(await unmet.getAttribute("data-unmet-kw"));
    expect(unmetKw).toBeGreaterThan(0);
    expect(Number(await res.getAttribute("data-total-cut-kw")) + unmetKw).toBeCloseTo(200, 2);
    await expect(page.getByTestId("sldc-summary")).toContainText("kW unmet");
    const apply = page.getByRole("button", { name: "Apply caps to pending plans" });
    await expect(apply).toBeDisabled();
    await page.getByTestId("sldc-ack").getByRole("checkbox").click();
    await expect(apply).toBeEnabled();
    // Changing the instruction clears the acknowledgement.
    await page.getByLabel("Reduce by (MW)").fill("0.19");
    await expect(apply).toBeDisabled();
    await page.getByLabel("Reduce by (MW)").fill("0.2");
    // Window starting with the replay day's event, so the caps land on its pending plan.
    await page.getByLabel("From (IST)").fill(EVO.start);
    await expect(page.getByTestId("sldc-unmet")).toBeVisible();
    await expect(apply).toBeDisabled();
    await page.getByTestId("sldc-ack").getByRole("checkbox").click();
    await expect(apply).toBeEnabled();
    await apply.click();
    await expect(page.getByTestId("sldc-log")).toContainText(EVO.id);

    await page.goto(`/#/events/${EVO.id}`);
    await expect(page.getByTestId("event-detail")).toHaveAttribute("data-status", "Modified, awaiting approval", { timeout: 20_000 });
    const est = Number(await page.getByTestId("plan-sldc-homes-off").getAttribute("data-count"));
    expect(est).toBeGreaterThan(0);
    await expect(page.getByTestId("plan-sldc-homes-off")).toContainText(`About ${est} homes`);
    await expect(page.getByTestId("mv-not-recalculated")).toContainText("Projection not recalculated for this cap");
    await expect(page.getByTestId("mv-sldc-homes-off")).toContainText(`about ${est} homes off`);
    await expect(page.getByTestId("decision-log")).toContainText(`accepted by ${OPERATOR}`);
  });
});

test("X2: the household panel counts against the transformer's homes", async ({ page }) => {
  const list = read(`dt_DT-0423/event_households/${EVO.id}.json`) as { state: string; minutes_banded: number; minutes_shed: number; minutes_tripped: number }[];
  const affected = list.filter((h) => h.state !== "normal" || h.minutes_banded > 0 || h.minutes_shed > 0 || h.minutes_tripped > 0).length;
  await page.goto(`/#/events/${EVO.id}`);
  const summary = page.getByTestId("households-summary");
  await expect(summary).toContainText(affected
    ? `${affected} of ${HOMES_0423} homes on this transformer were banded, disconnected or tripped; the other ${HOMES_0423 - affected} kept full supply.`
    : `all ${HOMES_0423} kept full supply`, { timeout: 20_000 });
  await expect(summary).not.toContainText("0 of 0");
});

test("X6: the Overview plan counts meter trips as disconnections", async ({ page }) => {
  await fresh(page, "#/?dt=DT-0423");
  const next = page.getByTestId("next-window");
  await expect(next).toHaveAttribute("data-event-id", EVO.id, { timeout: 20_000 });
  const step = next.locator('[data-step="Expected disconnections"]');
  const total = EVO.plan.homes_shed_max + (EVO.plan.homes_tripped_max ?? 0);
  if (total > 0) {
    await expect(step).toContainText(`Up to ${total} homes`);
    if (EVO.plan.homes_tripped_max) await expect(step).toContainText(`${EVO.plan.homes_tripped_max} meter trip`);
  } else {
    await expect(step).toContainText(/None projected|Meter trips projected/);
  }
  await expect(step).not.toContainText("none unless");
});

test.describe("X3/Y2/X5: one outage figure per DT, labelled", () => {
  const rep = read("dt_DT-0423/reports.json") as { months: Record<string, number>[]; months_total?: Record<string, number> };
  const sum = (k: string) => rep.months_total?.[k] ?? rep.months.reduce((s, m) => s + (m[k] ?? 0), 0);
  const fleet = read("fleet.json") as { rows: { dt_id: string; outage_hours_year: number; equipped?: boolean; drillable: boolean }[] };
  const row = fleet.rows.find((r) => r.dt_id === "DT-0423")!;
  const unequipped = fleet.rows.find((r) => r.equipped === false || !r.drillable)!;

  test("Reports and Portfolio show the same trips-included SAANJH hours; the baseline is today's practice", async ({ page }) => {
    await page.goto("/#/reports?dt=DT-0423");
    const rec = page.getByTestId("monthly-reconcile");
    await expect(rec).toContainText(`${one(sum("saanjh_outage_hours_per_home"))} h per home including meter trips`, { timeout: 20_000 });
    await expect(rec).toContainText(`Today's practice (LT-feeder rotation) adds up to ${one(sum("baseline_outage_hours_per_home"))} h`);
    await expect(page.getByTestId("glance-outage")).toContainText("Today's practice (LT-feeder rotation)");
    await expect(page.getByRole("columnheader", { name: /today's practice \(LT-feeder rotation\)/ })).toBeVisible();
    await expect(page.getByRole("columnheader", { name: /per-home rotation baseline/ })).toBeVisible();
    expect(one(sum("saanjh_outage_hours_per_home"))).toBe(one(row.outage_hours_year));

    await page.goto("/#/portfolio");
    await expect(page.getByTestId("outage-DT-0423")).toContainText(one(row.outage_hours_year), { timeout: 20_000 });
    await expect(page.getByTestId("outage-DT-0423")).toContainText("SAANJH, incl. meter trips");
    await expect(page.getByTestId(`equipped-${unequipped.dt_id}`)).toContainText("Not equipped (counted at baseline)");
    await expect(page.getByTestId("equipped-DT-0423")).toContainText("Equipped");
  });

  test("the roll-up tab says which DTs are equipped", async ({ page }) => {
    await page.goto("/#/reports?dt=DT-0423");
    await page.getByRole("tab", { name: "Feeder & sub-division" }).click();
    await expect(page.getByTestId("rollup")).toContainText("Equipped: ", { timeout: 20_000 });
    await expect(page.getByTestId(`rollup-equipped-${unequipped.dt_id}`)).toContainText("Not equipped (counted at baseline)");
    await expect(page.getByTestId("rollup-equipped-DT-0423")).toContainText("Equipped");
  });
});

test("X4: the transformer is in the URL; switching updates it and a link selects it", async ({ page }) => {
  await fresh(page, "#/events?dt=DT-0187");
  const name187 = DTS.find((d) => d.id === "DT-0187")!.name;
  const name423 = DTS.find((d) => d.id === "DT-0423")!.name;
  await expect(page.locator("header").first()).toContainText(name187, { timeout: 20_000 });
  await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: /Reports/ }).click();
  await expect(page).toHaveURL(/#\/reports\?dt=DT-0187$/);
  await expect(page.getByRole("heading", { level: 1, name: /Reports, DT-0187/ })).toBeVisible({ timeout: 20_000 });

  // "Open DT-0423" on the Portfolio changes the URL.
  await page.goto("/#/portfolio");
  await page.getByRole("button", { name: "Open DT-0423" }).click();
  await expect(page).toHaveURL(/#\/\?dt=DT-0423$/);
  await expect(page.getByRole("heading", { level: 1, name: name423 })).toBeVisible({ timeout: 20_000 });
  // A DT-scoped page opened without ?dt= gets the current one.
  await page.goto("/#/households");
  await expect(page).toHaveURL(/#\/households\?dt=DT-0423$/);
  await page.goto("/#/forecast");
  await expect(page).toHaveURL(/#\/forecast\?dt=DT-0423$/);

  // A shared link opens that DT, even after this browser last looked at another one.
  await page.goto("/#/reports?dt=DT-0187");
  await page.reload();
  await expect(page.getByRole("heading", { level: 1, name: /Reports, DT-0187/ })).toBeVisible({ timeout: 20_000 });
  await page.goto("/#/?dt=DT-0187");
  await expect(page.getByRole("heading", { level: 1, name: name187 })).toBeVisible({ timeout: 20_000 });
});
