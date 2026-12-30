// One shared state for the small panel and the full screen, and everything the person can do.
import { useEffect, useReducer } from "react";
import { addEventListener, removeEventListener } from "@decky/api";
import * as backend from "./backend";
import type { GameDetail, GameRow, Kind, PluginInfo, Setup, Tool } from "./backend";
import { readLaunchOptions, runningGame, writeLaunchOptions } from "./steam";

export interface Notice { good: boolean; text: string }
export interface Busy { label: string; tool: string; stage: string; done: number; total: number }

export const state = {
  loaded: false, tools: [] as Tool[], plugin: null as PluginInfo | null, checkedAt: 0, checkError: "", checking: false,
  games: [] as GameRow[], open: "", chosen: "", details: {} as Record<string, GameDetail>,
  drafts: {} as Record<string, Setup>, notices: {} as Record<string, Notice>, busy: null as Busy | null,
  tab: "game", error: "",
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

export async function refresh() {
  try {
    const [tools, games] = await Promise.all([backend.listTools(), backend.listGames()]);
    if (!tools.ok || !games.ok) return set({ error: tools.message || games.message, loaded: true });
    const open = games.data.running.find((a) => games.data.games.some((g) => g.appid === a)) ?? "";
    const known = games.data.games.some((g) => g.appid === state.chosen);
    set({ tools: tools.data.tools, plugin: tools.data.plugin, checkedAt: tools.data.checked_at, checkError: tools.data.check_error,
      games: games.data.games, open: runningGame() || open, error: "", loaded: true, chosen: known ? state.chosen : "" });
    if (!state.chosen) {
      const first = state.games.find((g) => g.appid === state.open) ?? state.games.find((g) => g.status !== "none") ?? state.games[0];
      if (first) set({ chosen: first.appid });
    }
    if (state.chosen) await look(state.chosen);
  } catch (e) {
    set({ error: words(e), loaded: true });
  }
}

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

async function undo(appid: string): Promise<string> {
  const before = await readLaunchOptions(appid);
  const answer = await backend.restoreGame(appid, before);
  if (!answer.ok) return answer.message;
  const after = answer.data.launch_options;
  if (after !== undefined && after !== before) await writeLaunchOptions(appid, after);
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

export const updateAll = async () => { for (const t of state.tools.filter((x) => x.update)) await install(t); };

export const remove = (t: Tool) => working("Removing", t.id, async () => {
  hush(t.id);
  for (const g of t.games) {
    const problem = await undo(g.appid).catch(words);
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
  const answer = await backend.setSetting(g.appid, tool, key, value);
  if (!answer.ok) say(g.appid, false, answer.message);
  await look(g.appid);
}

/** Runs while the plugin is loaded: download progress, and a quiet look for updates. */
export function start(): () => void {
  const progress = (tool: string, stage: string, done: number, total: number) => {
    if (state.busy) set({ busy: { ...state.busy, tool, stage, done, total } });
  };
  addEventListener("progress", progress);
  void check(false);
  return () => removeEventListener("progress", progress);
}

/** While a screen is shown: load, and notice games opening and closing. */
export function useLive() {
  useEffect(() => {
    toRunning();
    void refresh().then(toRunning);
    let last = runningGame();
    const timer = setInterval(() => {
      const now = runningGame();
      if (now === last || state.busy) return;
      last = now;
      void refresh();
    }, 2000);
    return () => clearInterval(timer);
  }, []);
}
