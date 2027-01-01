import { test, expect, Page } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
const click = (p: Page, name: string) =>
  p.getByRole("button", { name, exact: true }).first().click({ timeout: 9000 });

test("simplified guest journey from message to live dashboard and summary", async ({
  page: p,
  browser,
}) => {
  const context = await browser.newContext({
    viewport: { width: 390, height: 844 },
  });
  const c = await context.newPage();

  // 1. Developer pastes message without signing in and generates features
  await p.goto("/");
  await p
    .getByLabel("Client request")
    .fill(
      "I need an e-commerce website where customers can browse products, add items to their cart, make payments and track their orders.",
    );
  await click(p, "Generate Features");

  await expect(p.locator(".workspaceTop h1")).toHaveText("E-commerce Website");
  await expect(
    p.getByRole("heading", { name: "Suggested features" }),
  ).toBeVisible();
  await expect(
    p.getByRole("heading", { name: "Explicitly requested" }),
  ).toBeVisible();
  await expect(
    p.getByRole("heading", { name: "AI recommendations" }),
  ).toBeVisible();

  // Explicitly requested features are pre-selected; AI recommendations are optional
  await expect(
    p.getByRole("checkbox", { name: "Product catalogue" }),
  ).toBeChecked();
  await expect(
    p.getByRole("checkbox", { name: "Shopping cart" }),
  ).toBeChecked();
  await expect(
    p.getByRole("checkbox", { name: "Online payments" }),
  ).toBeChecked();
  await expect(
    p.getByRole("checkbox", { name: "Order tracking" }),
  ).toBeChecked();
  await expect(
    p.getByRole("checkbox", { name: "User authentication" }),
  ).not.toBeChecked();

  // Accept an AI recommendation, edit a feature description, and add a custom feature
  await p.getByRole("checkbox", { name: "User authentication" }).check();
  await p.getByRole("button", { name: "Edit Product catalogue" }).click();
  await p
    .getByLabel("Description")
    .fill("Customers can browse and filter available products.");
  await click(p, "Save feature");
  await expect(
    p.getByText("Customers can browse and filter available products."),
  ).toBeVisible();

  await click(p, "Add custom feature");
  await p.getByLabel("Feature name").fill("Wishlist");
  await p
    .getByLabel("Description")
    .fill("Customers can save items for later.");
  await click(p, "Save feature");
  await expect(p.getByText("Wishlist")).toBeVisible();

  // 2. One-click Create Shareable Link creates guest DB project, QR, WhatsApp, and Live Dashboard
  await click(p, "Create Shareable Link");
  await expect(
    p.getByRole("heading", { name: "Live developer dashboard" }),
  ).toBeVisible({ timeout: 10000 });
  const shareUrl = await p
    .getByLabel("Private link", { exact: true })
    .inputValue({ timeout: 5000 });
  expect(shareUrl).toContain("/review#");
  await expect(p.locator('svg[title="Review QR code"], svg title')).toBeTruthy();
  await expect(p.getByRole("link", { name: "WhatsApp" })).toBeVisible();

  // Guest workspace persists across page refresh
  await p.reload();
  await expect(
    p.getByRole("heading", { name: "Live developer dashboard" }),
  ).toBeVisible({ timeout: 10000 });
  await expect(p.getByText("Guest workspace").first()).toBeVisible();

  // 3. Client opens link on mobile without signing in, swipes, undoes, and submits
  await c.goto(shareUrl);
  await expect(c.locator(".swipeCard")).toBeVisible();
  await expect(c.getByRole("status").last()).toContainText("1 of 6");

  // Swipe / include first feature, exclude second, undo second, include remaining
  await click(c, "Include");
  await expect(c.getByRole("status").last()).toContainText("2 of 6");

  // Live developer dashboard updates automatically without refresh
  await expect(p.getByText("Client review in progress")).toBeVisible({
    timeout: 8000,
  });

  await click(c, "Exclude");
  await click(c, "Undo");
  await click(c, "Exclude");
  for (let i = 0; i < 4; i++) {
    await click(c, "Include");
  }
  await expect(
    c.getByRole("heading", { name: "Review answers" }),
  ).toBeVisible();
  await click(c, "Submit answers");
  await expect(
    c.getByRole("heading", { name: "Answers submitted" }),
  ).toBeVisible();

  // Developer sees final review submitted live and opens Final Project Summary
  await expect(p.getByText("Final review submitted")).toBeVisible({
    timeout: 8000,
  });
  await click(p, "View Final Project Summary");
  await expect(p.getByText(/Client review completed/)).toBeVisible();
  await expect(p.getByText("Start another project")).toBeVisible();

  // Optional registration converts guest workspace without losing data
  await click(p, "Dashboard");
  await click(p, "Sign in to save permanently");
  await click(p, "Create account");
  await p.getByLabel("Email").fill("guestconv" + Date.now() + "@example.org");
  await p.getByLabel("Password", { exact: true }).fill("Example123!");
  await click(p, "Create account");
  await click(p, "Continue");
  await expect(p.getByText("Final review submitted")).toBeVisible({
    timeout: 8000,
  });
  await expect(p.getByText("Temporary guest workspace")).toHaveCount(0);

  expect(
    (await new AxeBuilder({ page: c }).analyze()).violations.map((v) => v.id),
  ).toEqual([]);
  expect(
    (await new AxeBuilder({ page: p }).analyze()).violations.map((v) => v.id),
  ).toEqual([]);
  await c.close();
});

