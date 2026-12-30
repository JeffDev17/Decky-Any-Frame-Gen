"""Merges what a setup needs into a game's Steam launch options, and takes exactly that out again.

Pure functions. Steam keeps the options, so the frontend reads and writes them; everything the
person typed is preserved, and `Added` records what is ours.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Tuple

COMMAND = "%command%"
_OVERRIDES = re.compile(r"(?<!\S)WINEDLLOVERRIDES=(\"[^\"]*\"|'[^']*'|\S*)")


@dataclass
class Needs:
    dlls: List[str] = field(default_factory=list)   # DLL names Wine must load from the game folder
    wrapper: str = ""                               # program that starts the game
    args: List[str] = field(default_factory=list)   # what the game itself is told, such as -dx12


@dataclass
class Added:
    dlls: List[str] = field(default_factory=list)
    wrapper: str = ""
    command: bool = False                           # we had to write %command% ourselves
    args: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Optional[Dict[str, Any]]) -> "Added":
        data = data or {}
        return cls(list(data.get("dlls", [])), data.get("wrapper", ""), bool(data.get("command")),
                   list(data.get("args", [])))


# Launchers other plugins put before %command%: decky-lsfg-vk's (~/.lsfg, older ~/lsfg) and Decky Framegen's.
_LAUNCHERS = ((re.compile(r"(?<!\S)\S*/\.?lsfg(?!\S)"), "LSFG-VK"),
              (re.compile(r"(?<!\S)\S*/fgmod(?!\S)"), "Decky Framegen"))


def other_tools(options: str) -> List[str]:
    """Frame generation tools of other plugins that these launch options start."""
    head = options.split(COMMAND, 1)[0] if COMMAND in options else ""
    return [name for pattern, name in _LAUNCHERS if pattern.search(head)]


_MAKO = re.compile(r"(?<!\S)(?:\S*/)?mako-(?:run|launch)\s+")


def runs(options: str, wrapper: str) -> bool:
    """Whether this launcher is already there, also when its path is written another way."""
    inside = "/.local/" + wrapper.split("/.local/", 1)[1] if "/.local/" in wrapper else wrapper
    return bool(re.search(r"(?<!\S)\S*%s[\"']?(?!\S)" % re.escape(inside), options))


def runs_mako(options: str) -> bool:
    return COMMAND in options and bool(_MAKO.search(options.split(COMMAND, 1)[0]))


def _bare(text: str) -> str:
    text = _squeeze(text)
    return "" if text == COMMAND else text


def without_mako(options: str) -> str:
    head, command, rest = options.partition(COMMAND)
    return _bare(_MAKO.sub("", head) + command + rest)


def take_out(options: str, dlls: List[str], managed: str = "", before: str = "") -> str:
    """Removes what another plugin added: its overrides and its launcher. When the options are exactly the ones
    it wrote (`managed`), what the person had `before` comes back."""
    text = _squeeze(options)
    if managed and " ".join(text.split()) == managed:
        text = _squeeze(before)
    without = remove(text, Added(dlls=dlls))
    if without != text:                             # it asks games not to see a Deck, together with its override
        without = re.sub(r"(?<!\S)SteamDeck=0\s+", "", without, count=1)
    head, command, rest = without.partition(COMMAND)
    if command:
        head = re.sub(r"(?<!\S)\S*/fgmod/fgmod\s+", "", head)
    return _bare(head + command + rest)


def _overridden(value: str) -> List[str]:
    names: List[str] = []
    for part in value.split(";"):
        names += [n.strip().lower() for n in part.split("=")[0].split(",") if n.strip()]
    return names


def _has(text: str, arg: str) -> bool:
    return bool(re.search(r"(?<!\S)%s(?!\S)" % re.escape(arg), text))


def _squeeze(text: str) -> str:
    return text.strip()


def add(options: str, needs: Needs) -> Tuple[str, Added]:
    text, added = _squeeze(options), Added()
    if not needs.dlls and not needs.wrapper and not needs.args:
        return text, added
    if COMMAND not in text:
        # Without %command% Steam treats the whole text as arguments of the game.
        text = (COMMAND + " " + text).strip()
        added.command = True

    if needs.wrapper and not runs(text, needs.wrapper):
        text = text.replace(COMMAND, needs.wrapper + " " + COMMAND, 1)
        added.wrapper = needs.wrapper

    head = text.split(COMMAND, 1)[0]
    found = _OVERRIDES.search(head)
    value = found.group(1).strip("\"'") if found else ""
    missing = [d for d in needs.dlls if d.lower() not in _overridden(value)]
    if missing:
        ours = ";".join("%s=n,b" % d for d in missing)
        if found:
            joined = (value.rstrip(";") + ";" + ours) if value else ours
            text = text[:found.start()] + 'WINEDLLOVERRIDES="%s"' % joined + text[found.end():]
        else:
            text = 'WINEDLLOVERRIDES="%s" %s' % (ours, text)
        added.dlls = missing
    for arg in needs.args:
        if not _has(text.split(COMMAND, 1)[1], arg):
            text = "%s %s" % (text.rstrip(), arg)
            added.args.append(arg)
    return text, added


def remove(options: str, added: Added) -> str:
    text = _squeeze(options)
    for arg in added.args:
        head, command, rest = text.partition(COMMAND)
        text = head + command + re.sub(r"\s+%s(?!\S)" % re.escape(arg), "", rest, count=1)
    if added.dlls:
        found = _OVERRIDES.search(text)
        if found:
            ours = {"%s=n,b" % d.lower() for d in added.dlls}
            parts = [p for p in found.group(1).strip("\"'").split(";") if p.strip()]
            left = [p for p in parts if p.strip().lower() not in ours]
            if len(left) != len(parts):
                if left:
                    text = text[:found.start()] + 'WINEDLLOVERRIDES="%s"' % ";".join(left) + text[found.end():]
                else:
                    text = text[:found.start()] + text[found.end():].lstrip()
    if added.wrapper:
        text = re.sub(r"(?<!\S)%s(?:\s+|$)" % re.escape(added.wrapper), "", text, count=1)
    if added.command and text.strip().startswith(COMMAND):
        text = text.strip()[len(COMMAND):]
    return _squeeze(text)


def present(options: str, added: Added) -> bool:
    """False when our part is gone, for example because the launch options were edited by hand."""
    found = _OVERRIDES.search(options)
    names = _overridden(found.group(1).strip("\"'")) if found else []
    return all(d.lower() in names for d in added.dlls) and \
        (not added.wrapper or added.wrapper in options) and all(_has(options, a) for a in added.args)
