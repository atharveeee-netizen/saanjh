import { expect, test } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";
import { costFigures, pct1 } from "../src/pages/homeFigures";

// Changes made for the finale: landing page, demo links, loading states and the post-submission study.
const read = (f: string) => JSON.parse(fs.readFileSync(path.resolve(process.cwd(), "public/data", f), "utf8"));
const finale = read("finale.json");
const meta = read("meta.json");

test("the bare site address opens Home; #/ stays the console", async ({ page }) => {
  await page.goto("/");
  await expect(page).toHaveURL(/#\/home$/);
  await expect(page.getByRole("heading", { level: 1, name: /Keep every home's essentials on/ })).toBeVisible({ timeout: 20_000 });
  await page.goto("/#/");
  await expect(page.getByText("Single-line diagram").first()).toBeVisible({ timeout: 20_000 });
});

test("guided demo opens the named evening, before the shortfall, and leaves a clean URL", async ({ page }) => {
  const { calm } = finale.demo;
  expect(calm.homes_off).toBe(0);
  expect(calm.baseline_homes_off).toBeGreaterThan(50);
  await page.goto("/#/home");
  const demo = page.getByTestId("guided-demo");
  await expect(demo).toContainText(`up to ${calm.baseline_homes_off} homes off`, { timeout: 20_000 });
  await demo.getByRole("link", { name: /An evening the battery covers/ }).click();
  await expect(page).toHaveURL(new RegExp(`#/\\?dt=${calm.dt}$`), { timeout: 20_000 });
  await expect(page.getByTestId("next-window")).toHaveAttribute("data-event-id", calm.event);
  await expect(page.getByTestId("alarms")).toBeVisible();
  await expect(page.getByText(`Alarms at ${calm.open_at} IST`)).toBeVisible();
  // The second link, pasted as a URL.
  const { hard } = finale.demo;
  await page.goto(`/#/?dt=${hard.dt}&date=${hard.date}&t=${hard.open_at}`);
  await expect(page.getByTestId("next-window")).toHaveAttribute("data-event-id", hard.event, { timeout: 20_000 });
  await expect(page).toHaveURL(new RegExp(`#/\\?dt=${hard.dt}$`));
});

test("while events and homes load, the console shows placeholders, never a false all-clear", async ({ page }) => {
  let release = () => {};
  const held = new Promise<void>((r) => { release = r; });
  await page.route(/\/data\/dt_[^/]+\/(events|households)\.json/, async (route) => { await held; await route.continue(); });
  await page.goto("/#/?dt=DT-0423");
  await expect(page.getByTestId("next-window-loading")).toBeVisible({ timeout: 20_000 });
  await expect(page.getByTestId("diagram-loading")).toBeVisible();
  await expect(page.getByText("No shortfall expected")).toHaveCount(0);
  release();
  await expect(page.getByTestId("next-window")).toBeVisible({ timeout: 20_000 });
  await expect(page.getByTestId("next-window-loading")).toHaveCount(0);
  await expect(page.getByTestId("diagram-loading")).toHaveCount(0);
});

test("Home pairs the cost with its own availability and labels the islanding study", async ({ page }) => {
  await page.goto("/#/home");
  const cost = costFigures(meta)!;
  const npv = page.getByTestId("home-npv");
  await expect(npv).toContainText(`₹${cost.perHour.toFixed(0)} with the ${cost.capacityKwh} kWh battery (${pct1(cost.availability)}`, { timeout: 20_000 });
  const isl = page.getByTestId("home-islanding");
  await expect(isl).toContainText("Studied after the submission");
  await expect(isl).toContainText(`from ${pct1(finale.islanding.peri_locked_out)} to ${pct1(finale.islanding.peri_island)}`);
  await expect(isl).toContainText("has not been built");
});
