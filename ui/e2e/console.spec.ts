import { expect, test } from "@playwright/test";

const SCREENS: [string, string][] = [
  ["#home", "Keep every home's essentials on"],
  ["#overview", "Single-line diagram"],
  ["#city", "City distribution grid simulation"],
  ["#events", "Events"],
  ["#forecast", "Forecast"],
  ["#households", "Households"],
  ["#reports", "report"],
  ["#fleet", "Transformers"],
  ["#portfolio", "DFPO"],
  ["#whatif", "Illustrative energy balance"],
  ["#design", "Design system"],
  ["#blueprint", "Service blueprint"],
  ["#operator", "SAANJH"],
  ["#messages", "Household messages"],
  ["#status", "500 W"],
  ["#ussd", "*123#"],
];

for (const [hash, text] of SCREENS) {
  test(`screen ${hash} renders cleanly without errors or overflow`, async ({ page }) => {
    const errors: string[] = [];
    const failedRequests: string[] = [];
    page.on("pageerror", (e) => errors.push(e.message));
    page.on("console", (msg) => {
      if (msg.type() === "error") errors.push(msg.text());
    });
    page.on("response", (res) => {
      if (res.status() >= 400) failedRequests.push(`${res.status()} ${res.url()}`);
    });

    await page.setViewportSize({ width: 1280, height: 800 });
    await page.goto(`/${hash}`);
    await expect(page.getByText(text, { exact: false }).first()).toBeVisible({ timeout: 20_000 });
    const desktopOverflow = await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth);
    expect(desktopOverflow).toBe(false);
    await page.screenshot({ path: `e2e/screenshots/${hash.slice(1)}.png`, fullPage: true });

    await page.setViewportSize({ width: 375, height: 812 });
    await page.waitForTimeout(100);
    const mobileOverflow = await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth);
    expect(mobileOverflow).toBe(false);

    expect(failedRequests).toEqual([]);
    expect(errors).toEqual([]);
  });
}

test("approve a deficit plan", async ({ page }) => {
  await page.goto("/#overview");
  await page.evaluate(() => localStorage.removeItem("saanjh.actions.v1"));
  await page.reload();
  const approve = page.getByRole("button", { name: "Approve plan" });
  await expect(approve).toBeVisible({ timeout: 20_000 });
  await approve.click();
  await expect(page.getByText("Plan approved").first()).toBeVisible();
  await expect(page.getByRole("button", { name: "Plan approved" })).toBeDisabled();
});

test("city grid simulation switches modes and inspects transformers", async ({ page }) => {
  await page.goto("/#city");
  await expect(page.getByText("City distribution grid simulation")).toBeVisible({ timeout: 20_000 });
  await page.getByRole("radio", { name: "Baseline (shedding)" }).click();
  await expect(page.getByText("SHED").first()).toBeVisible();
  await page.getByRole("button", { name: /DT-0817/ }).click();
  await expect(page.getByText("Inspector · DT-0817")).toBeVisible();
  await expect(page.getByRole("button", { name: "Open DT-0817 Single-Line Diagram" })).toBeVisible();
});

test("mobile navigation drawer opens, navigates, and dark theme toggles", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto("/#overview");
  await page.getByRole("button", { name: "Open navigation" }).click();
  await page.getByRole("link", { name: "Portfolio" }).click();
  await expect(page.getByText("Portfolio & DFPO aggregation")).toBeVisible({ timeout: 20_000 });
  await page.getByRole("button", { name: /Switch to night-shift theme/i }).click();
  const theme = await page.evaluate(() => document.documentElement.getAttribute("data-theme"));
  expect(theme).toBe("dark");
});

test("home landing page toggles schematic and launches operator console", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByText("Keep every home's essentials on")).toBeVisible({ timeout: 20_000 });
  await page.getByRole("radio", { name: "Today (Shedding)" }).click();
  await expect(page.getByText("0 V · BLACKOUT").first()).toBeVisible();
  await page.getByRole("button", { name: /Launch Operator Console/i }).click();
  await expect(page.getByText("Single-line diagram")).toBeVisible({ timeout: 20_000 });
});