test("Myntra request through joint acknowledgement", async ({
  page: p,
  browser,
}) => {
  const context = await browser.newContext({
    viewport: { width: 390, height: 844 },
  });
  const c = await context.newPage();
  await p.context().grantPermissions(["clipboard-read", "clipboard-write"]);
  await p.goto("/");
  await click(p, "Try an example");
  await click(p, "Generate Features");
  await click(p, "More tools").catch(() => undefined);
  await p.getByRole("button", { name: "Analysis" }).click();
  await p
    .getByRole("button", { name: /^\d+\s*Online payments/ })
    .click({ timeout: 10000 });
  await expect(p.locator("mark")).toHaveText("online payments");
  await click(p, "Back to requirement");
  for (const [width, height] of [
    [1366, 768],
    [1024, 768],
    [390, 844],
    [360, 800],
    [768, 1024],
    [1440, 900],
  ]) {
    await p.setViewportSize({ width, height });
    await p.screenshot({ path: "docs/screens/work-" + width + ".png" });
    expect(
      await p.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(width);
  }
  await click(p, "Copy checklist");
  expect(await p.evaluate(() => navigator.clipboard.readText())).not.toMatch(
    /mobile/i,
  );
  await click(p, "Copy questions");
  expect(await p.evaluate(() => navigator.clipboard.readText())).toContain(
    "Myntra",
  );
  await click(p, "Edit details");
  await p.getByLabel("Title", { exact: true }).fill("Clothing shop");
  await click(p, "Save details");
  await click(p, "Sign in to use an existing account");
  await click(p, "Create account");
  await p.getByLabel("Email").fill("qa" + Date.now() + "@example.org");
  await p.getByLabel("Password", { exact: true }).fill("Example123!");
  await click(p, "Create account");
  await click(p, "Continue");
  await click(p, "Save project");
  await click(p, "Ask the client");
  await p.getByLabel("Base estimate").fill("18000");
  await click(p, "Save estimate");
  await expect(p.locator(".price").first()).toHaveText("₹18,000");
  await click(p, "Add question");
  await p.getByLabel("Question", { exact: true }).fill("Add order tracking?");
  await p
    .getByLabel("Explanation")
    .fill("Customers could check where their order is after dispatch.");
  await p.getByLabel("Additional price").fill("3000");
  await p.getByLabel("Person-days").fill("3");
  await click(p, "Save question");
  await p
    .getByRole("checkbox", { name: "Add order tracking?" })
    .check({ timeout: 5000 });
  await click(p, "Create private link");
  const url = await p
    .getByLabel("Private link", { exact: true })
    .inputValue({ timeout: 5000 });
  await c.goto(url);
  await expect(
    c.getByText("₹1,000 above the budget you shared."),
  ).toBeVisible();
  await c.screenshot({ path: "docs/screens/client.png", fullPage: true });
  for (const [width, height] of [
    [360, 800],
    [768, 1024],
    [1024, 768],
    [1366, 768],
    [1440, 900],
    [844, 390],
    [320, 580],
  ]) {
    await c.setViewportSize({ width, height });
    await c.screenshot({
      path: "docs/screens/card-" + width + ".png",
      fullPage: true,
    });
    expect(
      await c.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(width);
  }
  await c.setViewportSize({ width: 390, height: 844 });
  expect(
    (await new AxeBuilder({ page: c }).analyze()).violations.map((v) => v.id),
  ).toEqual([]);
  await c.context().setOffline(true);
  await click(c, "Include");
  await expect(c.getByRole("button", { name: "Retry" })).toBeVisible();
  await c.context().setOffline(false);
  await click(c, "Retry");
  await expect(p.locator(".budget .price").first()).toHaveText("₹21,000", {
    timeout: 8000,
  });
  await click(c, "Undo");
  await click(c, "Decide later");
  await expect(c.locator(".price")).toHaveText("₹18,000");
  await c.reload();
  await expect(c.getByText("Deferred")).toBeVisible();
  await click(c, "Submit answers");
  await expect(p.getByText("Review submitted")).toBeVisible({ timeout: 8000 });
  await click(p, "Discussion");
  await p
    .getByLabel("Message", { exact: true })
    .fill("Keep launch within the original budget?");
  await click(p, "Post to discussion");
  await c
    .getByRole("button", { name: /Discussion.*1/ })
    .click({ timeout: 10000 });
  await expect(
    c.getByText("Keep launch within the original budget?"),
  ).toBeVisible();
  await click(p, "Analysis");
  const decisions = p.locator(".decisions details");
  for (let i = 0; i < (await decisions.count()); i++) {
    const el = decisions.nth(i);
    await el.locator("summary").click();
    if (await el.locator("select").count())
      await el.locator("select").selectOption("Exclude");
    else await el.locator("input").fill("Resolved in call " + i);
    const response = p.waitForResponse((r) => r.url().endsWith("requirements"));
    await el.getByRole("button", { name: "Record answer" }).click();
    expect((await response).ok()).toBeTruthy();
  }
  await click(p, "Brief");
  const download = p.waitForEvent("download");
  await p.getByText("Markdown", { exact: true }).click();
  expect((await download).suggestedFilename()).toBe("brief.md");
  await p.emulateMedia({ media: "print" });
  await expect(p.locator(".workspaceTop")).toBeHidden();
  await p.pdf({ path: "test-results/brief.pdf" });
  await p.emulateMedia({ media: "screen" });
  await click(p, "Send version for approval");
  await click(p, "Confirm version 1");
  await click(c, "Confirm version 1");
  await expect(c.getByText(/Client link acknowledged version 1/)).toBeVisible();
  await expect(p.getByText(/Client link acknowledged version 1/)).toBeVisible({
    timeout: 8000,
  });
  await click(p, "History");
  await p.getByLabel("Later client message").fill("Please add a mobile app.");
  await click(p, "Compare changes");
  await expect(
    p.getByText(/Earlier · Don't include a mobile application/),
  ).toBeVisible();
  await click(p, "Add as proposal");
  await click(p, "Review");
  await p.getByLabel("Base estimate").fill("19000");
  await click(p, "Save estimate");
  await expect(c.getByText(/Terms changed/)).toBeVisible({ timeout: 8000 });
  await click(p, "Revoke link");
  await expect(c.getByText(/Review unavailable|revoked/).first()).toBeVisible({
    timeout: 8000,
  });
  await click(p, "History");
  await p.getByText("Review this change only").click();
  await p.getByLabel("Additional cost").fill("2000");
  await p.getByLabel("Additional person-days").fill("2");
  await click(p, "Create change review");
  const changeLink = await p.getByLabel("Change review link").inputValue();
  await c.goto("about:blank");
  await c.goto(changeLink);
  await expect(
    c.getByRole("heading", { name: /Please add a mobile app/ }),
  ).toBeVisible();
  await expect(c.getByText("Add order tracking?")).toHaveCount(0);
  await expect(c.getByText(/above the budget you shared/)).toBeVisible();
  await click(c, "Exclude");
  await click(c, "Submit answers");
  await expect(c.getByText("Answers submitted")).toBeVisible();
  await expect(p.getByText(/Client link acknowledged version 1/)).toBeVisible();
  await c.close();
  const axe = await new AxeBuilder({ page: p }).analyze();
  expect(
    axe.violations.map((v) => [v.id, v.nodes.map((n) => n.target)]),
  ).toEqual([]);
});
