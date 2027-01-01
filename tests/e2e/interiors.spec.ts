import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

test("workspace pages fit phone and desktop with the paper theme", async ({
  page,
}) => {
  const email = "preview" + Date.now() + "@example.org";
  const api = page.request;
  const path = "/api/v1/";
  const capture = async (route: string, name: string, selector: string) => {
    await page.goto(route);
    await page.locator(selector).first().waitFor({ timeout: 12000 });
    await page.evaluate(() => document.fonts.ready);
    for (const width of [1440, 390, 320]) {
      await page.setViewportSize({ width, height: width === 1440 ? 900 : 844 });
      await page.evaluate(() => window.scrollTo(0, 0));
      if (width !== 320)
        await page.screenshot({
          path: "docs/screens/" + name + "-" + width + ".png",
        });
      const size = await page.evaluate(
        () => document.documentElement.scrollWidth,
      );
      expect.soft(size, name + " at " + width).toBeLessThanOrEqual(width);
    }
  };
  await capture("/login", "login", "input[name=email]");
  await capture("/register", "register", "input[name=email]");
  await capture("/reset", "recovery", "input[name=code]");
  const auth = await api.post(path + "auth/register", {
    data: { email, password: "examplePass123!" },
  });
  expect(auth.ok()).toBeTruthy();
  await capture("/dashboard", "empty", ".empty");
  await capture("/settings", "settings", ".settingsPanel");
  await capture("/projects/new", "composer", ".signed");
  const draft = await (
    await api.post(path + "analyze", {
      data: {
        title: "Clothing shop",
        client: "Sample client",
        text: "Build a modern clothing e-commerce website with online payments. My budget is ₹20,000. I will provide the product photos.",
      },
    })
  ).json();
  draft.base = 1800000;
  const project = await (
    await api.post(path + "projects", {
      data: { rev: 0, key: crypto.randomUUID(), draft },
    })
  ).json();
  const url = "/projects/" + project.id + "/";
  await capture("/projects", "queue", ".queue");
  await capture("/reviews", "reviews", ".noResults");
  await capture("/discussions", "discussions", ".noResults");
  for (const [name, selector] of [
    ["features", ".split"],
    ["dashboard", ".split"],
    ["analysis", ".draft"],
    ["review", ".split"],
    ["discussions", ".document"],
    ["brief", ".brief"],
    ["versions", ".historyLayout"],
  ]) {
    await capture(url + name, "project-" + name, selector);
    if (name === "brief") {
      await page.emulateMedia({ media: "print" });
      expect(
        await page.evaluate(
          () => getComputedStyle(document.body, "::before").content,
        ),
      ).toBe("none");
      await page.emulateMedia({ media: "screen" });
    }
  }
  await page.setViewportSize({ width: 1366, height: 768 });
  await page.goto(url + "analysis");
  await page.locator(".draft").waitFor();
  const violations = (await new AxeBuilder({ page }).analyze()).violations;
  expect
    .soft(violations.map((v) => [v.id, v.nodes.map((n) => n.target)]))
    .toEqual([]);
  await page.getByRole("button", { name: "Edit details" }).click();
  await page
    .getByLabel("Title", { exact: true })
    .fill("Long project name ".repeat(10));
  await page.getByRole("button", { name: "Save details" }).click();
  await expect(page.locator(".workspaceTop h1")).toContainText(
    "Long project name",
  );
  await page.setViewportSize({ width: 320, height: 680 });
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(320);
});
