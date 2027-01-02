// One shared state for the small panel and the full screen, and everything the person can do.
import { useEffect, useReducer } from "react";
import { addEventListener, removeEventListener } from "@decky/api";
import { bestSetup, launchNews, menuEntry, playNews, sameSetup, toolsOf, type News, type Told } from "./model";
import * as backend from "./backend";
import type { GameDetail, GameRow, Keep, Kind, Others, PluginInfo, Setup, Source, Tool } from "./backend";
import * as steam from "./steam";

export interface Notice { good: boolean; text: string }
export interface Busy { label: string; tool: string; stage: string; done: number; total: number }

export const state = {
  loaded: false, tools: [] as Tool[], plugin: null as PluginInfo | null, checkedAt: 0, checkError: "", checking: false,
  games: [] as GameRow[], open: "", chosen: "", details: {} as Record<string, GameDetail>,
  drafts: {} as Record<string, Setup>, notices: {} as Record<string, Notice>, busy: null as Busy | null,
  tab: "game", error: "", others: null as Others | null, looking: false, sources: [] as Source[], shelf: "", notices_on: true, menu_button: null as string | null, back_buttons: false,
};
const watchers = new Set<() => void>();
export function set(change: Partial<typeof state>) { Object.assign(state, change); watchers.forEach((w) => w()); }
export function useApp() {
  const [, again] = useReducer((n: number) => n + 1, 0);
  useEffect(() => { watchers.add(again); return () => { watchers.delete(again); }; }, []);
  return state;
}

export const game = () => state.details[state.chosen] as GameDetail | undefined;
export const draftOf = (g: GameDetail): Setup => state.drafts[g.appid] ?? g.setup;
const say = (key: string, good: boolean, text: string) => set({ notices: { ...state.notices, [key]: { good, text } } });
const hush = (key: string) => { const { [key]: _, ...rest } = state.notices; set({ notices: rest }); };
const words = (e: unknown) => (e instanceof Error ? e.message : String(e));

/** A game's launch options, wherever they are kept. A launcher's own ones never pass through here. */
const keepOf = (appid: string): Keep => state.games.find((g) => g.appid === appid)?.keep ?? "steam";
const readLaunchOptions = async (appid: string) => {
  const keep = keepOf(appid);
  return keep === "own" ? "" : steam.readLaunchOptions(appid, keep === "shortcut");
};
const writeLaunchOptions = async (appid: string, options: string) => {
  const keep = keepOf(appid);
  if (keep !== "own") await steam.writeLaunchOptions(appid, options, keep === "shortcut");
};
/** The open game by our id: Steam knows some games under another one. */
const runningGame = () => {
  const id = steam.runningGame();
  return (id && state.games.find((g) => g.steam === id)?.appid) || id;
};

export async function refresh() {
  try {
    const [tools, games] = await Promise.all([backend.listTools(), backend.listGames()]);
    if (!tools.ok || !games.ok) return set({ error: tools.message || games.message, loaded: true });
    const open = games.data.running.find((a) => games.data.games.some((g) => g.appid === a)) ?? "";
    const known = games.data.games.some((g) => g.appid === state.chosen);
    set({ tools: tools.data.tools, plugin: tools.data.plugin, checkedAt: tools.data.checked_at, checkError: tools.data.check_error, notices_on: tools.data.notices, menu_button: tools.data.menu_button, back_buttons: tools.data.back_buttons,
      games: games.data.games, sources: games.data.sources });
    set({ open: runningGame() || open, error: "", loaded: true, chosen: known ? state.chosen : "" });
    if (!state.chosen) {
      const first = state.games.find((g) => g.appid === state.open) ?? state.games.find((g) => g.status !== "none") ?? state.games[0];
      if (first) set({ chosen: first.appid });
    }
    if (state.chosen) await look(state.chosen);
  } catch (e) {
    set({ error: words(e), loaded: true });
  }
}

/** Other plugins' games. Reads every game folder the first time, so the screens do not wait for it. */
export async function findOthers(again = false) {
  if (state.looking) return;
  set({ looking: true });
  const answer = await backend.findOthers(again).catch(() => null);
  set({ looking: false, ...(answer?.ok ? { others: answer.data } : {}) });
}
export const hideOthers = async () => {
  if (state.others) set({ others: { ...state.others, hidden: true } });
  await backend.hideOthers();
};

