import { test, expect } from "@playwright/test";

test("guest can save a draft and share a private review without signup", async ({
  page,
  browser,
}) => {
  await page.goto("/");
  const click = (name: string) =>
    page.getByRole("button", { name, exact: true }).first().click();
  await click("Try an example");
  await click("Analyse request");
  await click("Review as guest");
  await expect(page).toHaveURL(/\/projects\/[^/]+\/review$/);
  await expect(page.getByText("Prepare review")).toBeVisible();
  await page.reload();
  await page.locator(".questionRow input[type=checkbox]").first().check();
  await click("Create private link");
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
  for (const name of ["Try an example", "Analyse request", "Save project"]) {
    await page.getByRole("button", { name, exact: true }).first().click();
  }
  await expect(page).toHaveURL(/\/projects\/[^/]+\/analysis$/);
  await expect(page.getByText(/Guest workspace/)).toBeVisible();
  for (const name of [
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
