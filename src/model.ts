// What the screens say, worked out from the data. No React here, so it is tested on its own.
import type { GameDetail, GameRow, GameStatus, Kind, Option, Others, Setup, Source, Tool, Watch } from "./backend";

export type Sign = "ok" | "can" | "get" | "wait" | "no" | "off" | "new";
export interface Line { sign: Sign; text: string }
export const NONE = "none";
const TOOL_ICONS: Record<string, string> = { optiscaler: "optiscaler", mako: "mako", helixsr: "helixsr" };
export const iconOf = (choice: string) => TOOL_ICONS[choice.split("+")[0]] ?? "none";

export function choiceName(kind: Kind, choice: string, tools: Tool[]): string {
  if (choice === NONE) return kind === "upscaler" ? "Game's own" : "Off";
  const names = choice.split("+").map((id) => tools.find((t) => t.id === id)?.name ?? id);
  const canPair = tools.length > 0 && choice === "helixsr";
  return canPair ? `${names[0]} on its own` : names.join(" + ");
}

export function setupName(setup: Setup, tools: Tool[]): string {
  const parts = (["upscaler", "framegen"] as Kind[]).filter((k) => setup[k] !== NONE).map((k) => choiceName(k, setup[k], tools));
  return parts.join(" + ") || "Original game";
}

export const sameSetup = (a: Setup, b: Setup) => a.upscaler === b.upscaler && a.framegen === b.framegen;
export const toolsOf = (s: Setup) => [s.upscaler, s.framegen].filter((x) => x !== NONE).flatMap((x) => x.split("+"));
export const missing = (s: Setup, tools: Tool[]) => tools.filter((t) => toolsOf(s).includes(t.id) && !t.installed);

const STATUS: Record<GameStatus, Line> = {
  none: { sign: "can", text: "No tool in this game" },
  active: { sign: "ok", text: "Applied to this game" },
  pending: { sign: "wait", text: "A change is waiting. Apply it again" },
  outdated: { sign: "new", text: "This game still has the older version" },
  damaged: { sign: "no", text: "A game update replaced files. Apply it again" },
  missing: { sign: "no", text: "A tool this game uses was removed. Apply again or restore" },
};
export const statusLine = (s: GameStatus) => STATUS[s];

export function rowLine(game: GameRow, draft: Setup | undefined, running: string, tools: Tool[]): Line {
  if (draft && !sameSetup(draft, game.setup)) return { sign: "wait", text: "Not applied yet" };
  if (game.status !== "none" && game.status !== "active")
    return { sign: STATUS[game.status].sign, text: { pending: "Needs applying", outdated: "Update available", damaged: "Needs repair", missing: "Needs repair" }[game.status] };
  return { sign: game.status === "none" ? "can" : "ok", text: game.appid === running ? "Playing now" : setupName(game.setup, tools) };
}

/** RecompLauncher is a single entry, so it needs no shelf of its own. */
export const shelfOf = (source: string): string => source === "recomp" ? "other" : source;
/** Shelves for the list of games: one per source that has any. No shelves when everything is from Steam. */
export function shelves(sources: Source[]): { id: string; name: string }[] {
  const full = new Map<string, { name: string; games: number }>();
  for (const s of sources) {
    const id = shelfOf(s.id), games = (full.get(id)?.games ?? 0) + s.games;
    if (games) full.set(id, { name: id === "other" ? "Other" : s.name, games });
  }
  return full.size < 2 ? [] : [{ id: "", name: "All" }, ...[...full].map(([id, s]) => ({ id, name: `${s.name} ${s.games}` }))];
}
/** Other launchers on this Deck, and whether anything is left to do for them. */
export const sourceLine = (s: Source): Line => s.text ? { sign: "wait", text: `${s.name}. ${s.text}` } : { sign: "ok", text: `${s.name}: ${count(s.games)}` };
/** Only the halves of a setup where this game has a choice. */
export const kindsOf = (game: GameDetail): Kind[] =>
  game.source === "steam" ? ["upscaler", "framegen"] : ["framegen"];

