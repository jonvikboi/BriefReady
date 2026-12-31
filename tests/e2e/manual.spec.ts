import { test, expect } from "@playwright/test";
test("manual guest, keyboard edit, denied clipboard and print safety", async ({
  page,
}) => {
  await page.addInitScript(() =>
    Object.defineProperty(navigator, "clipboard", { value: undefined }),
  );
  await page.goto("/");
  await page.getByLabel("Client request").fill("Private source 91-TEST");
  await page.getByText("Use manual mode").click();
  await page.getByText("Create manual draft").click();
  await page.getByText("Add requirement").click();
  await page.getByLabel("Title", { exact: true }).fill("A public home page");
  await page.getByLabel("Classification").selectOption("Confirmed");
  await page.getByLabel("Title", { exact: true }).press("Enter");
  await page.getByRole("button", { name: "Edit A public home page" }).click();
  await page.keyboard.press("Escape");
  await page.getByRole("button", { name: "Copy checklist" }).click();
  await expect(page.getByLabel("Text to copy")).toHaveValue(/public home page/);
  await page.keyboard.press("Escape");
  await page.locator("nav").getByText("Brief", { exact: true }).click();
  await expect(page.locator("article")).not.toContainText("91-TEST");
});
test("new account, recovery and dashboard", async ({ page }) => {
  const email = "local" + Date.now() + "@example.org";
  await page.goto("/register");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password", { exact: true }).fill("password123");
  await page.getByRole("button", { name: "Create account" }).click();
  const code = await page.locator("code").innerText();
  await page.getByText("Continue").click();
  await expect(page.getByText("Paste your first request")).toBeVisible();
  await page.getByText("Sign out").click();
  await page.getByText("Sign in", { exact: true }).click();
  await page.getByText("Forgot password?").click();
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Recovery code").fill(code);
  await page.getByLabel("New password").fill("second123");
  await page.getByRole("button", { name: "Reset password" }).click();
  await expect(page.locator("code")).not.toHaveText(code);
  await page.getByText("Continue").click();
  await page.getByText("New project").click();
  await expect(page.getByLabel("Client request")).toBeEmpty();
});
