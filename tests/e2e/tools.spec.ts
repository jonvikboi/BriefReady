import { test, expect } from "@playwright/test";

test("profile, budget comparison and live team permissions", async ({
  page,
  browser,
}) => {
  const peer = await browser.newPage();
  const stamp = Date.now();
  const email = "peer" + stamp + "@example.org";
  for (const [context, address] of [
    [page, "owner" + stamp + "@example.org"],
    [peer, email],
  ] as const) {
    const response = await context.request.post("/api/v1/auth/register", {
      data: { email: address, password: "ExamplePass123!" },
    });
    expect(response.ok()).toBeTruthy();
  }
  await page.goto("/settings");
  await page.getByLabel("Full name").fill("Example Developer");
  await page.getByText("Save profile").click();
  await expect(page.getByText("Profile saved")).toBeVisible();
  await page.reload();
  await expect(page.getByLabel("Full name")).toHaveValue("Example Developer");
  const draft = await (
    await page.request.post("/api/v1/analyze", {
      data: {
        title: "Store",
        text: "Please build an online store for my clothing business.",
      },
    })
  ).json();
  draft.base = 1800000;
  draft.cards = [
    { kind: "binary", question: "Include tracking?", price: 300000 },
  ];
  draft.answers = {};
  const project = await (
    await page.request.post("/api/v1/projects", {
      data: { draft, rev: 0, key: crypto.randomUUID() },
    })
  ).json();
  expect(project.role).toBe("owner");
  const url = "/projects/" + project.id;
  await page.goto(url + "/planner");
  await page.getByLabel("Budget limit").fill("20000");
  await page.getByLabel("Required").check();
  await page.getByText("Compare options").click();
  await expect(page.getByText(/exceeds the budget limit/)).toBeVisible({
    timeout: 15000,
  });
  await page.getByLabel("Budget limit").fill("22000");
  await page.getByText("Compare options").click();
  await expect(page.getByText("Recommended scope")).toBeVisible();
  expect((await (await page.request.get("/api/v1" + url)).json()).rev).toBe(
    project.rev,
  );
  await page.getByRole("button", { name: "Team" }).click();
  await page.getByLabel("Collaborator email").fill(email);
  await page.getByText("Grant access").click();
  const role = page.getByLabel("Role for " + email);
  await expect(role).toHaveValue("viewer");
  await peer.goto(url + "/analysis");
  await expect(peer.getByText("View only")).toBeVisible();
  await expect(peer.getByText("Send version for approval")).toHaveCount(0);
  await role.selectOption("editor");
  await expect(peer.getByText("Ask the client")).toBeVisible({
    timeout: 10000,
  });
  page.once("dialog", (dialog) => dialog.accept());
  await page.getByRole("button", { name: "Remove", exact: true }).click();
  await expect(role).toHaveCount(0);
  await expect(peer.getByText("Sign in", { exact: true })).toBeVisible({
    timeout: 10000,
  });
  await peer.close();
});

test("preview keeps dependent edits and undo local, even when a child is listed first", async ({
  page,
}) => {
  const api = page.request;
  const email = "preview-flow" + Date.now() + "@example.org";
  await api.post("/api/v1/auth/register", {
    data: { email, password: "ExamplePass123!" },
  });
  const draft = {
    title: "Delivery",
    base: 1800000,
    budget: 2000000,
    cards: [
      {
        id: "carrier",
        kind: "binary",
        question: "Add a courier?",
        parent: "tracking",
        price: 50000,
      },
      {
        id: "tracking",
        kind: "binary",
        question: "Track orders?",
        price: 300000,
      },
    ],
  };
  const p = await (
    await api.post("/api/v1/projects", {
      data: { draft, rev: 0, key: crypto.randomUUID() },
    })
  ).json();
  await page.goto("/projects/" + p.id + "/review");
  await page.getByRole("checkbox", { name: "Track orders?" }).check();
  await page.getByRole("checkbox", { name: "Add a courier?" }).check();
  const preview = page.locator(".review");
  const action = (name: string) =>
    preview.getByRole("button", { name, exact: true }).click({ timeout: 8000 });
  await action("Include");
  await expect(
    preview.getByRole("heading", { name: "Add a courier?" }),
  ).toBeVisible();
  await action("Include");
  await expect(preview.locator(".price")).toHaveText("₹21,500");
  await preview
    .locator(".questionRow")
    .filter({ hasText: "Track orders?" })
    .getByText("Edit")
    .click();
  await action("Exclude");
  await expect(preview.locator(".price")).toHaveText("₹18,000");
  await action("Undo");
  await expect(preview.locator(".price")).toHaveText("₹21,500");
  const persisted = await (await api.get("/api/v1/projects/" + p.id)).json();
  expect(persisted.draft.answers).toEqual({});
  expect(persisted.rev).toBe(p.rev);
});
