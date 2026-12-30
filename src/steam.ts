// Steam's own client: the open game, a game's launch options, and its picture.
import { Router } from "@decky/ui";

interface Details { strLaunchOptions?: string; strShortcutLaunchOptions?: string }
interface Apps {
  RegisterForAppDetails(appid: number, fn: (d: Details) => void): { unregister(): void };
  SetAppLaunchOptions(appid: number, options: string): unknown;
}
const apps = (): Partial<Apps> => (window as unknown as { SteamClient?: { Apps?: Partial<Apps> } }).SteamClient?.Apps ?? {};

export function runningGame(): string {
  const app = Router?.MainRunningApp as { appid?: number | string } | undefined;
  return app?.appid ? String(app.appid) : "";
}

export function readLaunchOptions(appid: string): Promise<string> {
  return new Promise((resolve, reject) => {
    const steam = apps();
    if (!steam.RegisterForAppDetails) return reject(new Error("Steam's launch options are not available."));
    let watch: { unregister(): void } | undefined;
    const end = (fn: () => void) => { clearTimeout(timer); setTimeout(() => watch?.unregister(), 0); fn(); };
    const timer = setTimeout(() => end(() => reject(new Error("Steam did not answer. Try again."))), 5000);
    watch = steam.RegisterForAppDetails(Number(appid), (d) => { if (d) end(() => resolve(d.strLaunchOptions ?? "")); });
  });
}

export async function writeLaunchOptions(appid: string, options: string): Promise<void> {
  const steam = apps();
  if (!steam.SetAppLaunchOptions) throw new Error("Steam's launch options are not available.");
  steam.SetAppLaunchOptions(Number(appid), options);
  for (let i = 0; i < 8; i++) {                 // Steam gives no answer, so read it back
    await new Promise((r) => setTimeout(r, 200));
    if ((await readLaunchOptions(appid)).trim() === options.trim()) return;
  }
  throw new Error("Steam did not save the launch options.");
}

export function picture(appid: string): string {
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
