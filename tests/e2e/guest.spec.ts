import { test, expect } from "@playwright/test";

test("guest can save a draft and share a private review without signup", async ({
  page,
  browser,
}) => {
  await page.goto("/");
  const click = (name: string) =>
    page.getByRole("button", { name, exact: true }).first().click();
  await click("Try an example");
  await click("Generate Features");
  await click("Create Shareable Link");
  await expect(page).toHaveURL(/\/projects\/[^/]+\/dashboard$/);
  await expect(page.getByText("Live developer dashboard")).toBeVisible();
  await page.reload();
  const link = await page
    .getByLabel("Private link", { exact: true })
    .inputValue();
  const client = await browser.newPage();
  await client.goto(link);
  await expect(client.locator(".portal")).toBeVisible();
  await client.close();
});

test("Save project starts a guest session with workspace navigation", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Try an example", exact: true }).first().click();
  await page.getByRole("button", { name: "Generate Features", exact: true }).first().click();
  await page.getByRole("button", { name: "Analysis", exact: true }).first().click();
  await page.getByRole("button", { name: "Save project", exact: true }).first().click();
  await expect(page).toHaveURL(/\/projects\/[^/]+\/analysis$/);
  await expect(page.getByText(/Guest workspace/).first()).toBeVisible();
  for (const name of [
    "Features",
    "Dashboard",
    "Review",
    "Discussion",
    "Brief",
    "History",
    "Budget",
    "Team",
  ]) {
    await page
      .getByRole("navigation")
      .getByRole("button", { name, exact: true })
      .click();
    await expect(
      page.getByRole("navigation").getByRole("button", { name, exact: true }),
    ).toHaveAttribute("aria-pressed", "true");
  }
});
