// The clickable demo: the plugin's real bundle in one web page, with a small imitation of the backend.
// For showing the screens only. `npm run preview` is the one that runs the real Python code.
import mako from "./demo-mako.json";

type Setup = { upscaler: string; framegen: string };
const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));
const copy = <T,>(x: T): T => JSON.parse(JSON.stringify(x));
const ok = (data: object) => ({ ok: true, data: copy(data), code: "", message: "" });
const no = (code: string, message: string) => ({ ok: false, data: {}, code, message });
const plain = (): Setup => ({ upscaler: "none", framegen: "none" });

const game = (appid: string, name: string, features: string[], more = {}) => ({ appid, name, features, setup: plain(), status: "none", anticheat: false, windows: true, versions: {} as Record<string, string>, values: {} as Record<string, string>, source: "steam", detail: "", steam: appid, keep: "steam", notes: [] as string[], blocked: "", engine: "", played: "", reset: false, way: 0, known: { listed: true, fails: false, inputs: features.includes("xess") ? ["DLSS", "XeSS"] : ["DLSS"], patch: false, page: "", reversed: false }, ...more });
const added = (appid: string, name: string, source: string, detail: string, more = {}) => game(appid, name, [], { source, detail, keep: "shortcut", ...more });
const dolphin = { notes: ["Dolphin is a Flatpak app, so MAKO loads in everything it runs", "In Dolphin's graphics settings, choose Vulkan"] };
const recomp = { keep: "own", steam: "", notes: ["If nothing changes, choose Vulkan in the game's graphics settings"] };
const heroic = "Set MAKO inside Heroic: the game's Settings > Advanced > Wrapper, enter /home/deck/.local/bin/mako-run";
const games = [
  game("1091500", "Cyberpunk 2077", ["dlss", "dlssg", "fsr31", "xess"]), game("870780", "Control Ultimate Edition", ["dlss"]),
  game("1245620", "ELDEN RING", [], { anticheat: true }), game("1203620", "Enshrouded", ["dlss"]),
  game("1551360", "Forza Horizon 5", ["dlss"], { anticheat: true }), game("367520", "Hollow Knight", [], { windows: false }),
  game("3949040", "RV There Yet?", ["dlss"], { engine: "Unreal Engine", known: { listed: true, fails: false, inputs: ["DLSS"], patch: true, page: "", reversed: true } }),
  game("2863640", "The Midnight Walk", ["dlss"], { engine: "Unreal Engine", known: { listed: true, fails: false, inputs: ["DLSS"], patch: true, page: "" } }), game("2050650", "Resident Evil 4", ["dlss"]),
  game("2124490", "SILENT HILL 2", ["dlss"]), game("1817070", "Marvel's Spider-Man Remastered", ["dlss", "xess"]), game("1716740", "Starfield", ["dlss"]),
  added("3000000001", "Super Mario Sunshine", "emudeck", "Dolphin", dolphin), added("3000000002", "Metroid Prime", "emudeck", "Dolphin", dolphin),
  added("3000000003", "Shadow of the Colossus", "emudeck", "PCSX2", { notes: ["In PCSX2's graphics settings, choose Vulkan"] }),
  added("10000000001", "Zelda 64: Recompiled", "recomp", "Recomp", recomp), added("10000000002", "Sonic Unleashed Recompiled", "recomp", "Recomp", recomp),
  added("3000000004", "Hades", "heroic", "Heroic", { blocked: heroic }), added("3000000005", "Celeste", "other", "Added to Steam")];
const sources = [["steam", "Steam", ""], ["emudeck", "EmuDeck", ""], ["recomp", "RecompLauncher", ""], ["heroic", "Heroic", heroic], ["other", "Other", ""]];
const self = { version: "0.1.10", latest: "", update: false, url: "https://github.com/JeffDev17/Decky-Any-Frame-Gen/releases", size_mb: 28 };
const theirs: Record<string, string> = { "1716740": "Decky Framegen", "2124490": "Decky Framegen", "2050650": "" }, held: Record<string, string> = {};
const notices = { on: true }, menu = { button: "" };
const others = { hidden: false, plugin: true };
const tool = (id: string, name: string, kind: string, about: string, combines: string, size_mb: number, latest: string) => ({ id, name, kind, about, combines, size_mb, latest, installed: false, version: "", notice: "", page: "" });
const tools = [
  tool("optiscaler", "OptiScaler", "upscaler", "Swaps the game's upscaler for FSR or XeSS", "Works with MAKO and HelixSR", 55, "0.9.4"),
  tool("mako", "MAKO", "framegen", "Adds frames from outside the game, so it works in almost any", "Works with every upscaler", 0, "5.9.0"),
  tool("helixsr", "HelixSR", "upscaler", "FSR 4 upscaling on GPUs that don't have it", "Runs inside OptiScaler, or on its own", 295, "3.4.1")];