export async function look(appid: string) {
  const options = await readLaunchOptions(appid).catch(() => null);
  const answer = await backend.showGame(appid, options);
  if (answer.ok) set({ details: { ...state.details, [appid]: answer.data } });
  else say(appid, false, answer.message);
}

export function choose(appid: string) { set({ chosen: appid }); void look(appid); }
export function toRunning() {
  const open = runningGame();
  if (open && state.games.some((g) => g.appid === open) && open !== state.chosen) choose(open);
}
export function draft(g: GameDetail, kind: Kind, choice: string) {
  hush(g.appid);
  set({ drafts: { ...state.drafts, [g.appid]: { ...draftOf(g), [kind]: choice } } });
}
const forget = (appid: string) => { const { [appid]: _, ...rest } = state.drafts; set({ drafts: rest }); };

async function working(label: string, tool: string, fn: () => Promise<void>) {
  if (state.busy) return;
  set({ busy: { label, tool, stage: "", done: 0, total: 0 } });
  try { await fn(); } finally { set({ busy: null }); await refresh(); }
}

export const apply = (g: GameDetail) => working("Applying", "", async () => {
  const setup = draftOf(g);
  hush(g.appid);
  try {
    const before = await readLaunchOptions(g.appid);
    const answer = await backend.applySetup(g.appid, setup.upscaler, setup.framegen, before);
    const after = answer.data.launch_options;
    if (after !== undefined && after !== before) {
      try {
        await writeLaunchOptions(g.appid, after);
      } catch (e) {
        if (answer.ok) await backend.restoreGame(g.appid, before);
        return say(g.appid, false, `${words(e)} The game has its original files.`);
      }
    }
    if (!answer.ok) return say(g.appid, false, answer.message);
    forget(g.appid);
    say(g.appid, true, "All set. You can open the game.");
  } catch (e) {
    say(g.appid, false, words(e));
  }
});

export async function applyBest(g: GameDetail, best: Setup) {
  if (state.busy) return;
  set({ drafts: { ...state.drafts, [g.appid]: best } });
  await apply(g);
}

/** A game's menu is opening. A game we have not seen yet was just installed: the next time its menu opens, it is known. */
let asked = 0;
export function menuGame(id: string): GameRow | undefined {
  const row = state.games.find((g) => g.steam === id);
  if (!row && !state.busy && Date.now() - asked > 15000) { asked = Date.now(); void refresh(); }
  return row;
}
const MENU_BUTTON = "R4";      // for who never chose one
/** From the game's menu: its page opens to show what happens, the best setup goes in and the game starts. */
export async function fromMenu(appid: string) {
  const row = state.games.find((g) => g.appid === appid);
  if (!row) return;
  const plays = menuEntry(row).plays, open = runningGame();
  // The page always shows the open game, so this is said in a notice.
  if (plays && open && open !== appid) return tell({ good: false, title: "Another game is open", body: "Close it, then try again" }, appid);
  set({ chosen: appid, tab: "game" });
  steam.openPage();
  await look(appid);
  if (!plays || open || state.busy) return;
  const g = state.details[appid], best = g && bestSetup(g);
  if (!best) return;             // its page says why
  await applyBest(g, best);
  await look(appid);
  // Who went on to something else while it downloaded is not pulled into the game.
  if (state.details[appid].status !== "active" || state.chosen !== appid || steam.runningGame()) return;
  const menu = toolsOf(best).includes("optiscaler");
  if (menu && state.back_buttons && state.menu_button === null) await setMenuButton(MENU_BUTTON);
  if (!steam.play(row.steam)) return;     // the page already says that the game can be opened
  const news = playNews(state.details[appid].hint, menu && state.back_buttons ? state.menu_button ?? "" : "");
  if (news) tell(news, appid);
}

/** The step the check after playing offers. */
export const fix = (g: GameDetail) => working("Changing", "", async () => {
  hush(g.appid);
  const { fix: what, state: found } = g.check;
  try {
    const before = await readLaunchOptions(g.appid);
    const answer = await backend.fixGame(g.appid, what, before);
    const after = answer.data.launch_options;
    if (after !== undefined && after !== before) await writeLaunchOptions(g.appid, after);
    if (!answer.ok) return say(g.appid, false, answer.message);
    say(g.appid, true, what === "back" ? "Your own options are back." : what === "keep" ? "Done. Open the game and turn DLSS on. It should stay on." : found === "missing" ? "Changed. Open the game to see if it loads now." : "Done. Open the game and turn it on again.");
  } catch (e) {
    say(g.appid, false, words(e));
  }
});