export const count = (n: number) => (n === 1 ? "1 game" : `${n} games`);
/** Who set a game up instead of us: undefined for nobody, "" when it can't be told. */
export const managedBy = (appid: string, others: Others | null) => others?.games.find((g) => g.appid === appid)?.who;
export const managedText = (who: string) => (who ? `Managed by ${who}` : "Modded by hand");
/** What a take over does, for the question before it. */
export function takeOverText(who: string, name: string): string {
  return `${who}'s files leave ${name} and the game's own files come back. Then the same kind of setup goes in from this plugin, with fresh settings, downloading what is missing.`
    + ` ${who}'s own frame generation goes too, you can choose MAKO here afterwards. If anything fails, the game goes back to how it is now.`;
}

/** What "Set it up for me" puts in: each half only where nothing speaks against it. Null when there is nothing to offer. */
export function bestSetup(g: GameDetail): Setup | null {
  if (g.status !== "none" || g.other?.found) return null;
  const good = (kind: Kind, id: string) => (option(g, kind, id)?.level === "ok" ? id : NONE);
  const best = { upscaler: good("upscaler", "optiscaler"), framegen: good("framegen", "mako") };
  return toolsOf(best).length ? best : null;
}
/** Our entry in the game's own menu in Steam. A game that has a setup is opened with Play as always, so there it leads to its page. */
export const menuEntry = (g: GameRow) => g.status === "none" ? { text: "Set it up for me and play", plays: true } : { text: "Any Frame Gen", plays: false };
/** What is left to do inside a game that was set up and opened in one go. Null when it runs by itself. */
export function playNews(hint: string, button: string): News | null {
  const todo = /^In the game, (.+)$/.exec(hint)?.[1].split(",")[0];
  return todo ? { good: true, title: todo[0].toUpperCase() + todo.slice(1), body: button ? `In the game. ${button}: OptiScaler's menu` : "In the game's graphics options" } : null;
}
/** What is known about a game before it is touched. Nothing to say about games on no list. */
export function knownLine(g: GameDetail): Line | null {
  if (g.source !== "steam" || option(g, "upscaler", "optiscaler")?.level === "no") return null;
  if (g.known.fails) return { sign: "wait", text: "Others report that OptiScaler doesn't work here" };
  if (g.known.listed) return { sign: "ok", text: `Known to work with OptiScaler${g.known.inputs.length ? `, through ${g.known.inputs.join(", ")}` : ""}` };
  return g.known.patch ? { sign: "ok", text: "OptiPatcher has a fix for this game" } : null;
}
/** A mistake in the game itself that the player has to know about, while OptiScaler is chosen for it. */
export const quirk = (g: GameDetail, draft: Setup): string =>
  g.known.reversed && toolsOf(draft).includes("optiscaler") ? "This game's DLSS option is reversed. Choose Off to turn DLSS on." : "";
const CHECKS: Record<string, Sign> = { waiting: "can", working: "ok", off: "no", idle: "wait", missing: "no" };
/** How it went the last time the game was played. */
export const checkLine = (g: GameDetail): Line | null => g.check.state ? { sign: CHECKS[g.check.state], text: g.check.text } : null;
/** What the plugin found in the game's folder. */
export function foundText(g: GameDetail): string {
  const names: Record<string, string> = { dlss: "DLSS", dlssg: "DLSS Frame Generation", fsr31: "FSR 3.1", fsr3: "FSR 3", fsr2: "FSR 2", xess: "XeSS" };
  const found = g.features.map((f) => names[f] ?? f).join(", ");
  return [g.engine, found ? `Found in the game: ${found}` : "No upscaler files found in the game", g.anticheat ? "Has anti-cheat" : ""].filter(Boolean).join(". ");
}

