import { Focusable } from "@decky/ui";
import type { GameDetail, Kind } from "../backend";
import { applyButton, managedBy, managedText, choiceName, iconOf, option, optionLine, rowLine, setupName, step, steps } from "../model";
import { apply, change, choose, draft, draftOf, game, restore, useApp } from "../state";
import { OtherHere } from "./others";
import { Art, Button, Icon, Note, Progress, Row, Sign, signColor } from "../ui/parts";

const KINDS: [Kind, string, string][] = [
  ["upscaler", "Upscaler", "Makes the game lighter to run"], ["framegen", "Frame generation", "Adds in-between frames"]];

export function Actions({ g }: { g: GameDetail }) {
  const s = useApp(), d = draftOf(g), open = s.open === g.appid;
  const button = applyButton(g, d, s.tools, open, !!s.busy), notice = s.notices[g.appid];
  return (
    <div className="afg-col">
      {steps(g, d, s.tools).map((l) => <Row key={l.text} line={l} />)}
      {open && <Note notice={{ good: false, text: "This game is open. Close it to switch tools." }} />}
      {notice && !s.busy && !(open && notice.good) && <Note notice={notice} />}
      {s.busy && <Progress busy={s.busy} />}
      <Button look="go" disabled={!button.enabled} onClick={() => void apply(g)}>{button.text}</Button>
      <Button disabled={open || !!s.busy || g.status === "none"} onClick={() => void restore(g)}>Restore original</Button>
    </div>
  );
}

/** Small panel: one row per kind, with arrows. */
export function GameSmall() {
  const s = useApp(), g = game();
  if (!g) return <Nothing />;
  const d = draftOf(g), locked = s.open === g.appid || !!s.busy;
  return (
    <>
      <OtherHere g={g} />
      {KINDS.map(([kind, title]) => (
        <Focusable key={kind} className="afg-card afg-line" flow-children="horizontal" style={{ padding: 6 }}>
          <Button className="afg-square" label={`Previous: ${title}`} disabled={locked} onClick={() => draft(g, kind, step(g, kind, d[kind], -1))}><Icon name="left" /></Button>
          <div className="afg-grow" style={{ textAlign: "center" }}><div className="afg-dim">{title}</div><b>{choiceName(kind, d[kind], s.tools)}</b></div>
          <Button className="afg-square" label={`Next: ${title}`} disabled={locked} onClick={() => draft(g, kind, step(g, kind, d[kind], 1))}><Icon name="right" /></Button>
        </Focusable>
      ))}
      <Actions g={g} />
    </>
  );
}

/** Full screen: every choice at once, with the reason when one can't be used. */
export function GameFull({ go }: { go: (tab: string) => void }) {
  const s = useApp(), g = game();
  if (!g) return <Nothing />;
  const d = draftOf(g), locked = s.open === g.appid || !!s.busy;
  const found = g.features.map((f) => ({ dlss: "DLSS", dlssg: "DLSS Frame Generation", fsr31: "FSR 3.1", xess: "XeSS" }[f] ?? f));
  return (
    <div className="afg-col" style={{ gap: 12 }}>
      <div className="afg-line" style={{ gap: 12 }}><Art appid={g.appid} name={g.name} w={34} />
        <div><h1>{g.name}</h1><span className="afg-dim">{found.length ? `Found in the game: ${found.join(", ")}` : "No upscaler files found in the game"}{g.anticheat ? ". Has anti-cheat" : ""}</span></div></div>
      <OtherHere g={g} />
      <Focusable className="afg-gamegrid" flow-children="horizontal">
        {KINDS.map(([kind, title, about]) => (
          <Focusable key={kind} className="afg-col" flow-children="vertical">
            <div><h2>{title}</h2><span className="afg-dim">{about}</span></div>
            {g.options[kind].map((o) => {
              const on = d[kind] === o.id, line = optionLine(o, on, g.setup[kind] === o.id, s.tools);
              return (
                <Button key={o.id} look="card" pressed={on} disabled={locked || o.level === "no"} onClick={() => draft(g, kind, o.id)}>
                  <Icon name={iconOf(o.id)} />
                  <span className="afg-grow"><b>{choiceName(kind, o.id, s.tools)}</b><br /><span className="afg-dim" style={line.sign === "no" ? { color: signColor("no") } : {}}>{line.text}</span></span>
                  <Sign name={line.sign} />
                </Button>
              );
            })}
            {kind === "framegen" && d.framegen === "mako" && s.tools.some((t) => t.id === "mako" && t.installed) &&
              <Button onClick={() => go("mako")}>Open MAKO controls</Button>}
          </Focusable>
        ))}
        <div className="afg-card afg-col"><span className="afg-dim">Your setup</span><h2>{setupName(d, s.tools)}</h2><Actions g={g} /></div>
      </Focusable>
      {g.folders.length > 1 && option(g, "upscaler", "optiscaler")?.level !== "no" && <Folder g={g} />}
    </div>
  );
}

function Folder({ g }: { g: GameDetail }) {
  const open = useApp().open === g.appid;
  return (
    <div className="afg-card afg-setting">
      <div className="afg-grow"><b>Program folder</b><br /><span className="afg-dim">Where the files go. Change it only if a tool doesn't show up in the game.</span></div>
      <Focusable className="afg-segs" flow-children="horizontal">
        {g.folders.slice(0, 4).map((f) => <Button key={f} look="seg" pressed={f === g.folder} disabled={open} onClick={() => void change(g, "optiscaler", "exe_dir", f)}>{f === "." ? "Main folder" : f}</Button>)}
      </Focusable>
    </div>
  );
}

export function GameList({ big, after }: { big?: boolean; after: () => void }) {
  const s = useApp();
  if (!s.games.length) return <Nothing />;
  const rows = [...s.games].sort((a, b) => Number(b.appid === s.open) - Number(a.appid === s.open) || Number(b.status !== "none") - Number(a.status !== "none"));
  return (
    <Focusable className="afg-col" flow-children="vertical">
      {rows.map((g) => {
        const who = g.status === "none" ? managedBy(g.appid, s.others) : undefined;
        const line = who === undefined ? rowLine(g, s.drafts[g.appid], s.open, s.tools) : { sign: "wait" as const, text: managedText(who) };
        return (
          <Button key={g.appid} look="card" pressed={!big && g.appid === s.chosen} onClick={() => { choose(g.appid); after(); }}>
            <Art appid={g.appid} name={g.name} w={big ? 32 : 26} />
            <span className="afg-grow"><b className="afg-cut">{g.name}</b><span className="afg-dim afg-cut">{big && g.appid === s.open ? "Playing now" : big && who === undefined ? setupName(g.setup, s.tools) : line.text}</span></span>
            {big && <span style={{ color: signColor(line.sign), fontWeight: 700 }}>{line.sign === "can" ? "" : line.sign === "ok" ? "In use" : who === undefined ? line.text : ""}</span>}
            <Sign name={line.sign} />
          </Button>
        );
      })}
    </Focusable>
  );
}

export function Nothing() {
  const s = useApp();
  return <div className="afg-card">{s.error || (s.loaded && !s.games.length ? "No Steam games found on this Deck." : "Loading")}</div>;
}
