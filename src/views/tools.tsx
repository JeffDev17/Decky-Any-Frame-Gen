import { ConfirmModal, Focusable, Navigation, showModal } from "@decky/ui";
import { useMemo, useState } from "react";
import mako from "upstream:mako";
import type { GameDetail, Setting, Tool } from "../backend";
import { ago, choiceWith, iconOf, sourceLine, toolHere, toolsOf, versionLine } from "../model";
import { change, check, draft, draftOf, game, install, openMenu, remove, set, setMenuButton, setNotices, updateAll, updatePlugin, useApp } from "../state";
import { Beta, Button, Icon, Note, Progress, Row, TabRow } from "../ui/parts";
import { Nothing } from "./game";
import { OthersList } from "./others";

const BACK_BUTTONS = ["L4", "R4", "L5", "R5"];

export function Updates() {
  const s = useApp(), count = s.tools.filter((t) => t.update).length;
  const line = s.checkError ? { sign: "no" as const, text: s.checkError }
    : count ? { sign: "new" as const, text: count === 1 ? "1 update available" : `${count} updates available` }
    : s.checkedAt ? { sign: "ok" as const, text: "All tools are up to date" } : { sign: "can" as const, text: "Not checked yet" };
  return (
    <div className="afg-card afg-col">
      <Focusable className="afg-line" flow-children="horizontal">
        <div className="afg-grow"><Row line={line} /><span className="afg-dim">Checked {ago(s.checkedAt)}</span></div>
        {count > 1 && <Button look="go" className="afg-fit" disabled={!!s.busy} onClick={() => void updateAll()}>Update all</Button>}
        <Button className="afg-square" label="Check for updates" disabled={s.checking || !!s.busy} onClick={() => void check(true)}><Icon name="refresh" size={17} /></Button>
      </Focusable>
    </div>
  );
}

/** A new version of this plugin, installed from here through Decky's own installer. */
export function PluginUpdate() {
  const s = useApp(), p = s.plugin, notice = s.notices.plugin;
  if (!p?.update) return null;
  return (
    <div className="afg-card afg-col">
      <Row line={{ sign: "new", text: `Any Frame Gen ${p.latest} is out. You have ${p.version}` }} />
      <span className="afg-dim">Your games keep their setup. Decky asks before it installs.</span>
      {notice && <Note notice={notice} />}
      {s.busy?.tool === "plugin" && <Progress busy={s.busy} />}
      <Focusable className="afg-line" flow-children="horizontal">
        <Button look="go" disabled={!!s.busy || !!s.open} onClick={() => void updatePlugin()}>{s.open ? "Close the game to update" : p.size_mb ? `Update, ${p.size_mb} MB` : "Update"}</Button>
        <Button className="afg-fit" onClick={() => Navigation.NavigateToExternalWeb(p.url)}>What's new</Button>
      </Focusable>
    </div>
  );
}

/** The notice when a game starts. */
function Notices() {
  const on = useApp().notices_on;
  return (
    <div className="afg-card afg-setting">
      <div className="afg-grow"><b>Notice when a game starts</b><br /><span className="afg-dim">Says which tools are running, and when one is not.</span></div>
      <Focusable className="afg-segs" flow-children="horizontal">
        {[true, false].map((v) => <Button key={String(v)} look="seg" pressed={v === on} onClick={() => void setNotices(v)}>{v ? "On" : "Off"}</Button>)}
      </Focusable>
    </div>
  );
}

/** OptiScaler's menu inside the game asks for a key the Deck doesn't have. */
function InGameMenu({ g, open }: { g: GameDetail; open: boolean }) {
  const s = useApp();
  return (
    <>
      <div className="afg-card afg-col">
        <div><b>OptiScaler's menu, inside the game</b><br /><span className="afg-dim">In the menu, hold the Steam button to use the right trackpad as a mouse.</span></div>
        <Button look="go" disabled={!open} onClick={() => void openMenu(g)}>{open ? "Open the menu" : "Open the game first"}</Button>
      </div>
      {s.back_buttons && <div className="afg-card afg-setting">
        <div className="afg-grow"><b>Open it with a back button</b> <Beta /><br /><span className="afg-dim">For every game with OptiScaler. Leave that button free in the layout.</span></div>
        <Focusable className="afg-segs" flow-children="horizontal">
          {["", ...BACK_BUTTONS].map((b) => <Button key={b} look="seg" pressed={b === (s.menu_button ?? "")} onClick={() => void setMenuButton(b)}>{b || "None"}</Button>)}
        </Focusable>
      </div>}
      <div className="afg-card afg-col">
        <div><b>By hand, for this game</b><br /><span className="afg-dim">The menu opens with the Insert key. To put it on a button:</span></div>
        <ol className="afg-steps">
          <li>With the game open, press the Steam button and go to <b>Controller settings</b> &gt; <b>Edit layout</b></li>
          <li>Turn on <b>Enable back grip buttons</b></li>
          <li>Pick a button and give it the keyboard key <b>Insert</b></li>
        </ol>
      </div>
    </>
  );
}