/** What was already said about the open game. `last` is what was running at the previous look. */
export interface Told { start?: boolean; result?: "good" | "bad"; dropped?: boolean; last?: string }
/** `uses` are the tools to show with their icons. Steam cuts long lines in a notice, so every text here is short. */
export interface News { good: boolean; title: string; body: string; uses?: { id: string; text: string }[] }
const SHORT: Record<string, string> = { optiscaler: "Opti", helixsr: "Helix", mako: "MAKO" };
export const PATIENCE = 90;     // seconds a tool gets to show up before we say it did not
/** The notice to show now, if any, and what has been said after it. At most four in one session. */
export function launchNews(w: Watch, seconds: number, told: Told): [News | null, Told] {
  if (!toolsOf(w.setup).length) return [null, told];
  const short = (id: string) => SHORT[id] ?? id;
  const news = (good: boolean, title: string, body: string, change: Told): [News, Told] => [{ good, title, body }, { ...told, ...change }];
  const list = (good: boolean, title: string, uses: { id: string; text: string }[], change: Told): [News, Told] =>
    [{ good, title, body: uses.map((u) => u.text).join(" + "), uses }, { ...told, ...change }];
  if (!told.start) return w.status === "damaged" || w.status === "missing"
    ? news(false, "Needs a repair", "Open Any Frame Gen", { start: true, result: "bad", dropped: true })
    : list(true, "Starting with", toolsOf(w.setup).map((id) => ({ id, text: short(id) })), { start: true });
  const states = w.tools.map((t) => t.state).join(), next = { ...told, last: states };
  if (!w.tools.length) return [null, told];
  if (w.tools.every((t) => t.state === "on") && told.result !== "good")
    return list(true, "Up and running", w.tools.map((t) => ({ id: t.id, text: t.text ? `${short(t.id)} ${t.text}` : short(t.id) })), { result: "good", last: states });
  const wrong = w.tools.filter((t) => t.state !== "on");
  if (!told.result) {
    if (seconds < PATIENCE) return [null, next];
    const good = !wrong.some((t) => t.state === "off" || t.state === "dropped"), said = { result: "bad", last: states } as const, [one] = wrong;
    return wrong.length > 1 ? list(good, "Not active yet", wrong.map((t) => ({ id: t.id, text: short(t.id) })), said)
      : news(good, `${short(one.id)} ${one.state === "ready" ? "is waiting" : one.state === "dropped" ? "stopped" : "isn't running"}`, one.text, said);
  }
  // Twice in a row: changing an option also turns it off for a moment.
  const dropped = w.tools.find((t) => t.state === "dropped");
  if (dropped && told.result === "good" && !told.dropped && told.last === states) return news(false, `${short(dropped.id)} stopped`, dropped.text, { dropped: true, last: states });
  return [null, next];
}

export interface ApplyButton { text: string; enabled: boolean }
export function applyButton(game: GameDetail, draft: Setup, tools: Tool[], open: boolean, busy: boolean): ApplyButton {
  if (busy) return { text: "Working", enabled: false };
  const same = sameSetup(draft, game.setup), plain = !toolsOf(draft).length;
  if (same && game.status === "none") return { text: "Nothing to apply", enabled: false };
  if (same && game.status === "active") return { text: "Applied", enabled: false };
  const text = plain ? "Remove from this game" : missing(draft, tools).some((t) => t.size_mb) ? "Download and apply" : missing(draft, tools).length ? "Install and apply"
    : !same ? "Apply" : game.status === "outdated" ? "Update in this game" : "Apply again";
  return { text, enabled: !open };
}

