// A small stand-in for Steam and Decky, so the plugin's real bundle (dist/index.js) runs in Chrome.
// Keys: arrows move the focus like the D-pad, Enter is A, Q and E are L1 and R1.
import "./react-global";
import * as React from "react";
import * as ReactDOM from "react-dom";
import { createRoot } from "react-dom/client";
import { afterPatch, beforePatch } from "@decky/ui/dist/utils/patcher";
import { findInReactTree, findInTree } from "@decky/ui/dist/utils/react/react";

const w = window as any, h = React.createElement;
const post = async (path: string, args: unknown[]) => {
  if (w.demo) return w.demo.answer(path, args);            // the web demo has no server (preview/demo.ts)
  const r = await fetch(path, { method: "POST", headers: { "X-Preview": "1" }, body: JSON.stringify(args) });
  const data = await r.json();
  if (data.error) throw new Error(data.error);
  return data.ok;
};

// ------------------------------------------------------------------ Steam
const lab = { open: "", menu: "", view: new URLSearchParams(location.search).get("view") ?? "small", plugin: null as any, routes: {} as Record<string, any>, modals: [] as any[], toasts: [] as any[], keys: [] as any[] };
const redraws = new Set<() => void>();
const redraw = () => redraws.forEach((f) => f());
const useRedraw = () => { const [, f] = React.useReducer((n: number) => n + 1, 0); React.useEffect(() => { redraws.add(f); return () => { redraws.delete(f); }; }, []); };
const Router = { get MainRunningApp() { return lab.open ? { appid: Number(lab.open), display_name: "Game" } : undefined; } };
w.appStore = { GetAppOverviewByAppID: (id: number) => ({ appid: id, m_gameid: id > 2 ** 31 ? `long-${id}` : String(id) }) };
const openGame = async (id: string) => { await post("/lab/open", [id]); lab.open = id; redraw(); };
w.SteamClient = { Apps: {
  RunGame(id: string) { lab.view = ""; void openGame(id.replace("long-", "")); },
  RegisterForAppDetails(id: number, fn: any) { void post("/launch/get", [String(id)]).then((o) => fn(id > 2 ** 31 ? { strShortcutLaunchOptions: o } : { strLaunchOptions: o })); return { unregister() {} }; },
  SetAppLaunchOptions(id: number, options: string) { if (id < 2 ** 31) void post("/launch/set", [String(id), options]); },
  SetShortcutLaunchOptions(id: number, options: string) { if (id > 2 ** 31) void post("/launch/set", [String(id), options]); },
}, Input: {
  ControllerKeyboardSetKeyState(key: number, down: boolean) { lab.keys.push([key, down]); },
} };
w.afgLab = lab; w.afgLab.emit = (name: string, ...args: any[]) => listeners[name]?.forEach((f) => f(...args));

// ------------------------------------------------------------------ @decky/ui
const GamepadButton = { INVALID: 0, OK: 1, CANCEL: 2, SECONDARY: 3, OPTIONS: 4, BUMPER_LEFT: 5, BUMPER_RIGHT: 6, TRIGGER_LEFT: 7, TRIGGER_RIGHT: 8, DIR_UP: 9, DIR_DOWN: 10, DIR_LEFT: 11, DIR_RIGHT: 12, SELECT: 13, START: 14 };
const known = /^(aria-|data-|on(Click|Key|Focus|Blur|Mouse|Pointer|Touch|Change)|style$|className$|role$|id$|title$|tabIndex$|children$)/;
const dom = (p: any) => Object.fromEntries(Object.entries(p).filter(([k]) => known.test(k)));
const Focusable = React.forwardRef((p: any, outer: any) => {
  const ref = React.useRef<HTMLDivElement>(null), fn = React.useRef<any>();
  fn.current = p.onButtonDown;
  React.useImperativeHandle(outer, () => ref.current);
  React.useEffect(() => {
    const on = (e: any) => fn.current?.(e);
    ref.current!.addEventListener("vgp_button", on);
    return () => ref.current?.removeEventListener("vgp_button", on);
  }, []);
  const active = p.onActivate || p.onClick;
  return h("div", { ...dom(p), ref, tabIndex: active ? 0 : undefined, onClick: p.onClick ?? p.onActivate });
});
const DialogButton = React.forwardRef((p: any, ref: any) => h("button", { type: "button", ...dom(p), ref, disabled: p.disabled, className: "DialogButton " + (p.className ?? "") }));
const box = (cls: string) => (p: any) => h("div", { ...dom(p), className: cls + " " + (p.className ?? "") });
const Field = (p: any) => h("div", { className: "s-field" }, h("span", null, p.icon, p.label), p.children, p.description && h("div", { className: "s-desc" }, p.description));
const Toggle = (p: any) => h("input", { type: "checkbox", checked: !!(p.value ?? p.checked), disabled: p.disabled, onChange: (e: any) => p.onChange?.(e.target.checked) });
const SliderField = (p: any) => h(Field, p, h("span", null, p.value), h("input", { type: "range", "aria-label": String(p.label ?? "value"), min: p.min, max: p.max, step: p.step, value: p.value, disabled: p.disabled, onChange: (e: any) => p.onChange?.(Number(e.target.value)) }));
const Dropdown = (p: any) => { const list = p.rgOptions ?? []; return h("select", { "aria-label": p.menuLabel ?? "options", disabled: p.disabled, value: list.findIndex((o: any) => o.data === p.selectedOption), onChange: (e: any) => p.onChange?.(list[Number(e.target.value)]) },
  h("option", { value: -1, disabled: true }, p.strDefaultLabel ?? ""), list.map((o: any, i: number) => h("option", { key: i, value: i }, typeof o.label === "string" ? o.label : String(o.data)))); };
