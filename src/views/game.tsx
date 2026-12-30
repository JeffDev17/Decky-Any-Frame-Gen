import { Focusable } from "@decky/ui";
import { useEffect, useRef, useState } from "react";
import type { GameDetail, GameRow, Kind, Report, Source } from "../backend";
import { bestSetup, checkLine, foundText, knownLine, kindsOf, shelves, applyButton, managedBy, managedText, choiceName, iconOf, option, optionLine, rowLine, sameSetup, setupName, step, steps } from "../model";
import { apply, applyBest, change, choose, draft, draftOf, fix, game, getReport, restore, set, useApp } from "../state";
import { OtherHere } from "./others";
import { Art, Button, Icon, Note, Progress, QR, Row, Sign, signColor } from "../ui/parts";

const KINDS: [Kind, string, string][] = [
  ["upscaler", "Upscaler", "Makes the game lighter to run"], ["framegen", "Frame generation", "Adds in-between frames"]];

const Notes = ({ g }: { g: GameDetail }) => <>{g.notes.map((text) => <Row key={text} line={{ sign: "can", text }} dim />)}</>;
/** Why nothing can be chosen, when this game has to be set up somewhere else. */
const Elsewhere = ({ g }: { g: GameDetail }) => {
  const reason = g.source !== "steam" && option(g, "framegen", "mako")?.level === "no" ? option(g, "framegen", "mako")!.reason : "";
  return reason ? <div className="afg-card"><Row line={{ sign: "wait", text: reason }} /></div> : null;
};

/** After playing: did it work, and the one step that may help. */
function Checkup({ g }: { g: GameDetail }) {
  const s = useApp(), line = sameSetup(draftOf(g), g.setup) ? checkLine(g) : null;
  if (!line || s.busy) return null;
  return (
    <>
      <Row line={line} />
      {g.check.fix && s.open !== g.appid && <>
        <span className="afg-dim">{g.check.about}</span>
        <Button onClick={() => void fix(g)}>{g.check.label}</Button></>}
      {g.check.state !== "waiting" && <ReportCard key={g.appid} g={g} />}
    </>
  );
}

/** The logs and options of this game in one file, picked up by a phone or computer. */
function ReportCard({ g }: { g: GameDetail }) {
  const [found, setFound] = useState<Report | string>(""), [busy, setBusy] = useState(false), card = useRef<HTMLDivElement>(null);
  useEffect(() => { card.current?.scrollIntoView({ block: "start" }); }, [found]);   // the code has to be on screen to be scanned
  const get = async () => { setBusy(true); setFound(await getReport(g.appid)); setBusy(false); };
  if (typeof found === "string") return (
    <>
      {found && <Note notice={{ good: false, text: found }} />}
      <Button disabled={busy} onClick={() => void get()}>{busy ? "Collecting" : "Get a report"}</Button>
    </>
  );
  return (
    <div className="afg-col" ref={card}>
      {found.url ? <>
        <QR text={found.url} size={150} />
        <span>Scan it with your phone, or open this on a computer on the same Wi-Fi:</span>
        <b style={{ overflowWrap: "anywhere" }}>{found.url}</b>
        <span className="afg-dim">{`It holds this game's logs, options and launch options. The address stops after ${found.minutes} minutes.`}</span></>
        : <span>{`No network. The report is in the Deck's ${found.folder} folder: ${found.file}`}</span>}
      <Button onClick={() => setFound("")}>Close the report</Button>
    </div>
  );
}

