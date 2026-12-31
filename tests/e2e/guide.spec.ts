import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
test("explore scope examples without submitting", async ({ page }) => {
  await page.setViewportSize({ width: 1920, height: 1024 });
  await page.goto("/");
  await page.getByLabel("Client request").waitFor();
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: "docs/screens/entry-1920.png" });
  await page.getByRole("button", { name: "modern", exact: true }).click();
  await expect(
    page.getByText("Which examples capture the look you want?"),
  ).toBeVisible();
  await page.getByRole("link", { name: "How it works" }).click();
  await page.getByRole("button", { name: /Ask the right questions/ }).click();
  await expect(page.getByText(/What date do you need the shop/)).toBeVisible();
  await page.getByRole("button", { name: /Show the cost/ }).click();
  await page.getByLabel(/Include tracking/).check();
  await expect(page.getByText("₹21,000")).toBeVisible();
  await expect(page.getByLabel("Client request")).toBeEmpty();
  const violations = (await new AxeBuilder({ page }).analyze()).violations;
  expect(violations.map((x) => [x.id, x.nodes.map((n) => n.target)])).toEqual(
    [],
  );
  await page.getByRole("button", { name: "Load the full request" }).click();
  await expect(page.getByLabel("Client request")).toHaveValue(/Myntra/);
});
