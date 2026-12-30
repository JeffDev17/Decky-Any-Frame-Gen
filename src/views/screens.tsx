import { Focusable, Navigation, staticClasses } from "@decky/ui";
import { useState } from "react";
import type { TabItem } from "../ui/parts";
import { toolsOf } from "../model";
import { game, set, useApp, useLive } from "../state";
import { Art, Bumpers, Button, Icon, TabRow } from "../ui/parts";
import { css } from "../ui/style";
import { GameFull, GameList, GameSmall } from "./game";
import { Welcome } from "./others";
import { PluginUpdate, ToolPage, ToolsFull, ToolsSmall } from "./tools";

export const ROUTE = "/any-frame-gen";

function useTabs(full: boolean): TabItem[] {
  const s = useApp(), g = game(), used = g ? toolsOf(g.setup) : [];
  const installed = s.tools.filter((t) => t.installed).map((t): TabItem => ({ id: t.id, name: t.name, icon: t.id,
    sign: t.update ? "new" : used.includes(t.id) ? "ok" : undefined }));
  return [...(full ? [{ id: "games", name: "Games", icon: "games" }] : []), { id: "game", name: "This game", icon: "game" }, ...installed,
    { id: "tools", name: "Tools", icon: "tools", sign: s.plugin?.update || s.tools.some((t) => t.update) ? "new" : undefined }];
}
const go = (tab: string) => set({ tab });

/** The panel's title, with the way to the full screen beside it. */
export const Title = () => (
  <Focusable className={`afg ${staticClasses.Title}`} style={{ display: "flex", alignItems: "center", gap: 8, width: "100%", boxShadow: "none" }}>
    <style>{css}</style>
    <span className="afg-grow">Any Frame Gen</span>
    <Button className="afg-fit" label="Open full screen" onClick={() => { Navigation.Navigate(ROUTE); Navigation.CloseSideMenus(); }}><Icon name="expand" size={15} />Expand</Button>
  </Focusable>
);

export function SmallPanel() {
  const s = useApp(), tabs = useTabs(false), g = game();
  const [picking, setPicking] = useState(false);
  useLive();
  const tab = tabs.some((t) => t.id === s.tab) ? s.tab : "game", pick = (id: string) => { setPicking(false); go(id); };
  const where = !g ? "" : s.open === g.appid ? "Playing now" : s.open ? "Another game is open" : "Game closed";
  return (
    <Bumpers className="afg afg-panel" items={tabs} active={tab} onPick={pick}>
      <style>{css}</style>
      <TabRow items={tabs} active={tab} onPick={pick} />
      {tab === "game" && !picking && <><PluginUpdate /><Welcome go={go} /></>}
      {g && (
        <Button look="card" onClick={() => setPicking(!picking)} label={picking ? "Cancel" : `Change game, now ${g.name}`}>
          <Art appid={g.steam} name={g.name} w={28} />
          <span className="afg-grow"><span className="afg-dim">{picking ? "Choose a game" : where}</span><b className="afg-cut">{g.name}</b></span>
          <span style={{ color: "#7df0a8", fontWeight: 700 }}>{picking ? "Cancel" : "Change"}</span>
        </Button>
      )}
      {picking ? <GameList after={() => setPicking(false)} />
        : tab === "game" ? <GameSmall /> : tab === "tools" ? <ToolsSmall go={go} /> : <ToolPage id={tab} />}
    </Bumpers>
  );
}

export function FullScreen() {
  const s = useApp(), tabs = useTabs(true), g = game();
  useLive();
  const tab = tabs.some((t) => t.id === s.tab) ? s.tab : "games", isTool = !["games", "game", "tools"].includes(tab);
  const empty = s.loaded && s.tools.length > 0 && s.tools.every((t) => !t.installed);
  return (
    <Bumpers className="afg afg-full" items={tabs} active={tab} onPick={go}>
      <style>{css}</style>
      <div className="afg-head"><span className="afg-key">L1</span><div className="afg-grow"><TabRow big items={tabs} active={tab} onPick={go} /></div><span className="afg-key">R1</span></div>
      <Focusable className="afg-body" key={tab}>
        {tab === "games" && <div className="afg-col" style={{ gap: 10 }}>
          {empty && <div className="afg-card afg-line"><div className="afg-grow"><h2>Pick a game to start</h2><span className="afg-dim">Choose an upscaler or a frame generator for it. What it needs is downloaded then.</span></div></div>}
          <PluginUpdate /><Welcome go={go} />
          <h1>Your games</h1><GameList big after={() => go("game")} /></div>}
        {tab === "game" && <GameFull go={go} />}
        {tab === "tools" && <ToolsFull />}
        {isTool && g && <div className="afg-col" style={{ gap: 10, maxWidth: tab === "mako" ? 460 : 720, margin: "0 auto" }}>
          <div className="afg-line"><Icon name={tab} size={26} color="#7df0a8" /><h1 className="afg-grow">{s.tools.find((t) => t.id === tab)?.name}</h1>{tab !== "mako" && <span className="afg-dim">Settings for <b>{g.name}</b></span>}</div>
          <ToolPage id={tab} /></div>}
      </Focusable>
    </Bumpers>
  );
}