export function steps(game: GameDetail, draft: Setup, tools: Tool[]): Line[] {
  const used = toolsOf(draft), same = sameSetup(draft, game.setup);
  // Once it has been played, how that went says more than how it was put in.
  if (same && game.status === "active" && !["", "waiting"].includes(game.check?.state ?? "")) return [];
  if (!used.length) return [same ? STATUS.none : { sign: "wait", text: game.source === "steam" ? "Will go back to the original files" : "Will go back to how it was" }];
  const absent = missing(draft, tools), files = used.some((t) => t !== "mako");
  const reason = [option(game, "upscaler", draft.upscaler), option(game, "framegen", draft.framegen)].find((o) => o?.level === "maybe")?.reason;
  const fetched = absent.filter((t) => t.size_mb);
  const out: Line[] = [fetched.length
    ? { sign: "get", text: `To download: ${fetched.map((t) => `${t.name} (${t.size_mb} MB)`).join(", ")}` }
    : absent.length ? { sign: "get", text: `To install: ${absent.map((t) => t.name).join(", ")}` } : { sign: "ok", text: "Tools installed" }];
  if (files) out.push(same && game.status !== "none" ? { sign: "ok", text: "Original files kept safe" } : { sign: "can", text: "Original files will be kept" });
  out.push(same ? STATUS[game.status] : { sign: "wait", text: "Not applied yet" });
  if (reason) out.push({ sign: "wait", text: reason });
  if (same && game.hint && game.source === "steam" && game.check.state !== "waiting") out.push({ sign: "can", text: game.hint });
  return out;
}

export const option = (game: GameDetail, kind: Kind, id: string): Option | undefined => game.options[kind].find((o) => o.id === id);

export function optionLine(o: Option, chosen: boolean, applied: boolean, tools: Tool[]): Line {
  if (o.level === "no") return { sign: "no", text: o.reason };
  if (chosen) return { sign: "ok", text: applied ? "In use" : "Selected" };
  if (o.level === "maybe") return { sign: "wait", text: o.reason };
  const absent = tools.filter((t) => o.tools.includes(t.id) && !t.installed);
  const mb = absent.reduce((n, t) => n + t.size_mb, 0);
  if (absent.length) return { sign: "get", text: mb ? `Will be downloaded, ${mb} MB` : "Included, will be installed" };
  return { sign: "can", text: o.tools.length ? "Installed" : "Nothing added" };
}

/** Next allowed choice for the arrows of the small panel. */
export function step(game: GameDetail, kind: Kind, current: string, by: number): string {
  const all = game.options[kind].filter((o) => o.level !== "no" || o.id === current).map((o) => o.id);
  return all[(all.indexOf(current) + by + all.length) % all.length];
}

export function versionLine(t: Tool): Line {
  if (!t.installed) return { sign: "get", text: t.size_mb ? `Not installed, ${t.size_mb} MB` : "Included, not installed" };
  if (t.update) return { sign: "new", text: `${t.version} installed, ${t.latest} available` };
  return t.latest ? { sign: "ok", text: `${t.version}, up to date` } : { sign: "can", text: `${t.version}, not checked yet` };
}

/** What a tool can do about the chosen game, for the small panel. */
export function toolHere(t: Tool, game: GameDetail | undefined): { state: "install" | "update" | "use" | "settings" | "no"; line: Line } {
  if (!t.installed) return { state: "install", line: versionLine(t) };
  if (t.update) return { state: "update", line: versionLine(t) };
  if (game && toolsOf(game.setup).includes(t.id)) return { state: "settings", line: { sign: "ok", text: "In use in this game" } };
  const usable = game?.options[t.kind].some((o) => o.tools.includes(t.id) && o.level !== "no");
  if (game && !usable) return { state: "no", line: { sign: "off", text: "Doesn't work here" } };
  return { state: "use", line: versionLine(t) };
}

/** The best choice that brings a tool into a game, keeping what is already chosen when both fit. */
export function choiceWith(t: Tool, game: GameDetail, draft: Setup): string {
  const fit = game.options[t.kind].filter((o) => o.tools.includes(t.id) && o.level !== "no");
  const pair = fit.find((o) => draft[t.kind] !== NONE && o.tools.includes(draft[t.kind]));
  return (pair ?? fit.find((o) => o.id === t.id) ?? fit[0])?.id ?? draft[t.kind];
}

export function ago(seconds: number, now = Date.now() / 1000): string {
  if (!seconds) return "never";
  const m = Math.floor((now - seconds) / 60);
  return m < 1 ? "just now" : m < 60 ? `${m} min ago` : m < 1440 ? `${Math.floor(m / 60)} h ago` : `${Math.floor(m / 1440)} days ago`;
}