const control = (key: string, group: string, label: string, help: string, options: string[][], value = options[0][0]) => ({ key, group, label, help, value, options: options.map(([v, name]) => ({ value: v, name })) });
const onOff = [["auto", "Off"], ["true", "On"]];
const controls = [
  control("output", "Upscaler", "Output", "What draws the final picture. FSR 3.1 runs lighter on the Deck, FSR 4 looks better.", [["auto", "XeSS"], ["fsr31", "FSR 3.1"], ["fsr4", "FSR 4"], ["fsr22", "FSR 2.2"]]),
  control("keep", "Upscaler", "Keep DLSS on", "For when this game turns DLSS off after you change its graphics options.", [["", "Off"], ["on", "On"]]),
  control("sharp", "Picture", "Sharpness", "Replaces the game's own sharpening.", [["auto", "Game's own"], ["true", "Custom"]]),
  control("sharpness", "Picture", "Sharpness level", "Used when Sharpness is Custom.", [["0.0", "None"], ["auto", "Low"], ["0.5", "Medium"], ["0.8", "High"]], "auto"),
  control("fps", "Picture", "FPS overlay", "OptiScaler's own counter, in the top left corner. In an open game it changes at once.", onOff),
  control("proxy", "Loading", "Load as", "Automatic picks what this game loads. Change it only if you know which one it needs.", [["", "Automatic"], ["dxgi", "dxgi"], ["winmm", "winmm"], ["version", "version"]]),
  control("log", "Loading", "Log file", "Lets this plugin tell whether it worked after you play.", onOff, "true")];

const keepArg = ' -ExecCmds="r.NGX.DLSS.Enable 1,r.TemporalAA.Upscaler 1,r.AntiAliasingMethod 4"';
let open = "", offline = false, checked = Date.now() / 1000;
const managed = "WINEDLLOVERRIDES=dxgi=n,b SteamDeck=0 %command%";
const launch: Record<string, string> = { "3000000001": 'vblank_mode=0 %command% -b -e "/roms/gc/Sunshine.iso"', "3000000002": 'vblank_mode=0 %command% -b -e "/roms/gc/Prime.iso"', "3000000003": '-batch -fullscreen "/roms/ps2/SotC.iso"', "1716740": managed, "2124490": managed }, events: unknown[][] = [];
const find = (id: string) => games.find((g) => g.appid === id)!;
const used = (s: Setup) => [s.upscaler, s.framegen].filter((x) => x !== "none").flatMap((x) => x.split("+"));
const status = (g: (typeof games)[0]) => g.status === "active" && used(g.setup).some((t) => tools.find((x) => x.id === t)!.version !== g.versions[t]) ? "outdated" : g.status;
const ways = ["dxgi", "winmm", "version"];
/** The same answers as operations/checkup.py. */
function check(g: (typeof games)[0]) {
  const line = (state: string, text: string, fix = "", label = "", about = "") => ({ state, text, fix, label, about });
  const back = g.reset ? ["back", "Put my own options back", "The game's options as they were before the reset."] : [];
  if (!/opti/.test(g.setup.upscaler)) return line("", "");
  if (g.played === "works") return line("working", "It works: OptiScaler draws this game's picture");
  if (g.played === "missing") return line("missing", "The game started without OptiScaler", "way", "Load it another way", `Puts it in as ${ways[(g.way + 1) % 3]}.dll, which this game may load instead.`);
  if (g.known.reversed) return g.played === "off" ? line("off", "DLSS did not stay on. Set it to Off each time you change the graphics")
    : line("waiting", "Play it once with DLSS set to Off. Then this page says whether it worked");
  if (g.played === "off") return line("off", "The game turned DLSS off again", ...(!g.reset && !g.values.keep && g.engine === "Unreal Engine" ? ["keep", "Keep DLSS on", "Starts the game with an order that its own menu can't undo. Change the graphics first, then play."] : g.reset ? back : g.engine ? ["options", "Reset the game's own options", "Its graphics, sound and mouse options start fresh. A copy is kept. Then turn on only DLSS."] : []));
  return line("waiting", "Play it once with DLSS on. Then this page says whether it worked", ...back);
}
const versions = (g: (typeof games)[0]) => { g.versions = Object.fromEntries(used(g.setup).map((t) => [t, tools.find((x) => x.id === t)!.version])); };

