import { test, expect } from "@playwright/test";

test("lesson to improvement report with a hinted retry", async ({ page }) => {
  await page.goto("/learn");
  await page.getByRole("button", { name: "Switch demo report" }).click();
  await page.getByText("Single gap", { exact: true }).click();
  await expect(page.getByText("0 of 1 complete")).toBeVisible();
  await page.getByText("Start lesson").click();
  const localAI = page.getByLabel("Use local AI");
  await expect(page.getByText("Give an analogy")).toBeVisible();
  if (await localAI.count()) await localAI.uncheck();
  await page.getByText("Give an analogy").click();
  await expect(page.getByText(/Share one loaf/)).toBeVisible();
  await page.getByText("Show equivalent fractions").click();
  await expect(
    page.getByText("Both bars cover the same amount."),
  ).toBeVisible();
  await page.getByText("Complete lesson").click();
  await page
    .getByLabel("Your explanation")
    .fill("With the same whole, more equal parts make each one smaller.");
  await page.getByText("Send explanation").click();
  await expect(page.getByText(/I think 1\/100/)).toBeVisible();
  await page.reload();
  await page
    .getByLabel("Your explanation")
    .fill("No, one tenth is bigger than one hundredth.");
  if (await localAI.count()) await localAI.uncheck();
  await page.getByText("Review my explanation").click();
  await page.getByText("Continue to reassessment").click();
  await page.getByText("Start reassessment").click();
  for (const answer of [
    "1/11",
    "Nine equal pieces",
    "1/3",
    "1/12",
    "1/4 is greater",
    "1/7",
  ]) {
    await page.locator(".answer").filter({ hasText: answer }).first().click();
    await page.getByText("Submit answer").click();
  }
  await expect(
    page.getByRole("heading", { name: "Improvement report" }),
  ).toBeVisible();
  await expect(page.getByText("+20 pp")).toBeVisible();
  await page.getByText(/Corrected with a hint/).click();
  await expect(page.getByText("Correct answer", { exact: true })).toBeVisible();
  await expect(page.getByText("100%", { exact: true })).toBeVisible();
});
test("simulators and report switching", async ({ page }) => {
  await page.goto("/learn");
  await page.getByRole("link", { name: "Simulations" }).click();
  await page.getByRole("button", { name: "Algebra", exact: true }).click();
  await page.getByText("Subtract 4 on left only").click();
  await page.getByText("Undo change").click();
  await page.getByText("Subtract 4 from both sides").click();
  await page.getByText("Divide both sides by 2").click();
  await expect(page.getByText("Balanced! x = 3")).toBeVisible();
  await page.getByRole("button", { name: "Slope", exact: true }).click();
  const move = page.getByRole("button", { name: "Decrease B · x" });
  for (let i = 0; i < 3; i++) await move.click();
  await expect(page.getByText("Slope Undefined")).toBeVisible();
  await page.getByRole("button", { name: "Switch demo report" }).click();
  await page.getByText("Conflicting reasoning").click();
  await expect(page.getByText("0 of 2 complete")).toBeVisible();
  await expect(
    page.getByText("Inverse operations", { exact: true }).first(),
  ).toBeVisible();
});
test("mobile roadmap and simulation fit", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 800 });
  await page.goto("/learn/roadmap");
  await expect(page.getByText("Start lesson")).toBeVisible();
  await page.screenshot({ path: "test-results/phone.png", fullPage: true });
  await page.getByText("Start lesson").click();
  await expect(page.getByText("Fraction visualizer")).toBeVisible();
  expect(
    await page.evaluate(() => document.body.scrollWidth),
  ).toBeLessThanOrEqual(375);
  await page.getByRole("button", { name: "Open menu" }).click();
  await page.getByRole("link", { name: "Roadmap" }).click();
  await page.setViewportSize({ width: 1440, height: 960 });
  await expect(page.getByText("Start lesson")).toBeVisible();
  await page.waitForTimeout(400);
  await page.screenshot({ path: "test-results/desktop.png" });
});
