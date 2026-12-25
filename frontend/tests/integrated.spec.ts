import { expect, test } from "@playwright/test";

// Run with the isolated Python fixture server, never the live AI provider.
test("generated diagnosis to saved progress", async ({ page }) => {
  test.setTimeout(120000);
  const errors: string[] = [];
  page.on("pageerror", error => errors.push(error.message));
  await page.route("**/api/v1/**", route => {
    const {origin, pathname} = new URL(route.request().url());
    if (pathname.endsWith("/learning/capabilities")) {
      return route.fulfill({json: {provider: "Test AI", voice: false}});
    }
    return origin === "http://127.0.0.1:8056" ? route.continue() : route.abort();
  });
  const button = (name: string) => page.getByRole("button", { name, exact: true });
  await page.goto("/");
  await page.getByRole("link", {name: "Start diagnosis"}).first().click();
  await page.locator('input[name="topic"]').fill("Python recursion");
  await button("Create assessment with AI").click();
  for (let i = 0; i < 7; i++) {
    await page.getByText("Question " + (i + 1) + " of up to", {exact:false}).waitFor();
    if (i === 0) {
      await page.getByPlaceholder("Describe your method…").fill("Testing a free-text reason");
      await expect(button("Submit with AI review")).toBeVisible();
      await expect(page.getByRole("checkbox")).toHaveCount(0);
    }
    await button(i < 3 ? "No" : "Yes").click();
    await page.getByRole("button", { name: i < 3 ? /^Ignore / : /^Check / }).click();
    await button("Submit answer").click();
  }
  await page.getByRole("link", {name: "Start Personalized Learning"}).click();
  await page.getByRole("link", {name: "Start lesson"}).click();
  await button("Show hint").click();
  await expect(button("Ask AI")).toBeVisible();
  await expect(page.getByRole("checkbox")).toHaveCount(0);
  await button("Give me a hint").click();
  await page.getByText("Lesson notes", {exact:true}).waitFor();
  await button("Complete lesson").click();
  await page.getByRole("heading", {name: "Python recursion"}).waitFor();
  await button("Complete lesson").click();
  await page.getByLabel("Your explanation").fill("Check base cases, for example when n is zero.");
  await button("Send explanation").click();
  await page.getByText(/Someone claims/).waitFor();
  await page.reload();
  await page.getByLabel("Your explanation").fill("No, always check base cases, for example when n is zero.");
  await expect(page.getByRole("checkbox")).toHaveCount(0);
  await expect(button("Review with AI")).toBeVisible();
  await button("Review with checklist").click();
  await button("Continue to reassessment").click();
  await button("Start reassessment").click();
  for (let i = 1; i <= 5; i++) {
    await page.getByText("Question " + i + " of 5").waitFor();
    await page.locator("button.answer").filter({hasText: /Check |Yes/}).click();
    await button("Submit answer").click();
  }
  await page.getByRole("heading", {name: "Review your answers"}).waitFor();
  await page.reload();
  await expect(page.getByText("100%", {exact:true}).first()).toBeVisible({timeout:15000});
  await page.getByRole("link", {name: "Diagnosis report"}).click();
  await page.getByRole("link", {name: "Start Personalized Learning"}).click();
  await expect(page.getByText("2 of 2 complete")).toBeVisible({timeout:15000});
  expect(errors).toEqual([]);
});
