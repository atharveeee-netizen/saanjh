import AxeBuilder from "@axe-core/playwright";
import { expect, Page, test } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";
import { HOME_DTS, lakh1, pct1, regimeFigures } from "../src/pages/homeFigures";

// Home (#/home) and the illustrative City Grid (#/city), merged from upstream d098fb2 and corrected.
const meta = JSON.parse(fs.readFileSync(path.resolve(process.cwd(), "public/data/meta.json"), "utf8"));
const peri = regimeFigures(meta, HOME_DTS.periUrban)!;
const mixed = regimeFigures(meta, HOME_DTS.mixedUrban)!;

function trackErrors(page: Page) {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
  return errors;
}

async function axeClean(page: Page) {
  await expect(page.locator("[aria-busy=true]")).toHaveCount(0, { timeout: 20_000 });
  await page.waitForTimeout(300);
  const results = await new AxeBuilder({ page }).analyze();
  return results.violations.map((v) => `${v.impact} ${v.id}: ${v.help} (${v.nodes.map((n) => n.target.join(" ")).slice(0, 3).join(", ")})`);
}

test("home figures come from the data bundle, with the precondition, NPV and no stale numbers", async ({ page }) => {
  const errors = trackErrors(page);
  await page.goto("/#/home");
  await expect(page.getByRole("heading", { level: 1, name: /Keep every home's essentials on/ })).toBeVisible({ timeout: 20_000 });
  expect(pct1(peri.saanjh)).toBe("97.9%");
  expect(pct1(mixed.saanjh)).toBe("99.6%");
  await expect(page.getByTestId("fig-peri")).toHaveText(`${pct1(peri.baseline)} → ${pct1(peri.saanjh)}`);
  await expect(page.getByTestId("fig-mixed")).toHaveText(`${pct1(mixed.baseline)} → ${pct1(mixed.saanjh)}`);
  await expect(page.getByTestId("fig-outage")).toHaveText(`${peri.baselineOutageH.toFixed(1)} → ${peri.saanjhOutageH.toFixed(1)} h`);
  await expect(page.getByTestId("home-precondition")).toContainText("if the DISCOM keeps the 11 kV feeder on; under feeder opening the gain is 0");
  await expect(page.getByTestId("home-npv")).toContainText(lakh1(peri.noDfpoNpv));
  expect(peri.noDfpoNpv).toBeLessThan(0);
  const body = await page.locator("body").innerText();
  expect(body).toContain("0 reserve breaches in a seeded software replay");
  for (const stale of ["240 → 10.8", "62% → 100%", "→ 100%", "HIL replay", "offline-first", "Offline-first", "physics-grounded", "49.9",
    "bench pending", "not wired", "integration pending", "*123#", "Second-Life", "never compromising"]) {
    expect(body, stale).not.toContain(stale);
  }
  expect(errors).toEqual([]);
});

test("home schematic: LIVE label with the simulated note, and the comparison toggle", async ({ page }) => {
  await page.goto("/#/home");
  const panel = page.getByTestId("home-schematic");
  await expect(panel.getByTestId("live-label")).toHaveText("LIVE", { timeout: 20_000 });
  await expect(panel.getByTestId("simulated-note")).toHaveText(/Simulated data \(demo\)/);
  await expect(panel.getByTestId("schematic-availability")).toContainText(pct1(peri.saanjh));
  await expect(panel.getByText("500 W BAND ON").first()).toBeVisible();
  await page.getByRole("radio", { name: "Today (Shedding)" }).click();
  await expect(panel.getByText("0 V · SWITCHED OFF").first()).toBeVisible();
  await expect(panel.getByTestId("schematic-availability")).toContainText(pct1(peri.baseline));
  await expect(panel).toContainText("If the 11 kV feeder is opened");
});

test("home section links scroll under HashRouter and the console stays at #/", async ({ page }) => {
  await page.goto("/#/home");
  await page.getByRole("navigation", { name: "On this page" }).getByRole("button", { name: "Platform" }).click();
  await expect(page.locator("#platform")).toBeInViewport();
  await expect(page).toHaveURL(/#\/home$/);
  await page.getByRole("button", { name: /Launch operator console/ }).click();
  await expect(page).toHaveURL(/#\/(\?dt=[^&]+)?$/);
  await expect(page.getByText("Single-line diagram").first()).toBeVisible({ timeout: 20_000 });
  // The shell links back to Home and on to the City Grid.
  await page.getByRole("link", { name: "About SAANJH" }).click();
  await expect(page).toHaveURL(/#\/home$/);
  await page.goto("/#/");
  await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "City Grid" }).click();
  await expect(page).toHaveURL(/#\/city$/);
});

test("city grid: LIVE label, illustrative note, varied loading, inspector and feeder-open scenario", async ({ page }) => {
  const errors = trackErrors(page);
  await page.goto("/#/city");
  await expect(page.getByRole("heading", { name: /City distribution grid/ })).toBeVisible({ timeout: 20_000 });
  await expect(page.getByTestId("live-label")).toHaveText("LIVE");
  await expect(page.getByTestId("simulated-note")).toContainText("Simulated data (demo)");
  await expect(page.getByTestId("simulated-note")).toContainText("Illustrative model");
  await expect(page.locator("body")).not.toContainText("Hz");
  // Loading follows the homes on each transformer: not one figure everywhere.
  const loads = await page.locator("tbody tr td:nth-child(4)").allInnerTexts();
  expect(loads).toHaveLength(6);
  expect(new Set(loads).size).toBeGreaterThanOrEqual(4);
  await expect(page.locator("tbody")).toContainText("(synthetic)");

  await page.getByRole("radio", { name: "Baseline (shedding)" }).click();
  await expect(page.getByText("SHED").first()).toBeVisible();
  await page.getByRole("button", { name: "DT-0187" }).click();
  await expect(page.getByText("Inspector · DT-0187")).toBeVisible();
  await page.getByRole("button", { name: "Open DT-0187 replay" }).click();
  await expect(page).toHaveURL(/#\/\?dt=DT-0187/);
  await expect(page.getByText("Single-line diagram").first()).toBeVisible({ timeout: 20_000 });

  // 11 kV feeder opened: SAANJH and the baseline give the same, all-off result.
  await page.goto("/#/city");
  await page.getByRole("combobox", { name: "Grid condition" }).click();
  await page.getByRole("option", { name: /11 kV feeder opened/ }).click();
  await expect(page.getByTestId("feeder-open-note")).toBeVisible();
  const rows = () => page.locator("tbody tr td:nth-child(7)").allInnerTexts();
  const saanjh = await rows();
  await page.getByRole("radio", { name: "Baseline (shedding)" }).click();
  await expect.poll(rows).toEqual(saanjh);
  expect(saanjh.every((r) => r.startsWith("0 / 0 /"))).toBe(true);
  expect(errors).toEqual([]);
});

for (const width of [1440, 360]) {
  for (const route of ["#/home", "#/city"]) {
    test(`axe: no violations on ${route} at ${width} px, no console errors`, async ({ page }) => {
      const errors = trackErrors(page);
      await page.setViewportSize({ width, height: 900 });
      await page.goto(`/${route}`);
      await expect(page.locator("#main")).toBeVisible({ timeout: 20_000 });
      await expect(page.getByTestId("live-label").first()).toBeVisible();
      await expect(page.getByTestId("simulated-note").first()).toBeVisible();
      expect(await axeClean(page)).toEqual([]);
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      expect(overflow).toBeLessThanOrEqual(0);
      expect(errors).toEqual([]);
    });
  }
}

test("home h1 uses the type scale at 360 px and header buttons do not wrap", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 800 });
  await page.goto("/#/home");
  const h1 = page.getByRole("heading", { level: 1 });
  await expect(h1).toBeVisible({ timeout: 20_000 });
  const size = await h1.evaluate((el) => parseFloat(getComputedStyle(el).fontSize));
  expect(size).toBe(24);
  const btn = page.getByRole("banner").getByRole("button", { name: /Open console/ });
  const box = await btn.boundingBox();
  expect(box!.height).toBeLessThanOrEqual(34);
});