/** Emulators, recomps and other stores on this Deck. */
function Launchers() {
  const found = useApp().sources.filter((x) => x.id !== "steam");
  if (!found.length) return null;
  return <div className="afg-card afg-col"><h2>Also on this Deck</h2>{found.map((x) => <Row key={x.id} line={sourceLine(x)} />)}</div>;
}

function Extra({ t }: { t: Tool }) {
  const s = useApp(), notice = s.notices[t.id];
  return (
    <>
      {t.notice && <Row line={{ sign: "wait", text: t.notice }} />}
      {notice && <Note notice={notice} />}
      {s.busy?.tool === t.id && <Progress busy={s.busy} />}
    </>
  );
}

export function ToolsSmall({ go }: { go: (tab: string) => void }) {
  const s = useApp(), g = game();
  return (
    <>
      <PluginUpdate />
      <Updates />
      <Notices />
      <Launchers />
      <OthersList />
      {s.tools.map((t) => {
        const { state, line } = toolHere(t, g);
        const text = { install: "Install", update: "Update", use: "Use", settings: "Settings", no: "Not here" }[state];
        const act = () => {
          if (state === "install" || state === "update") return void install(t);
          if (state === "settings") return go(t.id);
          if (g) { draft(g, t.kind, choiceWith(t, g, draftOf(g))); go("game"); }
        };
        return (
          <div key={t.id} className="afg-card afg-col">
            <div className="afg-line"><Icon name={iconOf(t.id)} color={t.installed ? "#7df0a8" : "#8fa297"} size={22} />
              <div className="afg-grow"><b>{t.name}</b><Row line={line} dim /></div>
              <div style={{ width: 84 }}><Button look={state === "settings" || state === "no" ? "sub" : "go"} disabled={state === "no" || !!s.busy || (state === "use" && !g)} onClick={act}>{text}</Button></div></div>
            <Extra t={t} />
          </div>
        );
      })}
    </>
  );
}

export function ToolsFull() {
  const s = useApp();
  const ask = (t: Tool) => {
    const n = t.games.length, games = n === 1 ? "1 game" : `${n} games`;
    showModal(<ConfirmModal strTitle={`Remove ${t.name}?`} strOKButtonText={n ? `Restore ${games} and remove` : "Remove"} onOK={() => void remove(t)}
      strDescription={n ? `${t.games.map((g) => g.name).join(", ")} will go back to the original files first.` : "No game is using it. You can install it again any time."} />);
  };
  return (
    <div className="afg-col" style={{ gap: 10 }}>
      <PluginUpdate />
      <Updates />
      <Notices />
      <Launchers />
      <OthersList />
      {s.tools.map((t) => {
        const open = t.games.some((g) => g.appid === s.open), n = t.games.length;
        return (
          <div key={t.id} className="afg-card afg-col">
            <div className="afg-toolgrid"><Icon name={iconOf(t.id)} color={t.installed ? "#7df0a8" : "#8fa297"} size={30} />
              <div><h2>{t.name}</h2>{t.about}<br /><span className="afg-dim">{t.combines}</span></div>
              <div className="afg-col" style={{ gap: 4 }}><Row line={versionLine(t)} />{t.installed && <span className="afg-dim">{n ? `Used in ${n === 1 ? t.games[0].name : `${n} games`}` : "Not used in any game yet"}</span>}</div>
              <Focusable className="afg-col" flow-children="vertical" style={{ gap: 6 }}>
                {(!t.installed || t.update) && <Button look="go" disabled={!!s.busy} onClick={() => void install(t)}>{t.installed ? "Update" : "Install"}</Button>}
                {t.installed && <Button disabled={!!s.busy || open} onClick={() => ask(t)}>{open ? "Close the game" : "Remove"}</Button>}
              </Focusable></div>
            <Extra t={t} />
          </div>
        );
      })}
      <span className="afg-dim">Any Frame Gen {s.plugin?.version}. Free and open source (GPL-3.0). MAKO's own panel is by Eugenio Segala.</span>
    </div>
  );
}

