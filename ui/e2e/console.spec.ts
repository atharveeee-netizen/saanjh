import { expect, test } from "@playwright/test";

// Legacy short hashes still work (they redirect to #/… routes). Each screen must show its heading text
// and at least one real number from the replay data, log no console errors, fail no requests, and not
// overflow horizontally at desktop or phone width.
const SCREENS: [string, string, RegExp][] = [
  ["#home", "Keep every home's essentials on", /97\.9%/],
  ["#overview", "Single-line diagram", /\d+ of 250/],
  ["#city", "City distribution grid", /\d+ homes/],
  ["#events", "Events", /Events this year\s*230/],
  ["#forecast", "Forecast", /\d+\.\d kWh/],
  ["#households", "Households", /Homes\s*250/],
  ["#reports", "report", /\d+\.\d\s*h/],
  ["#fleet", "Transformers", /\d+\.\d\s*kWh/],
  ["#portfolio", "DFPO", /\d[\d,]* kVA total/],
  ["#whatif", "Illustrative energy balance", /\d+\.\d\s*kWh/],
  ["#design", "Design system", /₹3,17,767/],
  ["#blueprint", "Service blueprint", /\d/],
  ["#operator", "SAANJH", /\d+%/],
  ["#messages", "Household messages", /\d+ \/ 70 characters/],
  ["#status", "500 W", /\d+ W \/ 500 W/],
  ["#ussd", "*XXX#", /Session ends in \d+ s/],
];

for (const [hash, text, number] of SCREENS) {
  test(`screen ${hash} renders with data, cleanly, without overflow`, async ({ page }) => {
    const errors: string[] = [];
    const failedRequests: string[] = [];
    page.on("pageerror", (e) => errors.push(e.message));
    page.on("console", (msg) => { if (msg.type() === "error") errors.push(msg.text()); });
    page.on("response", (res) => { if (res.status() >= 400) failedRequests.push(`${res.status()} ${res.url()}`); });

    await page.setViewportSize({ width: 1280, height: 800 });
    await page.goto(`/${hash}`);
    await expect(page.getByText(text, { exact: false }).first()).toBeVisible({ timeout: 20_000 });
    await expect(page.locator("body")).toContainText(number, { timeout: 20_000 });
    const overflow = () => page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth);
    expect(await overflow()).toBe(false);
    await page.screenshot({ path: `e2e/screenshots/${hash.slice(1)}.png`, fullPage: true });

    await page.setViewportSize({ width: 375, height: 812 });
    await expect.poll(overflow).toBe(false);

    expect(failedRequests).toEqual([]);
    expect(errors).toEqual([]);
  });
}

test("approve a deficit plan", async ({ page }) => {
  await page.goto("/#/");
  await page.evaluate(() => { localStorage.removeItem("saanjh.actions.v1"); localStorage.setItem("saanjh.operator", "A. Verma, JE-0423"); });
  await page.reload();
  const approve = page.getByRole("button", { name: "Approve plan" });
  await expect(approve).toBeVisible({ timeout: 20_000 });
  await approve.click();
  await expect(page.getByText("Plan approved").first()).toBeVisible();
  await expect(page.getByRole("button", { name: "Plan approved" })).toBeDisabled();
});

test("mobile navigation drawer closes on Escape, navigates, and the dark theme toggles", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto("/#/");
  const open = page.getByRole("button", { name: "Open navigation" });
  await expect(open).toBeVisible({ timeout: 20_000 });
  await open.click();
  const portfolio = page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Portfolio" });
  await expect(portfolio).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(portfolio).toBeHidden();
  await open.click();
  await portfolio.click();
  await expect(page).toHaveURL(/#\/portfolio/);
  await expect(page.getByText("DFPO").first()).toBeVisible({ timeout: 20_000 });
  await page.getByRole("button", { name: /Switch to night-shift theme/i }).click();
  expect(await page.evaluate(() => document.documentElement.getAttribute("data-theme"))).toBe("dark");
});
