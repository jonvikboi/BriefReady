import { test, expect } from "@playwright/test";

test("practice deck handles both grip directions, undo and replay without storing a project", async ({
  page,
}, info) => {
  await page.goto("/swipe");
  const card = page.locator(".swipeCard");
  await expect(card).toContainText("Add order tracking?");
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({
    path: info.outputPath("practice.png"),
    fullPage: true,
  });
  for (const dy of [-90, 90]) {
    const grip = (await card.locator(".handle").boundingBox())!;
    const x = grip.x + grip.width / 2,
      y = grip.y + grip.height / 2;
    await page.mouse.move(x, y);
    await page.mouse.down();
    await page.mouse.move(x, y + dy, { steps: 5 });
    await page.mouse.up();
    await expect(card).toContainText(
      dy < 0 ? "Offer gift wrapping?" : "Add a wishlist?",
    );
  }
  await card.press("ArrowRight");
  await expect(page.getByText("Your example brief")).toBeVisible();
  await expect(page.getByText("Discuss", { exact: true })).toBeVisible();
  await expect(page.getByText("Deferred", { exact: true })).toBeVisible();
  await expect(page.locator(".price")).toHaveText("₹20,000");
  await page.getByText("Undo", { exact: true }).click();
  await card.getByRole("button", { name: "Exclude" }).click();
  await page.getByText("Try again").click();
  await expect(card).toContainText("Add order tracking?");
  await page.setViewportSize({ width: 640, height: 400 });
  await page.evaluate(() => {
    document.documentElement.style.fontSize = "200%";
  });
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(640);
});

test("touch, mouse and keyboard review the same deck without committing a drag early", async ({
  page,
  browser,
}, info) => {
  const api = page.request;
  await api.post("/api/v1/auth/register", {
    data: {
      email: "deck" + Date.now() + "@example.org",
      password: "ExamplePass123!",
    },
  });
  const draft = {
    title: "Clothing shop",
    base: 1800000,
    budget: 2000000,
    cards: [
      {
        id: "tracking",
        kind: "binary",
        group: "Delivery",
        question: "Add order tracking?",
        reason: "Customers could check where their order is after dispatch.",
        price: 300000,
        days: 3,
      },
      {
        id: "gift",
        kind: "binary",
        group: "Checkout",
        question: "Offer gift wrapping?",
        price: 100000,
        days: 1,
      },
      {
        id: "returns",
        kind: "binary",
        group: "Orders",
        question: "Add a returns portal?",
        price: 200000,
        days: 2,
      },
    ],
  };
  const p = await (
    await api.post("/api/v1/projects", {
      data: { draft, rev: 0, key: crypto.randomUUID() },
    })
  ).json();
  const path = "/api/v1/projects/" + p.id;
  const review = await (
    await api.post(path + "/reviews", {
      data: {
        rev: p.rev,
        key: crypto.randomUUID(),
        ids: draft.cards.map((c) => c.id),
      },
    })
  ).json();
  const client = await browser.newPage({
    hasTouch: true,
    isMobile: true,
    viewport: { width: 390, height: 844 },
    reducedMotion: "no-preference",
  });
  await client.goto("/review#" + review.token);
  const card = client.locator(".swipeCard");
  await expect(card).toBeVisible();
  await client.evaluate(() => document.fonts.ready);
  await client.screenshot({ path: info.outputPath("phone.png") });
  const session = await client.context().newCDPSession(client);
  const box = (await card.boundingBox())!;
  const x = box.x + box.width / 2,
    y = box.y + 120;
  const touch = (type: "touchStart" | "touchMove" | "touchEnd", dx = 0) =>
    session.send("Input.dispatchTouchEvent", {
      type,
      touchPoints: type === "touchEnd" ? [] : [{ x: x + dx, y }],
    });
  await touch("touchStart");
  await touch("touchMove", 20);
  await touch("touchEnd");
  await expect(card).toContainText("Add order tracking?");
  await touch("touchStart");
  await touch("touchMove", 120);
  await expect(card.locator(".swipeStamp")).toHaveText("Include");
  expect((await (await api.get(path)).json()).draft.answers).toEqual({});
  await touch("touchEnd");
  await expect(card).toContainText("Offer gift wrapping?");
  const desktop = await browser.newPage({
    viewport: { width: 1366, height: 768 },
    reducedMotion: "no-preference",
  });
  await desktop.goto("/review#" + review.token);
  const next = desktop.locator(".swipeCard");
  await expect(next).toContainText("Offer gift wrapping?");
  const rect = (await next.boundingBox())!;
  const mouse = desktop.mouse;
  await mouse.move(rect.x + rect.width / 2, rect.y + 110);
  await mouse.down();
  await mouse.move(rect.x + 20, rect.y + 110, { steps: 8 });
  await expect(next.locator(".swipeStamp")).toHaveText("Exclude");
  await desktop.screenshot({ path: info.outputPath("desktop-drag.png") });
  await mouse.up();
  await expect(next).toContainText("Add a returns portal?");
  await next.press("ArrowLeft");
  await expect(
    desktop.getByText("Review answers", { exact: true }),
  ).toBeVisible();
  await expect(desktop.locator(".price")).toHaveText("₹21,000");
  await desktop.getByRole("button", { name: "Undo" }).click();
  await expect(next).toContainText("Add a returns portal?");
  await client.close();
  await desktop.close();
});