const ModalRoot = (p: any) => h("div", null, p.children);
const ConfirmModal = (p: any) => { const close = () => p.closeModal?.(); return h("div", null, h("h2", null, p.strTitle), h("p", null, p.strDescription), p.children,
  h(DialogButton, { onClick: () => { p.onOK?.(); close(); } }, p.strOKButtonText ?? "OK"), h("p", null), h(DialogButton, { onClick: () => { p.onCancel?.(); close(); } }, p.strCancelButtonText ?? "Cancel")); };
const showModal = (node: any) => { const entry: any = {}; entry.Close = () => { lab.modals = lab.modals.filter((m) => m !== entry); redraw(); };
  entry.node = React.cloneElement(node, { closeModal: entry.Close }); lab.modals = [...lab.modals, entry]; redraw(); return entry; };
// A game's menu in the library, built in the layers Steam's has: src/menu.tsx patches it the same way.
const MenuItem = (p: any) => h(DialogButton, { onClick: () => { lab.menu = ""; redraw(); p.onSelected?.(); } }, p.children);
class SteamMenu extends React.Component<any> {
  shouldComponentUpdate() { return true; }
  render() { return h("div", { className: "s-menu", role: "menu" }, this.props.children, h("span", { className: "s-desc" }, "B Cancel")); }
}
const MenuFrame = (p: any) => h(SteamMenu, p);
class LibraryContextMenu extends React.Component<{ app: { appid: number } }> {
  AddToNewCollection() {} AddToFavorites() {} BuildManageSubmenu() {}
  render() {
    const { app } = this.props, item = (text: string, onSelected: () => void) => h(MenuItem, { key: text, app, onSelected } as any, text);
    const nav = { AppProperties: () => undefined }, made = h(MenuFrame, { children: [item("Play", () => void openGame(String(app.appid))), item("Add to favorites", () => undefined), item("Manage", () => undefined), item("Properties...", () => nav.AppProperties())] });
    return Object.defineProperty({ ...made }, "_store", { value: {} }) as any;      // React's development build locks what it makes, Steam's does not
  }
}
w.SP_REACT = React; w.SP_REACTDOM = ReactDOM; w.SP_JSX = { jsx: h };
w.DFL = {
  GamepadButton, Focusable, DialogButton, Field, Toggle, SliderField, Dropdown, ModalRoot, ConfirmModal, showModal, Router,
  ToggleField: (p: any) => h(Field, p, h(Toggle, p)), DropdownItem: (p: any) => h(Field, p, h(Dropdown, p)),
  ButtonItem: (p: any) => h("div", null, p.label, h(DialogButton, p), p.description && h("div", { className: "s-desc" }, p.description)),
  TextField: (p: any) => h("input", { type: "text", "aria-label": p.label ?? "text", value: p.value, onChange: p.onChange }),
  PanelSection: (p: any) => h("div", { className: "s-section" }, p.title && h("h3", null, p.title), p.children), PanelSectionRow: box("s-row"),
  DialogHeader: box("s-title"), DialogBody: box(""), DialogControlsSection: box(""), Spinner: () => h("span", null, "…"),
  gamepadDialogClasses: {}, staticClasses: { Title: "s-title" }, QuickAccessTab: { Decky: 7 }, findModuleExport: () => undefined, findModuleByExport: () => undefined, findVar: (fits: any) => [LibraryContextMenu].find(fits),
  MenuItem, afterPatch, beforePatch, findInTree, findInReactTree, findSP: () => window,
  Navigation: { Navigate: (r: string) => { if (lab.routes[r]) { lab.view = "full"; redraw(); } }, CloseSideMenus() {}, OpenQuickAccessMenu() { lab.view = "small"; redraw(); }, NavigateToExternalWeb: (u: string) => console.log("[preview] would open", u) },
};

