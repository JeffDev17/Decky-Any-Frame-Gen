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
  /** Right after a touch the switch has its own colours, not the grey Steam gives a touched button. */
  const solid = async (row) => {
    const paint = (on) => row.locator(`[aria-pressed="${on}"]`).first().evaluate((n) => { const c = getComputedStyle(n); return [c.backgroundImage, c.backgroundColor, c.color].join(" "); });
    assert.match(await paint(true), /rgb\(122, 240, 166\).*rgb\(4, 32, 15\)$/); assert.match(await paint(false), /rgb\(20, 35, 27\) rgb\(220, 235, 226\)$/);
  };
  const step = async (name, fn) => { await fn(); console.log("ok  " + name); };
  await page.goto(process.env.PREVIEW_URL ?? "http://localhost:8088/?view=small");
  await see("Set it up for me");

  await step("what was already on the Deck is shown first", async () => {
    await see("Already on your Deck"); await see("3 games set up outside this plugin"); await shot("0-welcome");
    await press("Not now"); await deck.getByText("Already on your Deck").waitFor({ state: "detached" });
  });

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
    await press("OptiScaler"); await see("Sharpness"); assert.equal(await deck.getByText("Output", { exact: true }).count(), 0); // HelixSR draws the picture
    await shot("5-optiscaler");
    assert.equal(await deck.locator(".afg-plain").getAttribute("data-names"), "true");
    await press("Picture"); await deck.locator(".afg-setting", { hasText: "FPS overlay" }).getByRole("button", { name: "On" }).click();
    await deck.locator(".afg-setting", { hasText: "FPS overlay" }).locator('[aria-pressed="true"]', { hasText: "On" }).waitFor();
    await solid(deck.locator(".afg-setting", { hasText: "FPS overlay" })); await shot("5-touched");
  });
  await step("MAKO's own panel works inside ours", async () => {
    await press("MAKO"); await deck.locator(".afg-mako").getByRole("tablist").first().waitFor(); await shot("6-mako");
  });
  await step("L1 and R1 change tabs", async () => {
    await press("This game"); await page.keyboard.press("e"); await see("Sharpness");
    await page.keyboard.press("q"); await see("Restore original");
  });
  await step("the button under the D-pad can always be seen", async () => {
    const ring = () => page.evaluate(() => { const n = document.activeElement, c = getComputedStyle(n), tabs = n.closest(".afg-tabs"), r = n.getBoundingClientRect(), t = tabs?.getBoundingClientRect();
      return { ours: n.matches(".afg-btn"), name: n.getAttribute("aria-label") || n.textContent, shown: /rgb\(255, 255, 255\) 0px 0px 0px 2px/.test(c.boxShadow) && c.borderTopColor === "rgb(255, 255, 255)", whole: !t || (r.top - t.top >= 2 && r.left - t.left >= 2) }; });
    const walk = async (keys) => { const seen = new Set(); for (const k of keys) { await page.keyboard.press(k); const at = await ring(); if (!at.ours) continue; assert.ok(at.shown && at.whole, at.name + " does not show the focus"); seen.add(at.name); } return seen; };
    const down = Array(9).fill("ArrowDown"), side = ["ArrowRight", "ArrowRight", "ArrowLeft"];
    assert.ok((await walk(["ArrowUp", "ArrowUp", ...side, ...down, ...side])).size >= 6); await shot("7-focus-small");
    await press("OptiScaler"); assert.ok((await walk([...down, ...side])).size >= 3); await shot("7-focus-settings");
    await lab.getByRole("button", { name: "Full screen" }).click(); await press("This game"); assert.ok((await walk([...side, ...down, ...side])).size >= 4); await shot("7-focus-full");
    await lab.getByRole("button", { name: "Small panel" }).click(); await press("This game");
  });
  await step("an open game is locked", async () => {
    await lab.locator("#open").selectOption("1091500"); await see("This game is open. Close it to switch tools."); await shot("7-open");
    assert.ok(await deck.getByRole("button", { name: "Restore original" }).isDisabled());
    assert.equal(await deck.getByText("You can open the game").count(), 0);
    await lab.locator("#open").selectOption("");
  });
  await step("updates are found and reach the game", async () => {
    await press("Tools"); await see("All tools are up to date"); await lab.getByRole("button", { name: "Publish tool updates" }).click();
    await press("Check for updates"); await see("2 updates available"); await shot("8-updates");
    await press("Update all"); await see("All tools are up to date"); await see("Up to date, also in Cyberpunk 2077"); await shot("9-updated");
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
  await step("games from another plugin are taken over, or left as they were", async () => {
    const card = deck.locator(".afg-card", { hasText: "Other plugins" }), before = await launch("1716740");
    await press("Tools"); await card.waitFor(); await see("Decky Framegen: still used in 2 games"); await shot("20-others");
    assert.equal(await card.getByRole("button", { name: "Remove Decky Framegen" }).count(), 0);
    assert.equal(await card.getByRole("button", { name: "Take over Resident Evil 4" }).count(), 0);
    await lab.getByRole("checkbox").check();
    await press("Take over Starfield"); await see("Take over Starfield?"); await shot("21-ask"); await press("Take over");
    await see("The game is as it was before."); assert.equal(await launch("1716740"), before); await shot("22-undone");
    await lab.getByRole("checkbox").uncheck();
    await press("Take over all 2"); await see("Take over 2 games?"); await press("Take over");
    await see("Decky Framegen: no game uses it"); await shot("23-taken");
    assert.equal(await launch("1716740"), 'WINEDLLOVERRIDES="dxgi=n,b" %command% -nointro');
    await press("Remove Decky Framegen"); await see("Remove Decky Framegen?"); await deck.getByRole("dialog").getByRole("button", { name: "Remove", exact: true }).click();
    await press("Look for other plugins again"); await card.getByText("Decky Framegen: no game uses it").waitFor({ state: "detached" });
    await press("Games"); await press("Resident Evil 4", false); await see("Modded by hand"); await shot("24-by-hand");
    await press("Games"); await press("Starfield", false); await see("Taken over. You can open the game."); await shot("25-starfield");
  });
  await step("emulator games: MAKO goes in and comes out", async () => {
    const before = await launch("3000000001");
    await press("Games"); await press("EmuDeck 3"); assert.equal(await deck.getByRole("button", { name: /Cyberpunk/ }).count(), 0); await shot("30-emudeck");
    await press("Super Mario Sunshine", false); await see("Dolphin is a Flatpak app, so MAKO loads in everything it runs");
    assert.equal(await deck.getByText("OptiScaler + HelixSR").count(), 0);
    await deck.locator(".afg-gamegrid").getByRole("button", { name: /^MAKO/ }).click(); await shot("31-emulator");
    await press("Apply"); await see("All set. You can open the game."); await shot("32-emulator-on");
    assert.match(await launch("3000000001"), /^vblank_mode=0 \S+\/\.local\/bin\/mako-run %command% -b -e "\/roms\/gc\/Sunshine\.iso"$/);
    await press("Restore original"); await see("Back to the original game."); assert.equal(await launch("3000000001"), before);
  });
  await step("RecompLauncher as a whole, and stores that are set up elsewhere", async () => {
    await press("Games"); await press("Other 2"); assert.equal(await deck.getByRole("button", { name: "RecompLauncher 1" }).count(), 0); await deck.getByRole("button", { name: /All its games/ }).click(); await see(/Every game you open from it gets MAKO/);
    await deck.locator(".afg-gamegrid").getByRole("button", { name: /^MAKO/ }).click(); await press("Apply"); await see("All set. You can open the game."); await shot("33-recomp"); assert.match(await launch("3000000006"), /mako-run %command%$/);
    await press("Games"); await press("Heroic 1"); await press("Hades", false); await see(/Settings > Advanced > Wrapper/); await shot("34-heroic");
    await press("Tools"); await see("Also on this Deck"); await see("EmuDeck: 3 games"); await shot("35-tools");
    await lab.getByRole("button", { name: "Small panel" }).click(); await press("This game"); await see(/Settings > Advanced > Wrapper/); await shot("36-heroic-small");
    await press("Change game", false); await press("EmuDeck 3"); await shot("37-shelves-small"); await press("Metroid Prime", false); await shot("38-emulator-small");
  });
  await step("the plugin finds out what a game needs, and whether it worked", async () => {
    const played = async (how) => { await lab.locator("#played").selectOption(how); await lab.locator("#open").selectOption("367520"); await page.waitForTimeout(2300); await lab.locator("#open").selectOption(""); await page.waitForTimeout(2300); };
    await lab.getByRole("button", { name: "Full screen" }).click(); await press("Games"); await press("Steam 12"); await press("The Midnight Walk", false);
    await see("Known to work with OptiScaler, through DLSS"); await see(/Unreal Engine/); await see("Best for this game: OptiScaler + MAKO"); await shot("50-known");
    /** A notice shows whole: nothing cut off, and its badge in the middle of its box. */
    const neat = async (title) => {
      const box = deck.getByRole("alert").filter({ hasText: title }).last(); await box.waitFor({ timeout: 9000 });
      const [cut, off, share] = await box.evaluate((n) => { const m = (e) => { const r = e.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; }, pic = n.querySelector(".pic"), ring = pic.querySelector("svg").parentElement.getBoundingClientRect(), full = pic.getBoundingClientRect(), a = m(pic), b = m(pic.querySelector("svg"));
        return [[...n.querySelectorAll(".txt > *")].some((e) => e.scrollWidth > e.clientWidth), Math.hypot(a[0] - b[0], a[1] - b[1]), ring.width / full.width]; });
      assert.equal(cut, false, title + " is cut off"); assert.ok(off < 1.5, title + " badge is off centre by " + off); assert.ok(share < 0.65, title + " badge fills its box");
    };
    await press("Set it up for me"); await see("Play it once with DLSS on. Then this page says whether it worked"); await shot("51-waiting");
    await played("off"); await press("Games"); await press("The Midnight Walk", false); await see("The game turned DLSS off again"); await shot("52-off");
    await press("Keep DLSS on"); await see("Done. Open the game and turn DLSS on. It should stay on."); assert.match(await launch("2863640"), /%command% -ExecCmds="r\.NGX\.DLSS\.Enable 1,/); await shot("56-keep");
    const keep = deck.locator(".afg-setting", { hasText: "Keep DLSS on" }), flip = async (to, there) => { await keep.getByRole("button", { name: to, exact: true }).click(); for (let i = 0; i < 40 && /ExecCmds/.test(await launch("2863640")) !== there; i++) await page.waitForTimeout(150); assert.equal(/ExecCmds/.test(await launch("2863640")), there); await see("All set. You can open the game."); await solid(keep); };
    await press("OptiScaler"); await flip("Off", false);
    await flip("On", true); await shot("58-keep-setting");
    const output = deck.locator(".afg-setting", { hasText: "FSR 3.1 runs lighter" });
    await output.getByRole("button", { name: "FSR 3.1", exact: true }).click(); await output.locator('[aria-pressed="true"]', { hasText: "FSR 3.1" }).waitFor(); await solid(output); await shot("58-output");
    await press("This game");
    await played("off"); await press("Games"); await press("The Midnight Walk", false); await see("The game turned DLSS off again");
    await press("Reset the game's own options"); await see("Done. Open the game and turn it on again."); await see("Put my own options back"); await shot("53-reset");
    await played("missing"); await press("Games"); await press("The Midnight Walk", false); await see("The game started without OptiScaler"); await shot("54-missing");
    await press("Load it another way"); await see("Changed. Open the game to see if it loads now."); assert.equal(await launch("2863640"), 'WINEDLLOVERRIDES="winmm=n,b" ~/.local/bin/mako-run %command% -ExecCmds="r.NGX.DLSS.Enable 1,r.TemporalAA.Upscaler 1,r.AntiAliasingMethod 4"');
    await played("works"); await press("Games"); await press("The Midnight Walk", false); await see("It works: OptiScaler draws this game's picture"); await shot("55-works");
    await lab.locator("#open").selectOption("2863640"); await neat("Starting with"); await shot("60-notice-start");
    await lab.locator("#played").selectOption("works"); await neat("Up and running"); await see("MAKO 2x"); await shot("61-notice-on");
    // OptiScaler's menu: from the page, and with a back button, which only counts while the game is open.
    const keys = async (want) => { for (let i = 0; i < 40 && (await page.evaluate(() => afgLab.keys.length)) < want * 2; i++) await page.waitForTimeout(100); return page.evaluate(() => JSON.stringify(afgLab.keys.splice(0))); };
    const pad = () => page.evaluate(() => afgLab.emit("back_button")), quiet = async () => { await page.waitForTimeout(300); assert.equal(await page.evaluate(() => afgLab.keys.length), 0); };
    const insert = "[[73,true],[73,false]]";
    await press("Open OptiScaler's menu"); assert.equal(await keys(1), insert);
    await press("OptiScaler"); await press("Menu"); await see("Enable back grip buttons"); await press("Open the menu"); assert.equal(await keys(1), insert);
    await press("R4"); await deck.locator('[aria-pressed="true"]', { hasText: "R4" }).waitFor(); await shot("61-menu"); await pad(); assert.equal(await keys(1), insert);
    // The FPS counter follows its switch in an open game: Page Up, once per change.
    const fps = deck.locator(".afg-setting", { hasText: "FPS overlay" }).getByRole("button", { name: "On" });
    await press("Picture"); await fps.click(); assert.equal(await keys(1), "[[75,true],[75,false]]"); await fps.click(); await quiet();
    await press("This game"); await shot("61-menu-open");
    await lab.locator("#played").selectOption("off"); await deck.getByRole("alert").getByText("The game turned it off").waitFor({ timeout: 9000 }); await neat("Opti stopped"); await shot("62-notice-off");
    await lab.locator("#open").selectOption(""); await lab.locator("#played").selectOption("works"); await press("Tools"); await see("Notice when a game starts"); await shot("63-notice-setting"); await press("This game");
    await pad(); await quiet();
    await lab.getByRole("button", { name: "Small panel" }).click(); await see("It works: OptiScaler draws this game's picture"); await shot("56-works-small");
    await press("OptiScaler"); await press("Menu", false); await shot("61-menu-small"); await press("This game");
    await lab.locator("#played").selectOption("off"); await press("Change game", false); await press("The Midnight Walk", false); await see("The game turned DLSS off again"); await shot("57-off-small");
    // A game whose own menu has DLSS reversed: the page says what to choose, and offers nothing that would not help.
    await lab.locator("#played").selectOption("works"); await lab.getByRole("button", { name: "Full screen" }).click(); await press("Games"); await press("RV There Yet?", false);
    await press("Set it up for me"); await see("This game's DLSS option is reversed. Choose Off to turn DLSS on."); await see(/once with DLSS set to Off/); await shot("64-reversed-waiting");
    await played("off"); await press("Games"); await press("RV There Yet?", false); await see(/DLSS did not stay on/); await see("This game's DLSS option is reversed. Choose Off to turn DLSS on."); await shot("65-reversed-off");
    assert.equal(await deck.getByRole("button", { name: "Keep DLSS on" }).count() + await deck.getByRole("button", { name: "Reset the game's own options" }).count(), 0);
    await press("OptiScaler"); await see("Output"); assert.equal(await deck.getByText("Keep DLSS on").count(), 0);
    await lab.locator("#played").selectOption("works"); await lab.locator("#open").selectOption("3949040"); await neat("Up and running");
    await lab.locator("#played").selectOption("off"); await deck.getByRole("alert").getByText("Set DLSS to Off in-game").waitFor({ timeout: 9000 }); await shot("66-reversed-notice");
    await lab.locator("#open").selectOption(""); await lab.getByRole("button", { name: "Small panel" }).click(); await press("This game"); await see(/DLSS option is reversed/); await shot("67-reversed-small");
  });
  await step("one press in the library's menu sets a game up and opens it", async () => {
    const menu = deck.getByRole("menu"), of = async (id) => { await lab.locator("#menu").selectOption(id); await menu.waitFor(); }, playing = (id) => page.waitForFunction((a) => afgLab.open === a, id, { timeout: 20000 });
    await of("870780"); assert.deepEqual(await menu.getByRole("button").allInnerTexts(), ["Play", "Add to favorites", "Manage", "Set it up for me and play", "Properties..."]); await shot("70-library-menu");
    await press("Set it up for me and play"); await shot("71-setting-up"); await playing("870780"); await deck.getByRole("alert").getByText("Turn on DLSS").waitFor(); await shot("72-playing");
    assert.equal(await launch("870780"), 'WINEDLLOVERRIDES="dxgi=n,b" ~/.local/bin/mako-run %command%');
    // Another game is open: nothing is changed. A game with a setup: its page. An added game: opened by its long number.
    await of("1203620"); await press("Set it up for me and play"); await deck.getByRole("alert").getByText("Another game is open").waitFor(); assert.equal(await launch("1203620"), "");
    await lab.locator("#open").selectOption("");
    await of("870780"); await press("Any Frame Gen"); await see("Your setup"); await page.waitForTimeout(800); assert.equal(await page.evaluate(() => afgLab.open), "");
    await of("3000000005"); await press("Set it up for me and play"); await playing("3000000005"); await lab.locator("#open").selectOption("");
    await of("3000000004"); await press("Set it up for me and play"); await see(/Settings > Advanced > Wrapper/); assert.equal(await page.evaluate(() => afgLab.open), "");
    await lab.getByRole("button", { name: "Small panel" }).click();
  });
  await step("the plugin updates itself through Decky", async () => {
    await press("This game"); await see("Any Frame Gen 0.2.0 is out. You have 0.1.13"); await shot("40-update");
    await deck.getByRole("button", { name: /^Update/ }).click(); await see(/Downloading/); await shot("41-update-download");
    await see("Update Any Frame Gen"); await shot("42-decky-asks"); await deck.getByRole("dialog").getByRole("button", { name: "Update", exact: true }).click();
  });
  await browser.close();
  assert.deepEqual(problems, [], "the browser console has errors");
  console.log("ok  no errors in the console");
})().catch((e) => { console.error(e); process.exit(1); });
