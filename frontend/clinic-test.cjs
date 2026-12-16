const { chromium } = require("playwright-core");
const assert = require("node:assert/strict");
const url = "http://127.0.0.1:" + process.argv[2];
const btn = (p, name) => p.getByRole("button", { name, exact: true }).first();
const nav = (p, name) => p.getByTitle(name, { exact: true }).click();
const shots = process.env.CLINIC_SCREENSHOTS;
const shot = async (p, name) => {
  if (!shots) return;
  await p.evaluate(() => document.fonts.ready);
  await p.mouse.move(0, 0);
  await p.screenshot({
    path: shots + "/" + name + ".png",
    fullPage: name !== "evidence",
    animations: "disabled",
  });
};
const errors = [];
async function create(b, name, code) {
  const p = await b.newPage({ viewport: { width: 1400, height: 960 } });
  p.setDefaultTimeout(12000);
  p.on("pageerror", (e) => errors.push(e.message));
  p.on("response", (r) => {
    if (r.status() >= 400) errors.push(r.url() + " " + r.status());
  });
  await p.goto(url);
  await p.locator(".row").first().waitFor({ timeout: 45000 });
  if (!code) await shot(p, "dashboard");
  await btn(p, "Sign in").click();
  const mode = code ? "Join clinic" : "Create clinic";
  await btn(p, mode).click();
  for (const [key, val] of Object.entries({
    name,
    login: name,
    password: "local-only-synthetic",
    ...(code ? { invite: code } : { clinic: "Lakeview Clinic" }),
  })) {
    await p.locator("input[name=" + key + "]").fill(val);
  }
  await p.locator(".account form button").click();
  await p.locator(".clinicstrip").waitFor();
  return p;
}
(async () => {
  const b = await chromium.launch({ channel: "chrome", headless: true });
  try {
    const owner = await create(b, "Alex");
    await btn(owner, "Account").click();
    await btn(owner, "Invite reviewer").click();
    const code = await owner.locator(".account code").innerText();
    const reviewer = await create(b, "Taylor", code);
    console.log("Owner registration and reviewer invitation passed");
    await nav(owner, "Report analysis");
    for (const [label, date] of [
      ["Baseline measurements", "2026-01-02"],
      ["Follow-up measurements", "2026-02-02"],
    ]) {
      await owner.getByPlaceholder("e.g. CASE-12").fill("CASE-12");
      await owner.locator("input[type=date]").fill(date);
      await btn(owner, label).click();
      if (label === "Baseline measurements") await shot(owner, "report");
      await btn(owner, "Search references").click();
      await owner
        .getByText("Extracted measurements", { exact: false })
        .waitFor();
      assert.equal(await owner.locator("dialog tbody tr").count(), 2);
      if (label === "Baseline measurements") await shot(owner, "evidence");
      await btn(owner, "Close").click();
    }
    await owner.reload();
    await owner.locator(".clinicstrip").waitFor();
    await nav(owner, "Compare");
    await owner.locator(".pair select").first().selectOption({ index: 1 });
    await owner.locator(".pair select").last().selectOption({ index: 1 });
    await btn(owner, "Compare results").click();
    await owner.getByText("+0.2 percentage points").waitFor();
    await shot(owner, "compare");
    console.log("Report persistence and chronological comparison passed");
    await nav(owner, "History");
    await owner.locator(".row").first().click();
    await btn(owner, "Save reference").click();
    async function decide(p, label, value) {
      await p.locator("dialog textarea").fill(value);
      await btn(p, label).click();
    }
    await decide(
      owner,
      "Submit for review",
      "Sample thyroid and A1C review [1].",
    );
    await owner.getByText("Waiting for an independent reviewer.").waitFor();
    await btn(owner, "Close").click();
    await nav(reviewer, "Review queue");
    await reviewer.locator(".row").first().click();
    await decide(reviewer, "Return for edits", "Please refine the summary.");
    await reviewer.getByText("Review · Returned").waitFor();
    await btn(reviewer, "Close").click();
    await nav(owner, "Review queue");
    await owner.locator(".tabs button").last().waitFor();
    await owner.getByText("Returned (1)").click();
    await owner.locator(".row").first().click();
    await decide(owner, "Submit for review", "Revised sample review [1].");
    await owner.getByText("Waiting for an independent reviewer.").waitFor();
    await btn(owner, "Close").click();
    await btn(reviewer, "Refresh").click();
    await reviewer.locator(".row").first().click();
    await decide(reviewer, "Approve summary", "Checked supporting excerpt.");
    await btn(reviewer, "Export approved record").waitFor();
    const [download] = await Promise.all([
      reviewer.waitForEvent("download"),
      btn(reviewer, "Export approved record").click(),
    ]);
    const file = JSON.parse(
      require("node:fs").readFileSync(await download.path(), "utf8"),
    );
    assert.equal(file.approvedText, "Revised sample review [1].");
    assert.equal(file.record.events.length, 5);
    console.log(
      "Return, revision, independent approval and verified export passed",
    );
    await btn(reviewer, "Close").click();
    await reviewer.getByText("Approved (1)").click();
    await shot(reviewer, "queue");
    await reviewer.setViewportSize({ width: 390, height: 844 });
    assert.equal(await reviewer.evaluate(() => document.body.scrollWidth), 390);
    await shot(reviewer, "mobilequeue");
    await nav(owner, "Settings");
    await btn(owner, "Sign out").click();
    await btn(owner, "Sign in").waitFor();
    await owner.locator(".row").first().waitFor();
    await btn(owner, "Sign in").click();
    await owner.locator("input[name=login]").fill("Alex");
    await owner.locator("input[name=password]").fill("local-only-synthetic");
    await owner.locator(".account form button").click();
    await owner.locator(".clinicstrip").waitFor();
    await nav(owner, "Saved");
    await owner.locator(".refrow").first().waitFor();
    assert.deepEqual(errors, []);
    console.log("Re-login, saved references, browser and mobile checks passed");
  } catch (e) {
    for (const c of b.contexts())
      for (const p of c.pages())
        console.log((await p.locator("body").innerText()).slice(-700));
    throw e;
  } finally {
    await b.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