function UseHere({ t }: { t: Tool }) {
  const s = useApp(), g = game();
  if (!g || toolsOf(g.setup).includes(t.id)) return null;
  const { state } = toolHere({ ...t, update: false }, g), waiting = toolsOf(draftOf(g)).includes(t.id);
  if (state === "no") return <Row line={{ sign: "off", text: `${t.name} doesn't work in ${g.name}` }} />;
  return (
    <div className="afg-card afg-col">
      <Row line={{ sign: waiting ? "wait" : "can", text: waiting ? `Chosen for ${g.name}, not applied yet` : `Not used in ${g.name}` }} />
      <Button disabled={!!s.busy} onClick={() => { draft(g, t.kind, choiceWith(t, g, draftOf(g))); set({ tab: "game" }); }}>{waiting ? "Go and apply it" : "Use in this game"}</Button>
    </div>
  );
}

export function ToolPage({ id }: { id: string }) {
  const s = useApp(), t = s.tools.find((x) => x.id === id), g = game();
  const [group, setGroup] = useState("");
  if (!t || !g) return <Nothing />;
  if (id === "mako") return <><UseHere t={t} /><MakoPanel /></>;
  const all = g.settings[id] ?? [], groups = [...new Set(all.map((x) => x.group)), ...(id === "optiscaler" && toolsOf(g.setup).includes(id) ? ["Menu"] : [])], active = groups.includes(group) ? group : groups[0];
  const items = groups.map((name) => ({ id: name, name, icon: name }));
  const open = s.open === g.appid && toolsOf(g.setup).includes(id);
  return (
    <div className="afg-col" style={{ gap: 10 }}>
      <UseHere t={t} />
      {items.length > 1 && <TabRow plain items={items} active={active} onPick={setGroup} />}
      {open && active !== "Menu" && <Row line={{ sign: "wait", text: "Changes show up after the game restarts" }} />}
      {s.busy && <Progress busy={s.busy} />}
      {!s.busy && s.notices[g.appid] && <Note notice={s.notices[g.appid]} />}
      {!s.busy && g.status === "pending" && toolsOf(g.setup).includes(id) && <Note notice={{ good: false, text: "A change is waiting. Apply it again under This game." }} />}
      {all.filter((x) => x.group === active).map((x) => <Control key={x.key} x={x} disabled={!!s.busy} onPick={(v) => void change(g, id, x.key, v)} />)}
      {id === "optiscaler" && toolsOf(g.setup).includes(id) && active === "Menu" && <InGameMenu g={g} open={open} />}
      {!all.length && <div className="afg-card">HelixSR has nothing to set here. Pick how it runs under This game: inside OptiScaler, or on its own in games with FSR 3.1.</div>}
    </div>
  );
}

const Control = ({ x, disabled, onPick }: { x: Setting; disabled: boolean; onPick: (value: string) => void }) => (
  <div className="afg-card afg-setting">
    <div className="afg-grow"><b>{x.label}</b><br /><span className="afg-dim">{x.help}</span></div>
    <Focusable className="afg-segs" flow-children="horizontal">
      {x.options.map((o) => <Button key={o.value} look="seg" pressed={o.value === x.value} disabled={disabled} onClick={() => onPick(o.value)}>{o.name}</Button>)}
    </Focusable>
  </div>
);

let embedded: ReturnType<typeof mako> | null = null;
/** MAKO's own plugin object, made once: it also watches Steam's frame limit and its recording shortcut. */
export function startMako(): () => void {
  try { embedded = mako(); } catch (e) { console.error("[Any Frame Gen] MAKO's panel did not load", e); }
  return () => { embedded?.onDismount?.(); embedded = null; };
}
function MakoPanel() {
  const content = useMemo(() => embedded?.content, []);
  return <div className="afg-mako">{content ?? "MAKO's panel could not be loaded."}</div>;
}
