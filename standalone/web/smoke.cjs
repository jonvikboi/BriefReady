const { chromium } = require("playwright");
(async () => {
  let b = await chromium.launch({ executablePath: process.env.CHROME_PATH }),
    ctx = await b.newContext({ viewport: { width: 1300, height: 850 } }),
    p = await ctx.newPage();
  for (let ev of ["pageerror", "console"])
    p.on(ev, (e) => console.log(String(e).slice(0, 220)));
  p.setDefaultTimeout(4000);
  let click = (a, t = p) =>
      t.getByRole("button", { name: a, exact: true }).first().click(),
    shot = (name, t = p) => t.screenshot({ path: name + ".png" });
  await p.goto(process.env.BR_URL || "http://127.0.0.1:8000");
  await p.waitForTimeout(600);
  await shot("home");
  await click("Online store");
  await click("Analyse request");
  await p.waitForTimeout(500);
  await shot("workspace");
  await click("Edit pricing & notes");
  await p.getByLabel("Base estimate").fill("18000");
  await click("Save settings");
  await click("Edit Order tracking");
  await p.getByLabel("Added cost").fill("3000");
  await click("Save item");
  await click("Share review");
  await click("Create 24h link");
  let url = await p.getByText("Open review").getAttribute("href");
  let r = await b.newPage();
  r.on("pageerror", console.log);
  await r.setViewportSize({ width: 390, height: 800 });
  await r.goto(url);
  await r.waitForTimeout(600);
  await shot("mobile", r);
  await click("Summary", r);
  await r
    .locator(".project")
    .filter({ hasText: "Add order tracking" })
    .locator("button")
    .click();
  await click("Yes", r);
  await r.getByText("₹21,000", { exact: true }).waitFor({ timeout: 3000 });
  await click("Undo", r);
  await click("No", r);
  await r.getByText("₹18,000", { exact: true }).first().waitFor();
  await r.waitForTimeout(400);
  await shot("after", r);
  console.log("OK");
  await b.close();
})().catch((e) => {
  console.log(e);
  process.exit(1);
});
