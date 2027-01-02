// Our entry in a game's own menu in Steam's library (the Options button).
// Steam offers no way in, so its menu is patched as decky-steamgriddb does it (GPL-3.0, see NOTICE.md).
// If this Steam's menu can't be found or looks different, nothing is added and nothing else changes.
import * as decky from "@decky/ui";
import { afterPatch, beforePatch, fakeRenderComponent, findInReactTree, findInTree, findModuleByExport, findModuleExport, MenuItem, type Patch } from "@decky/ui";
import { menuEntry } from "./model";
import { fromMenu, menuGame } from "./state";

/* eslint-disable @typescript-eslint/no-explicit-any */
type Any = any;
const KEY = "any-frame-gen";

/** Only a game's own menu has Properties. Its submenus and the other menus don't. */
const isProperties = (item: Any) => !!findInReactTree(item, (x) => typeof x?.onSelected === "function" && x.onSelected.toString().includes("AppProperties"));

/** The one game this menu is for, as the menu itself says. 0 when it can't be told, or for several games at once. */
function gameOf(items: Any[]): number {
  const ids = new Set<number>();
  for (const item of items) {
    const chosen = item?.props?.rgApps;
    if (Array.isArray(chosen)) chosen.forEach((a) => ids.add(a?.appid));
    const owner = item?._owner?.pendingProps?.overview?.appid;
    if (owner) ids.add(owner);
  }
  if (!ids.size) ids.add(findInTree(items, (x: Any) => x?.app?.appid, { walkable: ["props", "children"] })?.app.appid);
  const [id] = ids;
  return ids.size === 1 && Number.isSafeInteger(id) && id > 0 ? id : 0;
}

/** Steam draws the same list again and again, so our old entry leaves before the new one goes in. */
function addTo(items: unknown) {
  try {
    if (!Array.isArray(items)) return;
    for (let i = items.length - 1; i >= 0; i--) if (items[i]?.key === KEY) items.splice(i, 1);
    const place = items.findIndex(isProperties), id = place < 0 ? 0 : gameOf(items), row = id ? menuGame(String(id)) : undefined;
    if (row) items.splice(place, 0, <MenuItem key={KEY} onSelected={() => void fromMenu(row.appid)}>{menuEntry(row).text}</MenuItem>);
  } catch { /* this Steam builds its menu another way */ }
}

/** Steam's menu for a game: newer Steam clients first, then the older ones. */
function libraryMenu(): Any {
  const its = (v: Any) => v?.prototype?.AddToNewCollection && v.prototype.AddToFavorites && v.prototype.BuildManageSubmenu;
  const found = ((decky as Any).findVar ?? findModuleExport)(its);
  if (found) return found;
  const near = findModuleByExport((e: Any) => e?.toString?.().includes("().LibraryContextMenu"));
  const wrapper = Object.values(near ?? {}).find((e: Any) => e?.toString?.().includes("navigator:"));
  return wrapper ? (fakeRenderComponent(wrapper as Any) as Any)?.type : undefined;
}

/** Puts the entry in, and answers with how to take it out. */
export function addToGameMenu(): () => void {
  const patches: Patch[] = [], seen = new Set<unknown>();
  const stop = () => { for (const p of patches.splice(0)) try { p.unpatch(); } catch { /* already out */ } };
  /** The list itself, which also changes while the menu is open. */
  const patchList = (menu: Any, list: (drawn: Any) => unknown) => {
    if (!menu?.render || seen.has(menu)) return;
    seen.add(menu);
    patches.push(afterPatch(menu, "render", (_: unknown[], drawn: Any) => { addTo(list(drawn)); return drawn; }));
    if (menu.shouldComponentUpdate) patches.push(afterPatch(menu, "shouldComponentUpdate", ([next]: Any[], changed: boolean) => { if (changed) addTo(next?.children); return changed; }));
  };
  try {
    const menu = libraryMenu();
    if (menu?.prototype?.render) {
      let inside = false;
      patches.push(afterPatch(menu.prototype, "render", (_: unknown[], drawn: Any) => {
        if (inside) addTo(drawn?.props?.children);
        else if (typeof drawn?.type === "function") {
          inside = true;
          patches.push(afterPatch(drawn, "type", (_: unknown[], made: Any) => { patchList(made?.type?.prototype, (d) => d?.props?.children?.[0]); return made; }));
        }
        return drawn;
      }));
      return stop;
    }
    const any = ((decky as Any).findVar ?? findModuleExport)((v: Any) => v?.prototype?.HideIfSubmenu && v.prototype.HideMenu && v.prototype.render);
    if (any) {
      patches.push(beforePatch(any.prototype, "render", function (this: Any) { addTo(this.props?.children); }));
      if (any.prototype.shouldComponentUpdate)
        patches.push(afterPatch(any.prototype, "shouldComponentUpdate", ([next]: Any[], changed: boolean) => { if (changed) addTo(next?.children); return changed; }));
    }
  } catch { stop(); }
  return stop;
}
