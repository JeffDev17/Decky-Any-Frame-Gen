// The backend's operations (main.py), typed. Each answers with a Result.
import { callable } from "@decky/api";

export interface Result<T> { ok: boolean; data: T; code: string; message: string }
export type Kind = "upscaler" | "framegen";
export type Setup = Record<Kind, string>;
export type GameStatus = "none" | "active" | "pending" | "outdated" | "damaged" | "missing";

export interface Tool {
  id: string; name: string; kind: Kind; about: string; combines: string; size_mb: number; page: string;
  installed: boolean; version: string; update: boolean; latest: string; notice: string;
  games: { appid: string; name: string }[];
}
export interface PluginInfo { version: string; latest: string; update: boolean; url: string }
export interface GameRow { appid: string; name: string; setup: Setup; status: GameStatus }
export interface Option { id: string; tools: string[]; level: "ok" | "maybe" | "no"; reason: string }
export interface Setting {
  key: string; label: string; help: string; group: string; value: string; options: { value: string; name: string }[];
}
export interface GameDetail extends GameRow {
  features: string[]; anticheat: boolean; folder: string; folders: string[]; hint: string; running: boolean;
  options: Record<Kind, Option[]>; settings: Record<string, Setting[]>;
}

export const listTools = callable<[], Result<{ tools: Tool[]; plugin: PluginInfo; checked_at: number; check_error: string }>>("list_tools");
export const checkUpdates = callable<[boolean], Result<{ checked: boolean }>>("check_updates");
export const installTool = callable<[string], Result<{ version: string; updated: string[]; waiting: string[]; failed: string[] }>>("install_tool");
export const removeTool = callable<[string], Result<object>>("remove_tool");
export const listGames = callable<[], Result<{ games: GameRow[]; running: string[] }>>("list_games");
export const showGame = callable<[string, string | null], Result<GameDetail>>("show_game");
export const applySetup = callable<[string, string, string, string], Result<{ launch_options?: string; hint?: string }>>("apply_setup");
export const restoreGame = callable<[string, string], Result<{ launch_options?: string; left: string[] }>>("restore_game");
export const setSetting = callable<[string, string, string, string], Result<{ apply: boolean }>>("set_setting");