// Decky's installer question. The preview installs nothing.
w.DeckyBackend = { call: async (route: string, file: string, name: string, version: string) => {
  if (route !== "utilities/install_plugin") throw new Error("not in the preview");
  showModal(h(ConfirmModal, { strTitle: `Update ${name}`, strOKButtonText: "Update", strDescription: `Decky asks here: do you want to update ${name} to ${version}?`, onOK: () => console.log("[preview] would install", file) }));
} };
w.DeckyPluginLoader = { uninstallPlugin: (name: string, strTitle: string, strOKButtonText: string, strDescription: string) =>
  showModal(h(ConfirmModal, { strTitle, strOKButtonText, strDescription, onOK: () => void post("/lab/uninstall", [name]) })) };

// ------------------------------------------------------------------ @decky/api
const listeners: Record<string, Set<any>> = {};
const call = (route: string, ...args: unknown[]) => post("/call/" + route, args);
w.__DECKY_SECRET_INTERNALS_DO_NOT_USE_OR_YOU_WILL_BE_FIRED_deckyLoaderAPIInit = { connect: (version: number) => ({
  _version: version, call, callable: (route: string) => (...args: unknown[]) => call(route, ...args),
  addEventListener: (e: string, f: any) => { (listeners[e] ??= new Set()).add(f); return f; }, removeEventListener: (e: string, f: any) => listeners[e]?.delete(f),
  routerHook: { addRoute: (r: string, c: any) => { lab.routes[r] = c; }, removeRoute: (r: string) => { delete lab.routes[r]; } },
  toaster: { toast: (t: any) => { lab.toasts = [...lab.toasts, t]; redraw(); setTimeout(() => { lab.toasts = lab.toasts.filter((x) => x !== t); redraw(); }, t.duration ?? 5000); return { data: t, dismiss() {} }; } }, openFilePicker: async () => { throw new Error("no files in the preview"); },
  useQuickAccessVisible: () => true,
}) };
setInterval(async () => { for (const [name, ...args] of w.demo ? w.demo.events.splice(0) : await (await fetch("/events")).json()) listeners[name]?.forEach((f) => f(...args)); }, 250);

// ------------------------------------------------------------------ controller
const press = (button: number) => (document.activeElement && document.querySelector("#deck")!.contains(document.activeElement) ? document.activeElement : document.querySelector("#deck [role=tablist]"))
  ?.dispatchEvent(new CustomEvent("vgp_button", { bubbles: true, detail: { button } }));
document.addEventListener("keydown", (e) => {
  if ((e.target as Element).matches("select, input")) return;
  const key = e.key.toLowerCase();
  if (key === "q" || key === "e") return void press(key === "q" ? 5 : 6);
  const d = ({ arrowup: [0, -1], arrowdown: [0, 1], arrowleft: [-1, 0], arrowright: [1, 0] } as Record<string, number[]>)[key];
  if (!d) return;
  e.preventDefault();
  const all = [...document.querySelectorAll<HTMLElement>("#deck button:not(:disabled), #deck [tabindex='0'], #deck input, #deck select")].filter((x) => x.offsetParent);
  const from = document.activeElement?.getBoundingClientRect();
  if (!from || !all.includes(document.activeElement as HTMLElement)) return all[0]?.focus();
  const mid = (r: DOMRect) => [r.x + r.width / 2, r.y + r.height / 2], [x, y] = mid(from);
  let best: HTMLElement | undefined, score = Infinity;
  for (const item of all) {
    const r = item.getBoundingClientRect(), [a, b] = mid(r), along = d[0] ? (a - x) * d[0] : (b - y) * d[1];
    const beside = d[0] ? Math.max(0, r.top - from.bottom, from.top - r.bottom) : Math.max(0, r.left - from.right, from.left - r.right);
    if (along > 2 && along + beside * 4 < score) { score = along + beside * 4; best = item; }
  }
  best?.focus();
  best?.scrollIntoView({ block: "nearest" });
});