export function Actions({ g, small }: { g: GameDetail; small?: boolean }) {
  const s = useApp(), d = draftOf(g), open = s.open === g.appid;
  const known = g.check.state && g.check.state !== "waiting" ? null : knownLine(g), button = applyButton(g, d, s.tools, open, !!s.busy), notice = s.notices[g.appid];
  const best = sameSetup(d, g.setup) ? bestSetup(g) : null;
  return (
    <div className="afg-col">
      {steps(g, d, s.tools).map((l) => <Row key={l.text} line={l} />)}
      {known && <Row line={known} />}
      {!small && <Checkup g={g} />}
      {open && <Note notice={{ good: false, text: "This game is open. Close it to switch tools." }} />}
      {notice && !s.busy && !(notice.good && (open || !["", "waiting"].includes(g.check.state))) && <Note notice={notice} />}
      {s.busy && <Progress busy={s.busy} />}
      {best && !s.busy
        ? <><span className="afg-dim">{`Best for this game: ${setupName(best, s.tools)}`}</span>
          <Button look="go" disabled={open} onClick={() => void applyBest(g, best)}>Set it up for me</Button></>
        : <Button look="go" disabled={!button.enabled} onClick={() => void apply(g)}>{button.text}</Button>}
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
      <Elsewhere g={g} />
      {g.check.state && <div className="afg-col"><Checkup g={g} /></div>}
      {KINDS.filter(([k]) => kindsOf(g).includes(k)).map(([kind, title]) => (
        <Focusable key={kind} className="afg-card afg-line" flow-children="horizontal" style={{ padding: 6 }}>
          <Button className="afg-square" label={`Previous: ${title}`} disabled={locked} onClick={() => draft(g, kind, step(g, kind, d[kind], -1))}><Icon name="left" /></Button>
          <div className="afg-grow" style={{ textAlign: "center" }}><div className="afg-dim">{title}</div><b>{choiceName(kind, d[kind], s.tools)}</b></div>
          <Button className="afg-square" label={`Next: ${title}`} disabled={locked} onClick={() => draft(g, kind, step(g, kind, d[kind], 1))}><Icon name="right" /></Button>
        </Focusable>
      ))}
      <Notes g={g} />
      <Actions g={g} small />
    </>
  );
}

/** Full screen: every choice at once, with the reason when one can't be used. */
export function GameFull({ go }: { go: (tab: string) => void }) {
  const s = useApp(), g = game();
  if (!g) return <Nothing />;
  const d = draftOf(g), locked = s.open === g.appid || !!s.busy;
  return (
    <div className="afg-col" style={{ gap: 12 }}>
      <div className="afg-line" style={{ gap: 12 }}><Art appid={g.steam} name={g.name} w={34} />
        <div><h1>{g.name}</h1><span className="afg-dim">{g.source !== "steam" ? where(g, s.sources) : foundText(g)}</span></div></div>
      <OtherHere g={g} />
      <Focusable className={`afg-gamegrid ${kindsOf(g).length === 1 ? "afg-one" : ""}`} flow-children="horizontal">
        {KINDS.filter(([k]) => kindsOf(g).includes(k)).map(([kind, title, about]) => (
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
        <div className="afg-card afg-col"><span className="afg-dim">Your setup</span><h2>{setupName(d, s.tools)}</h2><Notes g={g} /><Actions g={g} /></div>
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

/** "EmuDeck, Dolphin" */
const where = (g: GameRow, sources: Source[]) => [...new Set([g.source === "other" ? "" : sources.find((x) => x.id === g.source)?.name, g.detail])].filter(Boolean).join(", ");

export function GameList({ big, after }: { big?: boolean; after: () => void }) {
  const s = useApp();
  if (!s.games.length) return <Nothing />;
  const all = shelves(s.sources), shelf = all.some((x) => x.id === s.shelf) ? s.shelf : "";
  const rows = s.games.filter((g) => !shelf || g.source === shelf).sort((a, b) => Number(b.appid === s.open) - Number(a.appid === s.open) || Number(b.status !== "none") - Number(a.status !== "none"));
  return (
    <Focusable className="afg-col" flow-children="vertical">
      {all.length > 0 && <Focusable className="afg-segs" flow-children="horizontal">
        {all.map((x) => <Button key={x.id} look="seg" pressed={x.id === shelf} onClick={() => set({ shelf: x.id })}>{x.name}</Button>)}</Focusable>}
      {rows.map((g) => {
        const who = g.status === "none" ? managedBy(g.appid, s.others) : undefined;
        const line = who === undefined ? rowLine(g, s.drafts[g.appid], s.open, s.tools) : { sign: "wait" as const, text: managedText(who) };
        return (
          <Button key={g.appid} look="card" pressed={!big && g.appid === s.chosen} onClick={() => { choose(g.appid); after(); }}>
            <Art appid={g.steam} name={g.name} w={big ? 32 : 26} />
            <span className="afg-grow"><b className="afg-cut">{g.name}</b><span className="afg-dim afg-cut">{big && g.appid === s.open ? "Playing now" : g.source !== "steam" && line.sign === "can" ? where(g, s.sources) : big && who === undefined ? setupName(g.setup, s.tools) : line.text}</span></span>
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
  return <div className="afg-card">{s.error || (s.loaded && !s.games.length ? "No games found on this Deck." : "Loading")}</div>;
}