async function get(id: string) {
  const t = tools.find((x) => x.id === id)!;
  if (offline && t.size_mb) throw no("offline", "Could not reach GitHub. Check the internet connection.");
  for (let i = 1; t.size_mb && i <= 12; i++) { events.push(["progress", id, "downloading", (t.size_mb * 1e6 * i) / 12, t.size_mb * 1e6]); await wait(160); }
  events.push(["progress", id, "unpacking", 0, 0]);
  await wait(500);
  t.installed = true; t.version = t.latest;
}
function support(g: (typeof games)[0], tool: string, inside: boolean) {
  if (tool === "mako" && g.blocked) return ["no", g.blocked];
  if (tool === "mako" || tool === "none") return ["ok", ""];
  if (g.source !== "steam") return ["no", "Only for games installed through Steam"];
  if (!g.windows) return ["no", "No Windows program found in this game's folder"];
  if (g.anticheat) return ["no", "Has anti-cheat. Changing its files can get an account banned"];
  if (g.appid in theirs) return ["no", "OptiScaler was already added by something else"];
  if (tool === "helixsr" && !inside && !g.features.includes("fsr31")) return ["no", "Needs a game with FSR 3.1. Use it inside OptiScaler instead"];
  return ["ok", ""];
}
const calls: Record<string, (...a: any[]) => any> = {
  list_tools: () => ok({ tools: tools.map((t) => ({ ...t, update: t.installed && t.version !== t.latest, games: games.filter((g) => used(g.setup).includes(t.id)).map(({ appid, name, keep }) => ({ appid, name, keep })) })),
    plugin: self, notices: notices.on, menu_button: menu.button, back_buttons: true, checked_at: checked, check_error: "" }),
  list_games: () => ok({ games: games.map((g) => ({ appid: g.appid, name: g.name, source: g.source, detail: g.detail, steam: g.steam, keep: g.keep, setup: g.setup, status: status(g) })), running: open ? [open] : [],
    sources: sources.map(([id, name, text]) => ({ id, name, text, games: games.filter((g) => g.source === id).length })) }),
  async check_updates(force: boolean) { if (force) await wait(500); if (offline) return no("offline", "Could not reach GitHub. Check the internet connection."); checked = Date.now() / 1000; return ok({ checked: true }); },
  show_game(id: string) {
    const g = find(id), option = (o: string) => { const list = o === "none" ? [] : o.split("+"), [level, reason] = support(g, list.at(-1) ?? "none", list.length > 1); return { id: o, tools: list, level, reason }; };
    const helix = g.setup.upscaler === "optiscaler+helixsr";
    return ok({ ...g, check: check(g), other: { found: id in theirs, who: theirs[id] ?? "", can: !!theirs[id] }, status: status(g), folder: ".", folders: ["."], running: open === id, hint: g.setup.upscaler === "none" ? "" : g.setup.upscaler === "helixsr" ? "In the game, choose AMD FSR" : "In the game, turn on DLSS",
      options: { upscaler: ["none", "optiscaler", "optiscaler+helixsr", "helixsr"].map(option), framegen: ["none", "mako"].map(option) },
      settings: { optiscaler: controls.filter((c) => c.key === "output" ? !helix : c.key !== "keep" || (g.engine === "Unreal Engine" && !g.known.reversed)).map((c) => ({ ...c, value: g.values[c.key] ?? c.value })), helixsr: [], mako: [] } });
  },
  async apply_setup(id: string, upscaler: string, framegen: string) {
    const g = find(id), next = { upscaler, framegen };
    for (const t of used(next)) if (!tools.find((x) => x.id === t)!.installed) await get(t);
    await wait(500);
    g.played = ""; g.setup = next; g.status = used(next).length ? "active" : "none"; versions(g);
    const parts = [/opti/.test(upscaler) && `WINEDLLOVERRIDES="${g.values.proxy || ways[g.way]}=n,b"`, framegen === "mako" && "~/.local/bin/mako-run"].filter(Boolean);
    if (g.keep === "own") return ok({});
    if (g.source !== "steam") { const had = (launch[id] ?? "").replace(/\S*mako-run /, ""), full = had.includes("%command%") ? had : `%command% ${had}`.trim(); return ok({ launch_options: parts.length ? full.replace("%command%", "/home/deck/.local/bin/mako-run %command%") : had }); }
    return ok({ launch_options: parts.length ? [...parts, "%command%"].join(" ") + (g.values.keep ? keepArg : "") + (id in held ? " -nointro" : "") : "" });
  },
  async fix_game(id: string, fix: string) {
    const g = find(id);
    if (fix === "way") { g.way = (g.way + 1) % 3; return calls.apply_setup(id, g.setup.upscaler, g.setup.framegen); }
    if (fix === "keep") { g.values.keep = "on"; return calls.apply_setup(id, g.setup.upscaler, g.setup.framegen); }
    await wait(300); g.reset = fix === "options"; g.played = "";
    return ok({});
  },
  watch_menu_button: (_on: boolean) => ok({ works: true }),
  set_menu_button: (button: string) => { menu.button = button; return ok({}); },
  set_notices: (on: boolean) => { notices.on = on; return ok({}); },
  watch_game(id: string) {
    const g = find(id), opti = ({ works: "on", off: "dropped" } as Record<string, string>)[g.played] ?? "off";
    return ok({ name: g.name, setup: g.setup, status: status(g), tools: used(g.setup).filter((t) => t !== "helixsr").map((t) => t === "mako" ? { id: t, name: "MAKO", state: g.played === "works" || !/opti/.test(g.setup.upscaler) ? "on" : "off", text: "2x" }
      : { id: t, name: "OptiScaler", state: opti, text: opti === "dropped" ? (g.known.reversed ? "Set DLSS to Off in-game" : "The game turned it off") : "" }) });
  },
  find_others: () => ok({ hidden: others.hidden, games: Object.entries(theirs).map(([appid, who]) => ({ appid, name: find(appid).name, who })),
    plugins: others.plugin ? [{ id: "Decky-Framegen", name: "Decky Framegen", games: Object.keys(theirs).filter((a) => theirs[a]).map((a) => find(a).name) }] : [] }),
  hide_others: () => { others.hidden = true; return ok({}); },
  async take_over(id: string) { await wait(500); held[id] = theirs[id]; delete theirs[id]; return ok({ launch_options: "-nointro", setup: { upscaler: "optiscaler", framegen: "none" }, verify: false }); },
  give_back(id: string) { theirs[id] = held[id]; return ok({}); },
  settle: () => ok({}),
  async restore_game(id: string) { await wait(400); const g = find(id); Object.assign(g, { setup: plain(), status: "none" }); return ok(g.keep === "own" ? { left: [] } : { launch_options: g.source === "steam" ? "" : launch[id].replace(/\S*mako-run /, ""), left: [] }); },
  async fetch_update() {
    if (offline) return no("offline", "The download failed. Check the internet connection and free space.");
    for (let i = 1; i <= 8; i++) { events.push(["progress", "plugin", "downloading", 3.5e6 * i, 28e6]); await wait(150); }
    return ok({ file: "file:///demo", name: "Any Frame Gen", version: self.latest, sha256: "" });
  },
  async install_tool(id: string) {
    await get(id);
    const using = games.filter((g) => used(g.setup).includes(id)), names = (list: typeof games) => list.map((g) => g.name);
    const closed = using.filter((g) => g.appid !== open);
    closed.forEach(versions);
    return ok({ version: "", updated: id === "mako" ? [] : names(closed), waiting: names(using.filter((g) => g.appid === open)), failed: [] });
  },
  async remove_tool(id: string) { await wait(500); Object.assign(tools.find((t) => t.id === id)!, { installed: false, version: "" }); return ok({}); },
  set_setting(id: string, _tool: string, key: string, value: string) { const g = find(id); g.values[key] = value; if (key === "proxy" && /opti/.test(g.setup.upscaler)) g.status = "pending"; return ok({ apply: key === "keep" && /opti/.test(g.setup.upscaler) }); },
};
const recorded = mako as Record<string, any>;
function makoCall(name: string, args: any[]) {
  if (name === "mako__update_profile_config_fields") {
    for (const key of ["mako__get_profile_config", "mako__get_mako_config"]) Object.assign(recorded[key].config, args[1]);
    return recorded.mako__get_profile_config;
  }
  return recorded[name] ?? { success: false, error: "Not part of this demo", message: "Not part of this demo" };
}
const lab: Record<string, (value: any) => void> = {
  uninstall: () => { others.plugin = false; },
  open: (id) => { open = id; }, offline: (on) => { offline = on; },
  updates: () => { tools[0].latest = "0.9.5"; tools[2].latest = "3.5.0"; Object.assign(self, { latest: "0.2.0", update: true }); },
  played: (how) => games.forEach((g) => { if (/opti/.test(g.setup.upscaler)) g.played = how; }),
  game_update: () => games.forEach((g) => { if (g.setup.upscaler !== "none") g.status = "damaged"; }),
};
(window as any).demo = {
  events, plugin: () => import("../dist/index.js"),
  async answer(path: string, args: any[]) {
    const [, kind, name] = path.split("/");
    if (kind === "lab") return lab[name](args[0]);
    if (kind === "launch") return name === "get" ? launch[args[0]] ?? "" : (launch[args[0]] = args[1]);
    if (name.startsWith("mako__")) return copy(makoCall(name, args));
    try { return await calls[name](...args); } catch (e) { return e; }
  },
};