// Steam marks what the D-pad is on with this class, next to the browser's own focus.
document.addEventListener("focusin", (e) => { document.querySelectorAll(".gpfocus").forEach((n) => n.classList.remove("gpfocus")); (e.target as Element).closest("#deck") && (e.target as Element).classList.add("gpfocus"); });

// ------------------------------------------------------------------ the pretend Deck
function Deck() {
  useRedraw();
  const Page = lab.routes["/any-frame-gen"];
  return h(React.Fragment, null,
    lab.view === "full" && Page && h("div", { id: "route" }, h(Page)),
    lab.view === "small" && h("div", { id: "qam" }, h("div", { className: "rail" }), h("div", { className: "body" }, lab.plugin?.titleView, lab.plugin?.content)),
    lab.menu && h(LibraryContextMenu, { app: { appid: Number(lab.menu) } }),
    h("div", { className: "bar", style: { top: 0 } }, "Steam"), h("div", { className: "bar", style: { bottom: 0 } }, "A Select   B Back"),
    h("div", { className: "s-toasts" }, lab.toasts.map((t, i) => h("div", { key: i, className: "s-toast", role: "alert", onClick: t.onClick }, h("div", { className: "pic" }, t.logo), h("div", { className: "txt" }, h("b", null, t.title), h("div", null, t.body))))),
    lab.modals.map((m, i) => h("div", { key: i, className: "s-modal", role: "dialog" }, h("div", null, m.node))));
}
const fit = () => {
  const deck = document.getElementById("deck")!, scale = Math.min(1.4, (innerWidth - 32) / 854, Math.max(0.6, (innerHeight - deck.offsetTop - 16) / 534));
  deck.style.transform = `scale(${scale})`;
};
function Lab() {
  useRedraw();
  const [games, setGames] = React.useState<any[]>([]);
  const [offline, setOffline] = React.useState(false);
  React.useEffect(() => { void call("list_games").then((r) => setGames(r.data.games)); }, []);
  const view = (name: string) => () => { lab.view = name; redraw(); };
  return h(React.Fragment, null, h("b", null, w.demo ? "Demo: sample games, nothing is downloaded" : "Preview"), h("button", { onClick: view("small") }, "Small panel"), h("button", { onClick: view("full") }, "Full screen"),
    h("label", null, "Open game: ", h("select", { id: "open", value: lab.open, onChange: (e: any) => void openGame(e.target.value) },
      h("option", { value: "" }, "none"), games.map((g) => h("option", { key: g.appid, value: g.steam || g.appid }, g.name)))),
    h("label", null, "Library menu of: ", h("select", { id: "menu", value: lab.menu, onChange: (e: any) => { lab.view = ""; lab.menu = e.target.value; redraw(); } },
      h("option", { value: "" }, "none"), games.map((g) => h("option", { key: g.appid, value: g.steam || g.appid }, g.name)))),
    h("button", { onClick: () => post("/lab/updates", [true]) }, "Publish tool updates"),
    h("button", { onClick: () => post("/lab/game_update", [true]) }, "Game update breaks files"),
    h("label", null, "After playing: ", h("select", { id: "played", value: "", onChange: (e: any) => void post("/lab/played", [e.target.value]) },
      [["", "choose"], ["works", "it worked"], ["off", "game turned it off"], ["missing", "it never loaded"]].map(([v, n]) => h("option", { key: v, value: v }, n)))),
    h("label", null, h("input", { type: "checkbox", checked: offline, onChange: (e: any) => { setOffline(e.target.checked); void post("/lab/offline", [e.target.checked]); } }), " No internet"),
    h("span", null, "Arrows: D-pad, Enter: A, Q/E: L1/R1"));
}
void (async () => {
  const url = "/index.js";
  const made = w.demo ? await w.demo.plugin() : await import(url);
  lab.plugin = made.default();
  createRoot(document.getElementById("lab")!).render(h(Lab));
  createRoot(document.getElementById("deck")!).render(h(Deck));
  if (w.demo) { addEventListener("resize", fit); setTimeout(fit, 100); }
  document.body.dataset.ready = "1";
})();
