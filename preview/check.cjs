// Drives the running preview the way a person would and checks what the screens say.
// Needs Playwright: npm i --no-save playwright. Then: npm run preview, and in another terminal: npm run test:screens
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const shots = process.env.SHOTS;

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 900, height: 660 }, deviceScaleFactor: 1.5 });
  const problems = [];
  page.on("console", (m) => ["error", "warning"].includes(m.type()) && problems.push(m.text().slice(0, 400)));
  page.on("pageerror", (e) => problems.push(e.message));
  const deck = page.locator("#deck"), lab = page.locator("#lab");
  const shot = async (name) => { if (shots) { await page.waitForTimeout(250); await deck.screenshot({ path: `${shots}/${name}.png` }); } };
  const see = (text) => deck.getByText(text).first().waitFor({ timeout: 8000 });
  const press = (name, exact = true) => deck.getByRole("button", { name, exact }).first().click();
  const launch = (id) => page.evaluate((a) => window.demo ? window.demo.answer("/launch/get", [a]) : fetch("/launch/get", { method: "POST", headers: { "X-Preview": "1" }, body: JSON.stringify([a]) }).then((r) => r.json()).then((r) => r.ok), id);
  const step = async (name, fn) => { await fn(); console.log("ok  " + name); };
  await page.goto(process.env.PREVIEW_URL ?? "http://localhost:8088/?view=small");
  await see("Nothing to apply");

  await step("choose a game and a setup, download and apply", async () => {
    await press("Change game", false); await shot("1-choose-game");
    await press("Cyberpunk 2077", false);
    await press("Next: Upscaler"); await press("Next: Upscaler"); await press("Next: Frame generation");
    await see("OptiScaler + HelixSR"); await shot("2-chosen");
    await press("Download and apply"); await see(/Downloading/); await shot("3-downloading");
    await see("All set. You can open the game."); await shot("4-applied");
    assert.equal(await launch("1091500"), 'WINEDLLOVERRIDES="dxgi=n,b" ~/.local/bin/mako-run %command%');
  });
  await step("tabs show icons when names no longer fit", async () =>
    assert.equal(await deck.locator(".afg-tabs").first().getAttribute("data-names"), "false"));
  await step("OptiScaler settings, names kept while they fit", async () => {
    await press("OptiScaler"); await see("Output"); await shot("5-optiscaler");
    assert.equal(await deck.locator(".afg-plain").getAttribute("data-names"), "true");
    await press("Picture"); await deck.locator(".afg-setting", { hasText: "FPS overlay" }).getByRole("button", { name: "On" }).click();
    await deck.locator(".afg-setting", { hasText: "FPS overlay" }).locator('[aria-pressed="true"]', { hasText: "On" }).waitFor();
  });
  await step("MAKO's own panel works inside ours", async () => {
    await press("MAKO"); await deck.locator(".afg-mako").getByRole("tablist").first().waitFor(); await shot("6-mako");
  });
  await step("L1 and R1 change tabs", async () => {
    await press("This game"); await page.keyboard.press("e"); await see("Output");
    await page.keyboard.press("q"); await see("Restore original");
  });
  await step("an open game is locked", async () => {
    await lab.locator("#open").selectOption("1091500"); await see("This game is open. Close it to switch tools."); await shot("7-open");
    assert.ok(await deck.getByRole("button", { name: "Restore original" }).isDisabled());
    assert.equal(await deck.getByText("You can open the game").count(), 0);
    await lab.locator("#open").selectOption("");
  });
  await step("updates are found and reach the game", async () => {
    await press("Tools"); await see("Everything is up to date"); await lab.getByRole("button", { name: "Publish tool updates" }).click();
    await press("Check for updates"); await see("2 updates available"); await shot("8-updates");
    await press("Update all"); await see("Everything is up to date"); await see("Up to date, also in Cyberpunk 2077"); await shot("9-updated");
  });
  await step("full screen: games, one game, tools", async () => {
    await press("Open full screen"); await press("Games"); await see("Your games"); await shot("10-games");
    await press("Cyberpunk 2077", false); await see("Your setup"); await shot("11-game");
    await press("Games"); await press("Forza Horizon 5", false); await see("Has anti-cheat. Changing"); await shot("12-anticheat");
    await press("OptiScaler"); await shot("13-optiscaler-full"); await press("MAKO"); await shot("14-mako-full"); await press("Tools"); await shot("15-tools");
  });
  await step("a game update that removes files is noticed and repaired", async () => {
    await lab.getByRole("button", { name: "Game update breaks files" }).click();
    await press("Games"); await press("Cyberpunk 2077", false); await see("A game update replaced files. Apply it again"); await shot("16-damaged");
    await press("Apply again"); await see("All set. You can open the game.");
  });
  await step("removing a tool restores its games first", async () => {
    await press("Tools"); await deck.locator(".afg-card", { hasText: "OptiScaler" }).getByRole("button", { name: "Remove" }).first().click();
    await shot("17-remove"); await press("Restore 1 game and remove"); await see("Not installed, 55 MB");
    assert.equal(await launch("1091500"), "");
  });
  await step("without internet the game stays as it was", async () => {
    await lab.getByRole("checkbox").check(); await press("This game");
    await press("OptiScaler Will be", false); await press("Download and apply"); await see("Could not reach GitHub."); await shot("18-offline");
    await lab.getByRole("checkbox").uncheck();
  });
  await browser.close();
  assert.deepEqual(problems, [], "the browser console has errors");
  console.log("ok  no errors in the console");
})().catch((e) => { console.error(e); process.exit(1); });
