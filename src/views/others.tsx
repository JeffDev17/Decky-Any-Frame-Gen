// Games and plugins that were here first: seeing them, taking games over, removing the old plugin.
import { ConfirmModal, showModal } from "@decky/ui";
import type { GameDetail, Others } from "../backend";
import { count, managedText, takeOverText } from "../model";
import { findOthers, hideOthers, takeOver, useApp } from "../state";
import { Button, Icon, Note, Row } from "../ui/parts";

const ask = (games: { appid: string; name: string; who: string }[]) => {
  const one = games.length === 1, who = one ? games[0].who : "The other plugin", name = one ? games[0].name : games.map((g) => g.name).join(", ");
  showModal(<ConfirmModal strTitle={one ? `Take over ${name}?` : `Take over ${count(games.length)}?`} strOKButtonText="Take over"
    strDescription={takeOverText(who, name)} onOK={() => void takeOver(games.map((g) => g.appid))} />);
};

/** Decky's own question, so removing a plugin works the same as in its settings. */
interface Loader { uninstallPlugin?(name: string, title: string, button: string, text: string): void }
const loader = () => (window as unknown as { DeckyPluginLoader?: Loader }).DeckyPluginLoader;

/** The first time: what is already on this Deck. */
export function Welcome({ go }: { go: (tab: string) => void }) {
  const { others } = useApp();
  if (!others || others.hidden || !(others.games.length || others.plugins.length)) return null;
  const names = others.plugins.map((p) => p.name).join(", ");
  return (
    <div className="afg-card afg-col">
      <b>Already on your Deck</b>
      {names && <Row line={{ sign: "wait", text: names }} />}
      {others.games.length > 0 && <Row line={{ sign: "wait", text: `${count(others.games.length)} set up outside this plugin` }} />}
      <span className="afg-dim">They keep working. You can bring those games here one by one.</span>
      <Button look="go" onClick={() => { void hideOthers(); go("tools"); }}>See them</Button>
      <Button onClick={() => void hideOthers()}>Not now</Button>
    </div>
  );
}

/** Inside one game that something else set up. */
export function OtherHere({ g }: { g: GameDetail }) {
  const s = useApp();
  if (!g.other.found) return null;
  return (
    <div className="afg-card afg-col">
      <Row line={{ sign: "wait", text: managedText(g.other.who) }} />
      {g.other.can ? <>
        <span className="afg-dim">Leave it as it is, or bring the game here with its original files kept safe.</span>
        <Button look="go" disabled={!!s.busy || s.open === g.appid} onClick={() => ask([{ appid: g.appid, name: g.name, who: g.other.who }])}>{s.open === g.appid ? "Close the game to take over" : "Take over"}</Button>
      </> : <span className="afg-dim">Its original files can't be told apart. Remove the mod where you added it, then use Verify integrity of game files in Steam.</span>}
    </div>
  );
}

function Plugin({ p }: { p: Others["plugins"][0] }) {
  const mako = p.name === "MAKO", n = p.games.length, uninstall = loader()?.uninstallPlugin;
  const remove = () => loader()?.uninstallPlugin?.(p.id, `Remove ${p.name}?`, "Remove", mako ? "MAKO stays here with your profiles." : "No game uses it any more.");
  return (
    <div className="afg-col" style={{ gap: 6 }}>
      <Row line={n ? { sign: "wait", text: `${p.name}: still used in ${count(n)}` } : { sign: "ok", text: mako ? "MAKO: also included here, safe to remove" : `${p.name}: no game uses it` }} />
      {n ? <span className="afg-dim">Take over its games first. Removing it now would leave its files in them.</span>
        : uninstall ? <Button onClick={remove}>Remove {p.name}</Button> : <span className="afg-dim">You can remove it in Decky's settings.</span>}
    </div>
  );
}

/** The whole list, under Tools. */
export function OthersList() {
  const s = useApp(), others = s.others;
  if (!others || !(others.games.length || others.plugins.length)) return null;
  const ready = others.games.filter((g) => g.who && g.appid !== s.open);
  return (
    <div className="afg-card afg-col">
      <div className="afg-line"><h2 className="afg-grow">Other plugins</h2>
        <Button className="afg-square" label="Look for other plugins again" disabled={s.looking || !!s.busy} onClick={() => void findOthers(true)}><Icon name="refresh" size={17} /></Button></div>
      {others.games.map((g) => (
        <div key={g.appid} className="afg-col" style={{ gap: 4 }}>
          <div className="afg-line"><div className="afg-grow"><b>{g.name}</b><Row line={{ sign: "wait", text: managedText(g.who) }} dim /></div>
            {g.who && <Button className="afg-fit" label={`Take over ${g.name}`} disabled={!!s.busy || g.appid === s.open} onClick={() => ask([g])}>{g.appid === s.open ? "Playing" : "Take over"}</Button>}</div>
          {s.notices[g.appid] && <Note notice={s.notices[g.appid]} />}
          {!g.who && <span className="afg-dim">Remove the mod where you added it, then use Verify integrity in Steam.</span>}
        </div>
      ))}
      {ready.length > 1 && <Button look="go" disabled={!!s.busy} onClick={() => ask(ready)}>Take over all {ready.length}</Button>}
      {others.plugins.map((p) => <Plugin key={p.id} p={p} />)}
    </div>
  );
}
