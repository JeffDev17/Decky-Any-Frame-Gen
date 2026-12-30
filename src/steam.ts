// Steam's own client: the open game, a game's launch options, and its picture.
import { Navigation, Router } from "@decky/ui";

interface Details { strLaunchOptions?: string; strShortcutLaunchOptions?: string }
interface Apps {
  RegisterForAppDetails(appid: number, fn: (d: Details) => void): { unregister(): void };
  SetAppLaunchOptions(appid: number, options: string): unknown;
  SetShortcutLaunchOptions(appid: number, options: string): unknown;
}
const apps = (): Partial<Apps> => (window as unknown as { SteamClient?: { Apps?: Partial<Apps> } }).SteamClient?.Apps ?? {};

export function runningGame(): string {
  const app = Router?.MainRunningApp as { appid?: number | string } | undefined;
  return app?.appid ? String(app.appid) : "";
}

export function readLaunchOptions(appid: string, added = false): Promise<string> {
  return new Promise((resolve, reject) => {
    const steam = apps();
    if (!steam.RegisterForAppDetails) return reject(new Error("Steam's launch options are not available."));
    let watch: { unregister(): void } | undefined;
    const end = (fn: () => void) => { clearTimeout(timer); setTimeout(() => watch?.unregister(), 0); fn(); };
    const timer = setTimeout(() => end(() => reject(new Error("Steam did not answer. Try again."))), 5000);
    watch = steam.RegisterForAppDetails(Number(appid), (d) => { 
      const options = added ? d?.strShortcutLaunchOptions : d?.strLaunchOptions;
      if (typeof options === "string") end(() => resolve(options));
      else if (d && !added) end(() => resolve(""));     // an added game without this field is not read as empty: a write would erase it
    });
  });
}

/** `added` games are the non-Steam ones, which Steam keeps apart. */
export async function writeLaunchOptions(appid: string, options: string, added = false): Promise<void> {
  const steam = apps();
  if (!(added ? steam.SetShortcutLaunchOptions : steam.SetAppLaunchOptions)) throw new Error("Steam's launch options are not available.");
  if (added) steam.SetShortcutLaunchOptions!(Number(appid), options);
  else steam.SetAppLaunchOptions!(Number(appid), options);
  for (let i = 0; i < 8; i++) {                 // Steam gives no answer, so read it back
    await new Promise((r) => setTimeout(r, 200));
    if ((await readLaunchOptions(appid, added)).trim() === options.trim()) return;
  }
  throw new Error("Steam did not save the launch options.");
}

/** Decky's own installer. It asks before it replaces anything. False when this Decky has no such way in. */
export async function askDeckyToUpdate(file: string, name: string, version: string, sha256: string): Promise<boolean> {
  const decky = (window as unknown as { DeckyBackend?: { call?(route: string, ...args: unknown[]): Promise<unknown> } }).DeckyBackend;
  if (!decky?.call) return false;
  await decky.call("utilities/install_plugin", file, name, version, sha256, 2);     // 2 is "update"
  return true;
}

interface Pad { ulButtons: number; ulUpperButtons: number }
interface Input {
  ControllerKeyboardSetKeyState(key: number, down: boolean): void;
  RegisterForControllerStateChanges(fn: (pads: Pad[]) => void): { unregister(): void };
}
const input = (): Partial<Input> => (window as unknown as { SteamClient?: { Input?: Partial<Input> } }).SteamClient?.Input ?? {};
const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));
const INSERT = 73;                              // as Steam's own on-screen keyboard counts keys
let pressing = false;

/** Presses Insert in the open game, which opens or closes OptiScaler's menu. `leave` first goes from our screens back to the game. */
export async function pressInsert(leave: boolean): Promise<boolean> {
  const steam = input();
  if (pressing || !steam.ControllerKeyboardSetKeyState) return pressing;
  pressing = true;
  try {
    if (leave) {
      (Router as unknown as { WindowStore?: { GamepadUIMainWindowInstance?: { NavigateToRunningApp?(replace: boolean): void } } })?.WindowStore?.GamepadUIMainWindowInstance?.NavigateToRunningApp?.(false);
      Navigation.CloseSideMenus();
      await wait(700);
    }
    steam.ControllerKeyboardSetKeyState(INSERT, true);
    try { await wait(150); } finally { steam.ControllerKeyboardSetKeyState(INSERT, false); }     // looked at once per frame
    return true;
  } finally { pressing = false; }
}

/** Where Steam reports each back button: in the lower or the upper half, and which bit. */
const BACK: Record<string, [keyof Pad, number]> = { L4: ["ulUpperButtons", 9], R4: ["ulUpperButtons", 10], L5: ["ulButtons", 15], R5: ["ulButtons", 16] };
export const BACK_BUTTONS = Object.keys(BACK);

/** Calls `fn` each time the button `wanted` names goes down, also inside a game. The controller's layout stays as it is. */
export function watchBackButton(wanted: () => string, fn: () => void): () => void {
  let held = false;
  const watch = input().RegisterForControllerStateChanges?.((pads) => {
    const [half, bit] = BACK[wanted()] ?? [];
    const down = !!half && pads.some((p) => (p[half] >>> bit!) & 1);
    if (down && !held) fn();
    held = down;
  });
  return () => watch?.unregister();
}

export function picture(appid: string): string {
  if (!appid) return "";
  try {
    const store = (window as unknown as { appStore?: {
      GetAppOverviewByAppID(id: number): unknown; GetVerticalCapsuleURLForApp?(o: unknown): string;
    } }).appStore;
    const app = store?.GetAppOverviewByAppID(Number(appid));
    return app ? store?.GetVerticalCapsuleURLForApp?.(app) ?? "" : "";
  } catch {
    return "";
  }
}
