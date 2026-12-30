// The backend's operations (main.py), typed. Each answers with a Result.
import { callable } from "@decky/api";

export interface Result<T> { ok: boolean; data: T; code: string; message: string }
export type Kind = "upscaler" | "framegen";
export type Setup = Record<Kind, string>;
export type GameStatus = "none" | "active" | "pending" | "outdated" | "damaged" | "missing";

export interface Tool {
  id: string; name: string; kind: Kind; about: string; combines: string; size_mb: number; page: string;
  installed: boolean; version: string; update: boolean; latest: string; notice: string;
  games: { appid: string; name: string; keep: Keep }[];
}
export interface PluginInfo { version: string; latest: string; update: boolean; url: string; size_mb: number }
/** Who keeps a game's launch options: Steam (its own games or added ones), or the launcher itself. */
export type Keep = "steam" | "shortcut" | "own";
export interface Source { id: string; name: string; games: number; text: string }
/** `steam` is the game's id in Steam, "" when Steam doesn't have it. */
export interface GameRow { appid: string; name: string; source: string; detail: string; steam: string; keep: Keep; setup: Setup; status: GameStatus }
export interface Option { id: string; tools: string[]; level: "ok" | "maybe" | "no"; reason: string }
export interface Setting {
  key: string; label: string; help: string; group: string; value: string; options: { value: string; name: string }[];
}
/** What the base of games says about one. */
export interface Known { listed: boolean; fails: boolean; inputs: string[]; patch: boolean; page: string }
/** Whether the setup worked the last time the game was played, and the one step that may help. */
export interface Check { state: "" | "waiting" | "working" | "off" | "idle" | "missing"; text: string; fix: string; label: string; about: string }
export interface GameDetail extends GameRow {
  engine: string; known: Known; check: Check;
  notes: string[]; other: { found: boolean; who: string; can: boolean };
  features: string[]; anticheat: boolean; folder: string; folders: string[]; hint: string; running: boolean;
  options: Record<Kind, Option[]>; settings: Record<string, Setting[]>;
}

/** What other plugins already did on this Deck. `id` is the plugin's name in Decky. */
export interface Others {
  hidden: boolean; games: { appid: string; name: string; who: string }[]; plugins: { id: string; name: string; games: string[] }[];
}

export const findOthers = callable<[boolean], Result<Others>>("find_others");
export const hideOthers = callable<[], Result<object>>("hide_others");
export const takeOver = callable<[string, string], Result<{ launch_options: string; setup: Setup; verify: boolean }>>("take_over");
export const giveBack = callable<[string], Result<object>>("give_back");
export const settle = callable<[string], Result<object>>("settle");
export const listTools = callable<[], Result<{ tools: Tool[]; plugin: PluginInfo; notices: boolean; checked_at: number; check_error: string }>>("list_tools");
export const checkUpdates = callable<[boolean], Result<{ checked: boolean }>>("check_updates");
export const fetchUpdate = callable<[], Result<{ file: string; name: string; version: string; sha256: string }>>("fetch_update");
export const installTool = callable<[string], Result<{ version: string; updated: string[]; waiting: string[]; failed: string[] }>>("install_tool");
export const removeTool = callable<[string], Result<object>>("remove_tool");
export const listGames = callable<[], Result<{ games: GameRow[]; running: string[]; sources: Source[] }>>("list_games");
export const showGame = callable<[string, string | null], Result<GameDetail>>("show_game");
export const applySetup = callable<[string, string, string, string], Result<{ launch_options?: string; hint?: string }>>("apply_setup");
export const fixGame = callable<[string, string, string], Result<{ launch_options?: string }>>("fix_game");
/** Everything that tells why a game misbehaves, in one file. `url` is empty without a network. */
export interface Report { url: string; file: string; folder: string; minutes: number }
export const makeReport = callable<[string, string], Result<Report>>("make_report");
/** What a starting game should use, and what is really running in it. */
export interface Watch { name?: string; setup: Setup; status: GameStatus; tools: { id: string; name: string; state: "on" | "ready" | "dropped" | "off"; text: string }[] }
export const watchGame = callable<[string, number], Result<Watch>>("watch_game");
export const setNotices = callable<[boolean], Result<object>>("set_notices");
export const restoreGame = callable<[string, string], Result<{ launch_options?: string; left: string[] }>>("restore_game");
export const setSetting = callable<[string, string, string, string], Result<{ apply: boolean }>>("set_setting");
