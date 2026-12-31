import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
test("entry sizes", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Client request").waitFor();
  await page.evaluate(() => document.fonts.ready);
  for (const [width, height] of [
    [360, 800],
    [390, 844],
    [768, 1024],
    [1024, 768],
    [1366, 768],
    [1440, 900],
    [800, 390],
    [320, 650],
  ]) {
    await page.setViewportSize({ width, height });
    await page.screenshot({
      path: "docs/screens/entry-" + width + ".png",
      fullPage: true,
    });
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(width);
  }
  const violations = (await new AxeBuilder({ page }).analyze()).violations;
  expect(violations.map((x) => [x.id, x.nodes.map((n) => n.target)])).toEqual(
    [],
  );
});
