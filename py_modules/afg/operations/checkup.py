"""Finds out whether a setup worked once the game has been played, and what to try when it did not.

Nobody has to try things one by one: the answer comes from Steam's record of the last start and from
OptiScaler's log, and each problem comes with the one step that is most likely to solve it.
"""
from __future__ import annotations

import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from ..infrastructure import files, ini, optiscaler_log
from ..tools.base import GameContext
from ..tools.optiscaler import LOG

SAVED = ".afg-saved"


@dataclass
class Check:
    state: str = ""             # "", waiting, working, off, idle or missing
    text: str = ""
    fix: str = ""               # what FixGame can do about it
    label: str = ""
    about: str = ""

    def to_dict(self) -> Dict[str, str]:
        return asdict(self)


def look(app: Any, ctx: GameContext, record: Optional[Dict[str, Any]]) -> Check:
    if not record or "optiscaler" not in record["tools"]:
        return Check()
    folder = ctx.game.folder / record["prefs"].get("exe_dir", ".")
    name = (ctx.known.inputs or ["DLSS or FSR"])[0]
    open_now = ctx.game.steam in app.processes.running_apps()
    options = app.library.steam.own_options(ctx.game.appid)
    kept = bool(options and saved(options).exists())
    back = ("back", "Put my own options back", "The game's options as they were before the reset.") if kept else ()
    try:
        fresh = os.stat(folder / LOG).st_mtime >= record["applied_at"]
    except OSError:
        fresh = False
    if not fresh:
        if not _logging(record):
            return Check()
        if ctx.game.played <= record["applied_at"] or open_now:
            if ctx.known.reversed:
                return Check("waiting", "Play it once with DLSS set to Off. Then this page says whether it worked", *back)
            return Check("waiting", "Play it once with %s on. Then this page says whether it worked" % name, *back)
        ways = [w for w in app.tools["optiscaler"].ways(ctx) if w != record["prefs"].get("proxy")]
        if ways and not ctx.prefs.get("proxy"):
            return Check("missing", "The game started without OptiScaler", "way", "Load it another way",
                         "Puts it in as %s.dll, which this game may load instead." % ways[0])
        return Check("missing", "OptiScaler doesn't load in this game. Restore the original")

    seen = optiscaler_log.read(folder / LOG) or optiscaler_log.Session()
    if seen.on or (seen.upscaler and not open_now and seen.used >= optiscaler_log.SHORT and seen.after < optiscaler_log.SHORT):
        return Check("working", "It works: OptiScaler draws this game's picture")
    state = "off" if seen.upscaler else "idle"
    text = "The game turned %s off again" % name if seen.upscaler else \
        "OptiScaler is running, but %s is off in the game" % name
    if ctx.known.reversed:
        return Check(state, "DLSS did not stay on. Set it to Off each time you change the graphics", *back)
    if open_now:                                    # it may still be in its first menu
        return Check(state, text if seen.upscaler else "OptiScaler is running. Turn on %s in the game" % name)
    if seen.upscaler and not kept and not record["prefs"].get("keep") and app.tools["optiscaler"].can_keep(ctx):
        return Check(state, text, "keep", "Keep DLSS on",
                     "Starts the game with an order that its own menu can't undo. Change the graphics first, then play.")
    if options and options.exists() and not kept:
        return Check(state, text, "options", "Reset the game's own options",
                     "Its graphics, sound and mouse options start fresh. A copy is kept. Then turn on only %s." % name)
    return Check(state, text, *back)


def upscaler_now(ctx: GameContext, record: Dict[str, Any], since: float) -> Optional[Tuple[str, str]]:
    """The same as Tool.live, for OptiScaler in the game that opened at `since`."""
    if not _logging(record):
        return None
    name = (ctx.known.inputs or ["DLSS or FSR"])[0]
    path = ctx.game.folder / record["prefs"].get("exe_dir", ".") / LOG
    try:
        seen = optiscaler_log.read(path) if os.stat(path).st_mtime >= since else None
    except OSError:
        seen = None
    if seen is None:
        return "off", "It did not load"
    if seen.on:
        return "on", ""
    if ctx.known.reversed:
        return "dropped" if seen.upscaler else "ready", "Set DLSS to Off in-game"
    return ("dropped", "The game turned it off") if seen.upscaler else ("ready", "Turn on %s in-game" % name)


def _logging(record: Dict[str, Any]) -> bool:
    """False when the person turned the log off: then nothing can be told."""
    info = record.get("ini")
    if not info:
        return False
    try:
        return (ini.get(files.read_text(files.child(Path(record["folder"]), info["path"])), "Log", "LogToFile") or "").lower() == "true"
    except OSError:
        return False


def saved(path: Path) -> Path:
    return path.with_name(path.name + SAVED)
