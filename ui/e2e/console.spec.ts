import { expect, test } from "@playwright/test";

// Legacy short hashes still work (they redirect to #/… routes). Each screen must show its heading text
// and at least one real number from the replay data.
const SCREENS: [string, string, RegExp][] = [
  ["#overview", "Single-line diagram", /\d+ of 250/],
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
  test(`screen ${hash} renders with data`, async ({ page }) => {
    const errors: string[] = [];
    page.on("pageerror", (e) => errors.push(e.message));
    await page.goto(`/${hash}`);
    await expect(page.getByText(text, { exact: false }).first()).toBeVisible({ timeout: 20_000 });
    await expect(page.locator("body")).toContainText(number, { timeout: 20_000 });
    await page.screenshot({ path: `e2e/screenshots/${hash.slice(1)}.png`, fullPage: true });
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
