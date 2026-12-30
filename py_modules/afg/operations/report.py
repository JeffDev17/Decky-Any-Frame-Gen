"""Puts everything that tells why a game misbehaves in one text file, and offers it to a phone or computer."""
from __future__ import annotations

import difflib
import re
import time
from pathlib import Path
from typing import Any, Dict, List

from ..infrastructure.share import MINUTES
from ..result import Result
from ..tools.optiscaler import LOG
from .games import GameOperation

HALF = 400_000              # of a long log, this much of its start and of its end
KEPT = 30                   # changes of the game's options to remember
_EVENT = re.compile(r"Creating new|releasing feature|CreateFeature|\[E\]|\[W\]|patching|ScreenPercentage|not inited|can't", re.I)
_STEAM_ID = re.compile(r"\b7656119\d{10}\b")


def _text(path: Path, limit: int = HALF) -> str:
    try:
        data = path.read_bytes()
    except OSError:
        return "(not there)"
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", "replace")
    if len(data) > 2 * limit:
        data = data[:limit] + b"\n... %d bytes left out ...\n" % (len(data) - 2 * limit) + data[-limit:]
    return data.decode("utf-8", "replace")


def note_options(app: Any, appid: str, since: float) -> None:
    """While a game is open: remembers what changes in its own options, and when."""
    own = app.library.steam.own_options(appid)
    if own is None or not own.exists():
        return
    seen = app.seen_options.get(appid)
    now = _text(own)
    if not seen or seen["since"] != since:
        app.seen_options[appid] = {"since": since, "last": now, "changes": []}
        return
    if now != seen["last"]:
        lines = [x for x in difflib.unified_diff(seen["last"].splitlines(), now.splitlines(), lineterm="", n=0)
                 if not x.startswith(("---", "+++", "@@"))]
        seen["changes"] = (seen["changes"] + ["%s\n%s" % (time.strftime("%H:%M:%S"), "\n".join(lines))])[-KEPT:]
        seen["last"] = now


def _events(log: str) -> str:
    """The log's telling lines, each run of the same one counted instead of repeated."""
    out: List[List[Any]] = []
    for line in log.splitlines():
        if not _EVENT.search(line):
            continue
        words = line.split("] ", 1)[-1]
        if out and out[-1][1] == words:
            out[-1][2] += 1
        else:
            out.append([line, words, 1])
    shown = out if len(out) <= 400 else out[:200] + [["...", "", 1]] + out[-200:]
    return "\n".join(l + ("  (x%d)" % n if n > 1 else "") for l, _, n in shown)


class MakeReport(GameOperation):
    def perform(self, appid: str, options: str) -> Result:
        game, record = self.find(appid), self.app.store.record(appid) or {}
        parts: Dict[str, str] = {}
        parts["Game"] = "%s (%s), build %s, last played %s\nplugin %s, written %s" % (
            game.name, appid, game.build, time.strftime("%F %T", time.localtime(game.played)), self.app.version, time.strftime("%F %T"))
        parts["Setup"] = "\n".join("%s: %s" % (k, record.get(k)) for k in ("setup", "versions", "prefs", "launch")) + \
            "\napplied: %s" % time.strftime("%F %T", time.localtime(record.get("applied_at", 0)))
        parts["Launch options"] = options or "(none)"
        parts["Running now"] = "\n".join(self.app.processes.commands(game.steam)) or "(the game is closed)"
        folder = game.folder / record.get("prefs", {}).get("exe_dir", ".")
        own = self.app.library.steam.own_options(appid) if game.source == "steam" else None
        seen = self.app.seen_options.get(appid)
        parts["Changes the game made to its options while open"] = \
            "\n\n".join(seen["changes"]) or "(none seen)" if seen else "(not watched)"
        if game.source == "steam":
            log = _text(folder / LOG)
            parts["What happened, from OptiScaler.log"] = _events(log) or "(nothing)"
            parts["OptiScaler.ini, changed values"] = "\n".join(
                l for l in _text(folder / "OptiScaler.ini").splitlines()
                if l.startswith("[") or ("=" in l and not l.startswith(";") and not l.rstrip().endswith("=auto")))
        if own is not None:
            for path in sorted(own.parent.glob("*.ini*")):
                parts[path.name] = _text(path, 50_000)
            saved = own.parents[2]
            parts["Files the game keeps"] = "\n".join(
                "%s  %8d  %s" % (time.strftime("%F %T", time.localtime(p.stat().st_mtime)), p.stat().st_size, p.relative_to(saved))
                for p in sorted(saved.rglob("*"))[:300] if p.is_file())
        if game.source == "steam":
            parts["OptiScaler.log"] = log
        text = "\n\n".join("===== %s =====\n%s" % (k, v) for k, v in parts.items())
        text = _STEAM_ID.sub("(steam id)", text.replace(str(self.app.paths.home), "~"))
        name = "any-frame-gen-%s.txt" % (re.sub(r"[^a-z0-9]+", "-", game.name.lower()).strip("-") or appid)
        place = self.app.paths.home / "Downloads"
        target = (place if place.is_dir() else self.app.paths.home) / name
        target.write_text(text, "utf-8", errors="replace")
        return Result.success(url=self.app.share.open(name, text), file=name, minutes=MINUTES,
                              folder="Downloads" if place.is_dir() else "home")
