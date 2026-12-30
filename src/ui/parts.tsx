import { DialogButton, Focusable, GamepadButton } from "@decky/ui";
import { useLayoutEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import qrcode from "qrcode-generator";
import type { Line, Sign as SignName } from "../model";
import type { Busy, Notice } from "../state";
import { picture } from "../steam";

const RING = "M12 3a9 9 0 1 0 .01 0z";
const SIGNS: Record<SignName, [string, string]> = {
  ok: ["M4 12.5l5.5 5.5L20 6.5", "#5be08f"], can: [RING, "#a3b8ac"],
  get: ["M12 3v11 M8 10l4 4 4-4 M4 15v5h16v-5", "#a3b8ac"], wait: [RING + " M12 7v5l3 2", "#ffc766"],
  no: ["M12 3L2 20h20z M12 10v4 M12 17h.01", "#ff9d8c"], off: ["M6 12h12", "#8fa297"],
  new: [RING + " M12 16V8 M8.5 11.5L12 8l3.5 3.5", "#8fd6ff"],
};
const ICONS: Record<string, string> = {
  games: "M4 4h7v7H4z M13 4h7v7h-7z M4 13h7v7H4z M13 13h7v7h-7z",
  game: "M7 7h10a5 5 0 0 1 5 5v2a3.5 3.5 0 0 1-6.3 2H8.3A3.5 3.5 0 0 1 2 14v-2a5 5 0 0 1 5-5z M7 10v4 M5 12h4 M16 11h.01 M18 13h.01",
  tools: "M4 6h16 M4 12h16 M4 18h16 M9 4v4 M15 10v4 M8 16v4",
  mako: "M3 16h7C10 10 13 5 19 3c-2 4-2 9 1 13h1 M3 20.5c2-1.5 4-1.5 6 0s4 1.5 6 0 4-1.5 6 0",
  optiscaler: "M14 4h6v6 M20 4l-7 7 M10 20H4v-6 M4 20l7-7",
  helixsr: "M7 3c0 6 10 6 10 12v6 M17 3c0 6-10 6-10 12v6 M8.5 6h7 M8.5 18h7",
  none: "M5 5h14v14H5z", expand: "M9 4H4v5 M4 4l6 6 M15 20h5v-5 M20 20l-6-6",
  Upscaler: "M4 20V9h11v11z M9 4h11v11", Picture: RING + " M12 3v18 M12 7h6 M12 12h9 M12 17h6", Loading: "M5 4l14 8-14 8z",
  left: "M15 5l-7 7 7 7", right: "M9 5l7 7-7 7", refresh: "M20 11a8 8 0 1 0-2 6 M20 5v6h-6",
};

export function Icon({ name, size = 20, color = "currentColor", width = 2 }: { name: string; size?: number; color?: string; width?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke={color} strokeWidth={width} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" style={{ flex: "none" }}>
      <path d={ICONS[name] ?? name} />
    </svg>
  );
}
export const Sign = ({ name, size = 16 }: { name: SignName; size?: number }) => <Icon name={SIGNS[name][0]} color={SIGNS[name][1]} size={size} width={2.6} />;

/** Steam's notice keeps its picture in a fixed box that centres nothing and has none of our styles, so these bring their own. */
export function NoticeBadge({ good }: { good: boolean }) {
  const color = SIGNS[good ? "ok" : "no"][1];
  return (
    <div style={{ width: "100%", height: "100%", display: "flex", alignItems: "center", justifyContent: "center" }}>
      <div style={{ boxSizing: "border-box", width: 26, height: 26, flex: "none", display: "flex", alignItems: "center", justifyContent: "center", borderRadius: "50%", border: `2px solid ${color}`, background: `${color}2e` }}>
        <Icon name={good ? "M5 12.5l4.5 4.5L19 7.5" : "M12 6v7 M12 17.5h.01"} color={color} size={14} width={3.4} />
      </div>
    </div>
  );
}
export const NoticeTools = ({ uses }: { uses: { id: string; text: string }[] }) => (
  <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
    {uses.map((u) => <span key={u.id} style={{ display: "inline-flex", alignItems: "center", gap: 5 }}><Icon name={u.id} size={15} color={SIGNS.ok[1]} />{u.text}</span>)}
  </div>
);

/** A QR code with the quiet edge that phone cameras need. */
export function QR({ text, size }: { text: string; size: number }) {
  const code = qrcode(0, "M");
  code.addData(text);
  code.make();
  const n = code.getModuleCount(), dark: string[] = [];
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) if (code.isDark(y, x)) dark.push(`M${x + 4} ${y + 4}h1v1h-1z`);
  return <svg role="img" aria-label="QR code" width={size} height={size} viewBox={`0 0 ${n + 8} ${n + 8}`} shapeRendering="crispEdges" style={{ background: "#fff", borderRadius: 8, alignSelf: "center" }}><path d={dark.join("")} fill="#000" /></svg>;
}
export const signColor = (name: SignName) => SIGNS[name][1];

