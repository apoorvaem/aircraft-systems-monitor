// End to end tests. They use a real browser, the real front end and the real back end.
// The game picks the order of the problems by chance, so each test adds a fixed number to the start request. The number 4 always gives the same four aircraft.
import { expect, Page, test } from "@playwright/test";

// The radio types its message slowly. With reduced motion it shows the whole message at once, so the tests do not have to wait.
test.use({ reducedMotion: "reduce" });

// Starts a shift with the same four aircraft every time. With the number 4 the fourth aircraft has the power failure.
async function startShift(page: Page) {
  await page.route("**/game/start*", (route) => route.continue({ url: "http://localhost:8000/game/start?seed=4" }));
  await page.goto("/");
  await page.getByRole("button", { name: "Take Shift" }).click();
  await expect(page.getByRole("heading", { name: "Fleet" })).toBeVisible();
}

// Opens the aircraft with the power failure, which is the fourth strip.
async function openPowerFailure(page: Page) {
  await startShift(page);
  await page.getByRole("button", { name: "Investigate" }).nth(3).click();
  await expect(page.getByRole("heading", { name: /Name the Cause/ })).toBeVisible();
}

test("the opening shows the radio message and the fleet shows four aircraft", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByText("Four flights and only one night.")).toBeVisible();
  await expect(page.getByText("Can you find the faults before first light?")).toBeVisible();
  await expect(page.getByText("Four aircraft landed with faults flagged.")).toBeVisible();
  await page.getByRole("button", { name: "Take Shift" }).click();
  await expect(page.getByText("0 of 4 Cleared")).toBeVisible();
  await expect(page.getByText("2:00 AM").first()).toBeVisible();
  await expect(page.getByRole("button", { name: "Investigate" })).toHaveCount(4);
});

test("the evidence table shows what moved first", async ({ page }) => {
  await openPowerFailure(page);
  const rows = page.getByRole("row");

  // The electrical power moved first, then the fuel pump pressure. The other sensors stayed steady.
  await expect(rows.nth(1)).toContainText("1st");
  await expect(rows.nth(1)).toContainText("Electrical power");
  await expect(rows.nth(2)).toContainText("2nd");
  await expect(rows.nth(2)).toContainText("Fuel pump pressure");
  await expect(rows.nth(3)).toContainText("Steady");
});

test("a wrong answer adds time and the right answer clears the aircraft", async ({ page }) => {
  await openPowerFailure(page);

  // The fuel pump looks like the problem, but it is the power unit. This is the mistake the game is made to catch.
  await page.getByLabel("The fuel pump is worn out").check();
  await page.getByLabel("Replace the fuel pump").check();
  await page.getByRole("button", { name: "Confirm Repair" }).click();
  await expect(page.getByText(/Neither the cause nor the repair was right\. The clock moved on 30 minutes/)).toBeVisible();
  await expect(page.getByText("+30 min. Wrong answer, the fault got worse.")).toBeVisible();

  await page.getByLabel("The power unit is failing").check();
  await page.getByLabel("Reset the power unit").check();
  await page.getByRole("button", { name: "Confirm Repair" }).click();

  await expect(page.getByText("Cleared to Fly")).toBeVisible();
  await expect(page.locator(".debrief").getByText(/restore electrical power first/)).toBeVisible();
  await expect(page.locator(".debrief").getByText("Where the Time Went")).toBeVisible();
  await expect(page.locator(".debrief").getByText("Total on This Aircraft")).toBeVisible();
  await expect(page.getByRole("button", { name: "Confirm Repair" })).toHaveCount(0);

  // Back on the fleet the aircraft has a check mark and is dimmed.
  await page.getByRole("button", { name: "Back to the Fleet" }).last().click();
  await expect(page.getByText(/Cleared to Fly at/)).toBeVisible();
  await expect(page.getByText("1 of 4 Cleared")).toBeVisible();
  await expect(page.locator(".strip-solved .check")).toHaveCount(1);
});

test("grounding two aircraft runs the clock to first light and ends the night with a Cadet rank", async ({ page }) => {
  await startShift(page);
  for (let number = 0; number < 2; number++) {
    await page.getByRole("button", { name: "Investigate" }).first().click();
    await page.getByRole("button", { name: /Hand Off to Heavy Maintenance/ }).click();
    await page.getByRole("button", { name: "Yes, Hand It Off" }).click();
    if (number === 0) {
      await expect(page.getByText("Sent to Heavy Maintenance")).toBeVisible();
      await page.getByRole("button", { name: "Back to the Fleet" }).last().click();
    }
  }

  // Grounding costs two hours each, so the clock reaches 6:00 AM and the night is over.
  await expect(page.getByRole("heading", { name: "First Light" })).toBeVisible();
  await page.getByRole("button", { name: "View Morning Report" }).click();
  await expect(page.getByRole("heading", { name: "Night Complete" })).toBeVisible();
  await expect(page.getByText("Heron 417 did not fly.")).toBeVisible();
  await expect(page.getByText("Better luck next time...")).toBeVisible();
  await expect(page.getByText("Top Rank")).toBeVisible();
  await expect(page.locator(".rank-earned .rank-name")).toHaveText("Cadet");
  await page.getByRole("button", { name: "Take Shift" }).click();
  await expect(page.getByText("0 of 4 Cleared")).toBeVisible();
});

test("the manual is on the case screen and the player can come back to the same aircraft", async ({ page }) => {
  await openPowerFailure(page);

  // Visiting the manual screen keeps the aircraft and the choices.
  await page.getByLabel("The power unit is failing").check();
  await page.getByRole("button", { name: "Manual", exact: true }).click();
  await expect(page.getByText("The night clock keeps running while you read.")).toBeVisible();
  await page.getByRole("button", { name: "Back to Osprey 351" }).click();
  await expect(page.getByRole("heading", { name: "Osprey 351" })).toBeVisible();
  await expect(page.getByLabel("The power unit is failing")).toBeChecked();

  // The Fleet tab in the top bar also goes back to the same aircraft from the manual.
  await page.getByRole("button", { name: "Manual", exact: true }).click();
  await page.getByRole("navigation", { name: "Main" }).getByRole("button", { name: "Fleet" }).click();
  await expect(page.getByRole("heading", { name: "Osprey 351" })).toBeVisible();
});

test("the manual screen answers a question and shows the page", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Manual" }).click();
  await page.getByLabel("Question").fill("What should I fix first during a power failure?");
  await page.getByRole("button", { name: "Ask", exact: true }).click();
  await expect(page.getByText(/Page 3: Electrical Power Failure/).first()).toBeVisible();
});

test("the case screen fits a phone screen", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 800 });
  await openPowerFailure(page);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
  expect(overflow).toBe(false);
});