/** Another plugin's files leave, the originals return and our setup goes in. If any step fails, all of it is undone. */
async function takeOverOne(appid: string): Promise<Notice> {
  const before = await readLaunchOptions(appid);
  const taken = await backend.takeOver(appid, before);
  if (!taken.ok) return { good: false, text: taken.message };
  const { setup, verify, launch_options: clean } = taken.data;
  let applied = false;
  try {
    let options = clean;
    if (setup.upscaler !== "none" || setup.framegen !== "none") {
      const answer = await backend.applySetup(appid, setup.upscaler, setup.framegen, clean);
      if (!answer.ok) throw new Error(answer.message);
      applied = true;
      options = answer.data.launch_options ?? clean;
    }
    if (options !== before) await writeLaunchOptions(appid, options);
  } catch (e) {
    if (applied) await backend.restoreGame(appid, before);
    const back = await backend.giveBack(appid);
    await writeLaunchOptions(appid, before).catch(() => undefined);
    return { good: false, text: back.ok ? `${words(e)} The game is as it was before.` : `${words(e)} ${back.message}` };
  }
  await backend.settle(appid);
  forget(appid);
  const done = setup.upscaler === "none" ? "The other plugin's files are out. Choose a setup below." : "Taken over. You can open the game.";
  return { good: true, text: verify ? `${done} If it doesn't start, use Verify integrity of game files in Steam.` : done };
}

export const takeOver = (appids: string[]) => working("Taking over", "", async () => {
  for (const appid of appids) {
    hush(appid);
    const { good, text } = await takeOverOne(appid).catch((e) => ({ good: false, text: words(e) }));
    say(appid, good, text);
  }
  await findOthers();
});

async function undo(appid: string, keep = keepOf(appid)): Promise<string> {
  // An added game that left Steam has no launch options any more: only our record of it goes.
  const gone = keep !== "steam" && !state.games.some((g) => g.appid === appid);
  const before = gone ? "" : await readLaunchOptions(appid);
  const answer = await backend.restoreGame(appid, before);
  if (!answer.ok) return answer.message;
  const after = answer.data.launch_options;
  if (!gone && after !== undefined && after !== before) await writeLaunchOptions(appid, after);
  forget(appid);
  return "";
}

export const restore = (g: GameDetail) => working("Restoring", "", async () => {
  const problem = await undo(g.appid).catch(words);
  say(g.appid, !problem, problem || "Back to the original game.");
});

export const install = (t: Tool) => working(t.installed ? "Updating" : "Installing", t.id, async () => {
  hush(t.id);
  const answer = await backend.installTool(t.id);
  if (!answer.ok) return say(t.id, false, answer.message);
  const { updated, waiting, failed } = answer.data;
  if (failed.length) return say(t.id, false, `Installed, but these games went back to original: ${failed.join(", ")}`);
  if (waiting.length) return say(t.id, true, `Installed. Still on the older version: ${waiting.join(", ")}`);
  if (updated.length) say(t.id, true, `Up to date, also in ${updated.join(", ")}`);
});

/** The plugin's own update: downloaded and checked here, then Decky asks and installs it. */
export const updatePlugin = () => working("Checking", "plugin", async () => {
  hush("plugin");
  const answer = await backend.fetchUpdate();
  if (!answer.ok) return say("plugin", false, answer.message);
  const { file, name, version, sha256 } = answer.data;
  if (!await steam.askDeckyToUpdate(file, name, version, sha256).catch(() => false))
    say("plugin", false, "Decky could not open its installer. Install the ZIP from the release page.");
});

export const updateAll = async () => { for (const t of state.tools.filter((x) => x.update)) await install(t); };

export const remove = (t: Tool) => working("Removing", t.id, async () => {
  hush(t.id);
  for (const g of t.games) {
    const problem = await undo(g.appid, g.keep).catch(words);
    if (problem) return say(t.id, false, `${g.name}: ${problem}`);
  }
  const answer = await backend.removeTool(t.id);
  if (!answer.ok) say(t.id, false, answer.message);
});

export async function check(force: boolean) {
  if (state.checking) return;
  set({ checking: true });
  const answer = await backend.checkUpdates(force).catch((e) => ({ ok: false, message: words(e) }));
  set({ checking: false });
  await refresh();
  set({ checkError: answer.ok ? "" : answer.message });
}

