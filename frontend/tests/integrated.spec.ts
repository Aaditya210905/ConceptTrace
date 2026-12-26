import { expect, test } from "@playwright/test";

// Run with the isolated Python fixture server, never the live AI provider.
test("generated diagnosis to saved progress", async ({ page }) => {
  const errors: string[] = [];
  const extraRequests: string[] = [];
  page.on("request", req => {
    const path = new URL(req.url()).pathname;
    if (/\/assessment\/(start|[^/]+\/(status|next))$/.test(path)) extraRequests.push(path);
  });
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
  expect(extraRequests).toEqual([]);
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
  await expect(page.getByText(/self-review is ungraded/)).toBeVisible();
  await expect(page.getByText("100/100", {exact:true})).toHaveCount(0);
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
  await page.goto("/");
  await page.getByRole("main").getByRole("link", { name: "My learning" }).click();
  await page.getByRole("link", { name: "Open roadmap" }).click();
  await expect(page.getByText("2 of 2 complete")).toBeVisible();
  expect(errors).toEqual([]);
});

test("the public simulation lab runs without the API or a guest session", async ({page}) => {
  const apiRequests: string[] = [];
  await page.route("**/api/v1/**", route => {
    apiRequests.push(new URL(route.request().url()).pathname);
    return route.abort();
  });
  const button = (name: string) => page.getByRole("button", {name, exact:true});
  await page.goto("/learn/simulation");
  await button("Show equivalent fractions").click();
  await expect(page.getByText("Both bars cover the same amount.")).toBeVisible();
  await button("Algebra").click();
  await button("Subtract 4 from both sides").click();
  await button("Divide both sides by 2").click();
  await expect(page.getByText("Balanced! x = 3")).toBeVisible();
  await button("Slope").click();
  await button("Increase B · y").click();
  await expect(page.getByText("Rise 7", {exact:true})).toBeVisible();
  await button("Reset").click();
  await expect(page.getByText("Rise 6", {exact:true})).toBeVisible();
  expect(apiRequests).toEqual([]);
});

test("open the lab before diagnosis and use the matching visual in a fraction lesson", async ({page}) => {
  const errors: string[] = [];
  page.on("pageerror", error => errors.push(error.message));
  const button = (name: string) => page.getByRole("button", {name, exact:true});
  const link = (name: string) => page.getByRole("link", {name, exact:true});
  await page.goto("/");
  await page.screenshot({path:"test-results/landing.png", fullPage:true});
  await page.getByRole("link", {name:/Explore simulations/}).click();
  await expect(page.getByText("Fraction visualizer")).toBeVisible();
  await link("My learning").click();
  await expect(page.getByText("Start your first learning path")).toBeVisible();
  await link("Start diagnosis").click();
  await page.locator('[name="topic"]').fill("Comparing fractions");
  await button("Create assessment with AI").click();
  for (let i = 0; i < 5; i++) {
    await page.getByText("Question "+(i+1)+" of up to", {exact:false}).waitFor();
    if (i === 1) {
      await page.reload();
      await page.getByText("Question 2 of up to", {exact:false}).waitFor();
    }
    await button(["No","Yes","Yes","True","Yes"][i]).click();
    await page.getByRole("button", {name: i===0 || i===3 ? /^The larger/ : i===4 ? /^For equal/ : /^Check that/}).click();
    await button("Submit answer").click();
  }
  await expect(page.getByText(/3 of 5 graded answers correct/)).toBeVisible();
  const next = link("Start Personalized Learning");
  await expect(next).toBeInViewport();
  await page.locator(".react-flow__node").first().waitFor();
  await page.setViewportSize({width:390,height:844});
  await expect.poll(async()=>page.evaluate(()=>{
    const canvas = document.querySelector(".canvas")!.getBoundingClientRect();
    return [...document.querySelectorAll(".react-flow__node")].every(node=>{
      const box = node.getBoundingClientRect();
      return box.left >= canvas.left && box.right <= canvas.right;
    });
  })).toBe(true);
  await next.click();
  await link("Start lesson").click();
  await expect(page.getByText("Fraction visualizer")).toBeVisible();
  await button("Show equivalent fractions").click();
  await button("Step by step").click();
  await expect(page.locator(".chat .bubble")).toContainText("Worked example");
  await expect(page.locator(".chat .bubble")).not.toContainText("1/8 is greater than 1/4.");
  await button("Ask me a question").click();
  await expect(page.locator(".chat .bubble")).toContainText("Practice question");
  await expect(page.locator(".chat .bubble")).toContainText("False");
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
  await page.screenshot({path:"test-results/fractions.png", fullPage:true});
  await page.goto("/learn/roadmap");
  await expect(link("Open roadmap")).toBeVisible();
  await page.screenshot({path:"test-results/history.png", fullPage:true});
  expect(errors).toEqual([]);
});