export const Row = ({ line, dim }: { line: Line; dim?: boolean }) => (
  <div className={"afg-row" + (dim ? " afg-dim" : "")}><Sign name={line.sign} /><span>{line.text}</span></div>
);

export function Button({ look = "sub", disabled, onClick, children, className = "", label, pressed }: {
  look?: "go" | "sub" | "seg" | "card"; disabled?: boolean; onClick: () => void; children: ReactNode; className?: string; label?: string; pressed?: boolean;
}) {
  const extra = { "aria-label": label, "aria-pressed": pressed };
  return (
    <DialogButton className={`afg-btn afg-${look} ${pressed ? "afg-on" : ""} ${className}`} disabled={disabled} onClick={onClick} noFocusRing {...extra}>
      {children}
    </DialogButton>
  );
}

export interface TabItem { id: string; name: string; icon: string; sign?: SignName }
/** A row of tabs that shows names while they all fit, and only icons when they don't. L1/R1 is handled by `Bumpers`. */
export function TabRow({ items, active, onPick, big, plain }: { items: TabItem[]; active: string; onPick: (id: string) => void; big?: boolean; plain?: boolean }) {
  const box = useRef<HTMLDivElement>(null), ruler = useRef<HTMLDivElement>(null);
  const [names, setNames] = useState(true);
  const key = items.map((i) => i.name).join("|");
  useLayoutEffect(() => {
    const measure = () => {
      if (box.current && ruler.current && box.current.clientWidth) setNames(ruler.current.scrollWidth <= box.current.clientWidth);
    };
    measure();
    if (typeof ResizeObserver === "undefined" || !box.current) return;
    const watch = new ResizeObserver(measure);
    watch.observe(box.current);
    return () => watch.disconnect();
  }, [key, big]);
  const inside = (t: TabItem, named: boolean) => (
    <>
      {(!plain || !named) && <span className="afg-tabicon"><Icon name={t.icon} size={big ? 20 : 18} />{t.sign && <i><Sign name={t.sign} size={11} /></i>}</span>}
      {named && <span>{t.name}</span>}
    </>
  );
  return (
    <div ref={box} className={"afg-tabs" + (big ? " afg-big" : "") + (plain ? " afg-plain" : "")} data-names={names}>
      <div ref={ruler} className="afg-ruler" aria-hidden="true">{items.map((t) => <span key={t.id} className="afg-tab">{inside(t, true)}</span>)}</div>
      <Focusable role="tablist" flow-children="horizontal" className="afg-tablist">
        {items.map((t) => (
          <Button key={t.id} look="seg" className="afg-tab" label={t.name} pressed={t.id === active} onClick={() => onPick(t.id)}>{inside(t, names)}</Button>
        ))}
      </Focusable>
    </div>
  );
}

/** Gives L1 and R1 to a tab row, wherever the focus is inside. */
export function Bumpers({ items, active, onPick, children, className }: { items: TabItem[]; active: string; onPick: (id: string) => void; children: ReactNode; className?: string }) {
  return (
    <Focusable className={className} onButtonDown={(e) => {
      const by = e.detail.button === GamepadButton.BUMPER_LEFT ? -1 : e.detail.button === GamepadButton.BUMPER_RIGHT ? 1 : 0;
      if (!by) return;
      e.stopPropagation();
      const at = items.findIndex((t) => t.id === active);
      onPick(items[(at + by + items.length) % items.length].id);
    }}>{children}</Focusable>
  );
}

export function Art({ appid, name, w = 30 }: { appid: string; name: string; w?: number }) {
  const hue = [...name].reduce((n, c) => (n * 31 + c.charCodeAt(0)) % 360, 7), url = picture(appid);
  const letters = name.split(/\s+/).map((p) => p[0]).join("").slice(0, 2).toUpperCase();
  return (
    <span className="afg-art" style={{ width: w, height: w * 1.25, background: `linear-gradient(160deg,hsl(${hue} 45% 42%),hsl(${hue + 30} 50% 16%))` }}>
      {letters}{url && <img src={url} alt="" onError={(e) => { e.currentTarget.style.display = "none"; }} />}
    </span>
  );
}

export function Progress({ busy }: { busy: Busy }) {
  const mb = (n: number) => Math.round(n / 1e6);
  const part = busy.total ? Math.min(100, (busy.done / busy.total) * 100) : 0;
  const text = busy.stage === "downloading" ? `Downloading ${mb(busy.done)} of ${mb(busy.total)} MB` : busy.stage === "unpacking" ? "Unpacking" : busy.stage === "preparing" ? "Preparing the emulator for MAKO" : busy.label;
  return (
    <div role="status"><div className="afg-dim">{text}{busy.tool === "plugin" ? "" : ". Don't open the game yet."}</div>
      <div className="afg-bar" role="progressbar" aria-valuenow={Math.round(part)}><i className={part ? "" : "afg-idle"} style={part ? { width: `${part}%` } : {}} /></div></div>
  );
}
export const Note = ({ notice }: { notice: Notice }) => <div role="status" className={"afg-note " + (notice.good ? "afg-good" : "afg-bad")}>{notice.text}</div>;