export async function change(g: GameDetail, tool: string, key: string, value: string) {
  const was = g.settings[tool]?.find((x) => x.key === key)?.value;
  const answer = await backend.setSetting(g.appid, tool, key, value);
  hush(g.appid);
  if (!answer.ok) say(g.appid, false, answer.message);
  await look(g.appid);
  // OptiScaler reads its file only as the game starts. In an open game its own key shows or hides the counter.
  if (answer.ok && key === "fps" && was !== value && state.open === g.appid && toolsOf(g.setup).includes(tool)) await steam.pressKey(steam.KEYS.fps, true).catch(() => false);
  // A switch does what it says at once. With the game open, or other choices waiting, the screen says what is left to do.
  if (answer.ok && answer.data.apply && key === "keep" && state.open !== g.appid && sameSetup(draftOf(g), g.setup)) await apply(g);
}

export const setNotices = async (on: boolean) => { set({ notices_on: on }); await backend.setNotices(on); };

/** OptiScaler's own menu, inside the open game. */
export async function openMenu(g: GameDetail) {
  hush(g.appid);
  if (!await steam.pressKey(steam.KEYS.menu, true).catch(() => false)) say(g.appid, false, "Steam did not take the key. The steps are under OptiScaler > Menu.");
}
export const setMenuButton = async (button: string) => { set({ menu_button: button }); await backend.setMenuButton(button); listenedTo = ""; await listen(); };

/** The back button is only read while a game with OptiScaler is open, so it does nothing extra anywhere else. */
let listenedTo = "";
const wantsButton = () => { const id = runningGame(), g = state.games.find((x) => x.appid === id); return !!g && toolsOf(g.setup).includes("optiscaler"); };
async function listen() {
  const now = state.menu_button && wantsButton() ? state.menu_button : "off";
  if (now === listenedTo) return;
  listenedTo = now;
  const answer = await backend.watchMenuButton(now !== "off").catch(() => null);
  if (!answer?.ok || !answer.data.works) listenedTo = "";         // tried again on the next round
}
function watchMenuButton(): () => void {
  const press = () => { if (wantsButton()) void steam.pressKey(steam.KEYS.menu, false).catch(() => undefined); };
  addEventListener("back_button", press);
  const timer = setInterval(() => void listen(), 2000);
  return () => { clearInterval(timer); removeEventListener("back_button", press); void backend.watchMenuButton(false); };
}

/** Says on the Deck's screen what a starting game uses and whether it really runs. A game that was already open when the plugin loaded is left alone. */
function watchLaunches(show: (news: News, appid: string) => void): () => void {
  let last = steam.runningGame(), since = 0, told: Told = {}, looking = false, beat = 0;
  const timer = setInterval(async () => {
    const id = steam.runningGame();
    if (id !== last) { last = id; since = id ? Date.now() / 1000 : 0; told = {}; beat = 0; }
    const seconds = Date.now() / 1000 - since;
    // Often while it starts, seldom afterwards.
    if (!since || looking || !state.notices_on || (seconds > 180 && ++beat % 6)) return;
    looking = true;
    try {
      const appid = runningGame(), answer = await backend.watchGame(appid, since - 5);
      if (!answer.ok || id !== last) return;
      const [news, after] = launchNews(answer.data, seconds, told);
      told = after;
      if (news) show(news, appid);
    } catch { /* the next round tries again */ } finally { looking = false; }
  }, 2500);
  return () => clearInterval(timer);
}

let tell: (news: News, appid: string) => void = () => undefined;
/** Runs while the plugin is loaded: download progress, notices for starting games, and a quiet look for updates. */
export function start(show: (news: News, appid: string) => void): () => void {
  tell = show;
  const stops = [watchLaunches(show), watchMenuButton()];
  const progress = (tool: string, stage: string, done: number, total: number) => {
    if (state.busy) set({ busy: { ...state.busy, tool, stage, done, total } });
  };
  addEventListener("progress", progress);
  void check(false);
  return () => { stops.forEach((stop) => stop()); removeEventListener("progress", progress); };
}

/** While a screen is shown: load, and notice games opening and closing. */
export function useLive() {
  useEffect(() => {
    toRunning();
    void refresh().then(toRunning);
    void findOthers();
    let last = runningGame();
    let beat = 0;
    const timer = setInterval(() => {
      const now = runningGame();
      // What the open game does with its upscaler shows while the person looks.
      if (now && now === state.chosen && ++beat % 4 === 0 && !state.busy) void look(now);
      if (now === last || state.busy) return;
      last = now;
      void refresh();
    }, 2000);
    return () => clearInterval(timer);
  }, []);
}
