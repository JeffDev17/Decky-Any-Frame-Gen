// The rules behind the screens' words and signs (src/model.ts).
import assert from "node:assert/strict";
import { test } from "node:test";
import { build } from "esbuild";

const out = await build({ entryPoints: ["src/model.ts"], bundle: true, write: false, format: "esm" });
const m = await import("data:text/javascript;base64," + Buffer.from(out.outputFiles[0].text).toString("base64"));

const tool = (id, name, kind, more) => ({ id, name, kind, size_mb: 10, installed: true, version: "1.0", latest: "1.0", update: false, notice: "", games: [], ...more });
const tools = [tool("optiscaler", "OptiScaler", "upscaler"), tool("mako", "MAKO", "framegen"), tool("helixsr", "HelixSR", "upscaler", { installed: false })];
const o = (id, level = "ok", reason = "") => ({ id, tools: id === "none" ? [] : id.split("+"), level, reason });
const game = (more) => ({ appid: "1", name: "G", status: "none", hint: "", setup: { upscaler: "none", framegen: "none" }, features: [], settings: {},
  options: { upscaler: [o("none"), o("optiscaler"), o("optiscaler+helixsr"), o("helixsr", "no", "Needs FSR 3.1")], framegen: [o("none"), o("mako")] }, ...more });
const both = { upscaler: "optiscaler+helixsr", framegen: "mako" }, plain = { upscaler: "none", framegen: "none" };

test("names", () => {
  assert.equal(m.setupName(both, tools), "OptiScaler + HelixSR + MAKO");
  assert.equal(m.setupName(plain, tools), "Original game");
  assert.equal(m.choiceName("upscaler", "helixsr", tools), "HelixSR on its own");
});
test("the apply button says what will happen", () => {
  const text = (g, d, open = false) => { const b = m.applyButton(g, d, tools, open, false); return [b.text, b.enabled]; };
  assert.deepEqual(text(game(), plain), ["Nothing to apply", false]);
  assert.deepEqual(text(game(), both), ["Download and apply", true]);
  assert.deepEqual(text(game(), { ...plain, framegen: "mako" }), ["Apply", true]);
  assert.deepEqual(text(game(), both, true), ["Download and apply", false]);
  const used = { upscaler: "optiscaler", framegen: "none" };
  assert.deepEqual(text(game({ setup: used, status: "active" }), used), ["Applied", false]);
  assert.deepEqual(text(game({ setup: used, status: "outdated" }), used), ["Update in this game", true]);
  assert.deepEqual(text(game({ setup: used, status: "damaged" }), used), ["Apply again", true]);
  assert.deepEqual(text(game({ setup: used, status: "active" }), plain), ["Remove from this game", true]);
});
test("arrows skip what a game can't use, both ways round", () => {
  assert.equal(m.step(game(), "upscaler", "optiscaler+helixsr", 1), "none");
  assert.equal(m.step(game(), "upscaler", "none", -1), "optiscaler+helixsr");
});
test("version signs", () => {
  assert.deepEqual(m.versionLine(tools[0]), { sign: "ok", text: "1.0, up to date" });
  assert.deepEqual(m.versionLine({ ...tools[0], update: true, latest: "1.1" }), { sign: "new", text: "1.0 installed, 1.1 available" });
  assert.equal(m.versionLine({ ...tools[0], latest: "" }).text, "1.0, not checked yet");
  assert.equal(m.versionLine(tools[2]).sign, "get");
});
test("using a tool keeps what fits beside it", () => {
  const installed = { ...tools[2], installed: true };
  assert.equal(m.choiceWith(installed, game(), { upscaler: "optiscaler", framegen: "none" }), "optiscaler+helixsr");
  assert.equal(m.choiceWith(tools[0], game(), plain), "optiscaler");
  assert.equal(m.toolHere(installed, game()).state, "use");
  const nowhere = game(); nowhere.options.upscaler = nowhere.options.upscaler.map((x) => x.id === "none" ? x : { ...x, level: "no" });
  assert.equal(m.toolHere(installed, nowhere).state, "no");
});
test("games another plugin set up", () => {
  const others = { hidden: false, plugins: [], games: [{ appid: "1", name: "G", who: "Decky Framegen" }, { appid: "2", name: "H", who: "" }] };
  assert.equal(m.managedText(m.managedBy("1", others)), "Managed by Decky Framegen");
  assert.equal(m.managedText(m.managedBy("2", others)), "Modded by hand");
  assert.equal(m.managedBy("3", others), undefined);
  assert.equal(m.managedBy("1", null), undefined);
});
test("games from other launchers", () => {
  const from = (id, name, games, text = "") => ({ id, name, games, text });
  assert.deepEqual(m.shelves([from("steam", "Steam", 4), from("lutris", "Lutris", 0)]), []);
  assert.deepEqual(m.shelves([from("steam", "Steam", 4), from("emudeck", "EmuDeck", 1)]).map((x) => x.name), ["All", "Steam 4", "EmuDeck 1"]);
  assert.deepEqual(m.sourceLine(from("emudeck", "EmuDeck", 1)), { sign: "ok", text: "EmuDeck: 1 game" });
  assert.equal(m.sourceLine(from("heroic", "Heroic", 0, "Set it there")).sign, "wait");
  assert.deepEqual(m.kindsOf(game({ source: "steam" })), ["upscaler", "framegen"]);
  assert.deepEqual(m.kindsOf(game({ source: "emudeck" })), ["framegen"]);
});
