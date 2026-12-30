"""Reads the games a person added to Steam themselves (shortcuts.vdf). Never writes it: Steam owns the file."""
from __future__ import annotations

import re
import shlex
import struct
import zlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Tuple

_APP = re.compile(r"^[A-Za-z_][\w-]*(?:\.[A-Za-z_][\w-]*){2,}$")
_EXPORTED = re.compile(r"(?:^|/)flatpak/exports/bin/([^/]+)$")


@dataclass
class Shortcut:
    appid: str
    name: str
    exe: str = ""
    options: str = ""
    tags: List[str] = field(default_factory=list)

    @property
    def command(self) -> List[str]:
        """The Target as Steam reads it: the program and any arguments typed after it."""
        try:
            return shlex.split(self.exe) or [""]
        except ValueError:
            return [self.exe.strip('"')]

    @property
    def flatpak(self) -> str:
        """The Flatpak app this starts, or ""."""
        words = self.command
        exported = _EXPORTED.search(words[0])
        if exported:
            return exported.group(1)
        if Path(words[0]).name != "flatpak":
            return ""
        return flatpak_app(words[1:] + self.options.split())


def flatpak_app(words: List[str]) -> str:
    """The app in `run [options] <app> ...`."""
    if "run" not in words:
        return ""
    clean = (w.strip("\"'") for w in words[words.index("run") + 1:])
    return next((w for w in clean if _APP.match(w)), "")


def parse(data: bytes) -> Dict[str, Any]:
    """Valve's binary key-value format. Keys are lowercased: Steam's own spelling changed over the years."""
    def text(at: int) -> Tuple[str, int]:
        end = data.index(b"\0", at)
        return data[at:end].decode("utf-8", "replace"), end + 1

    def node(at: int, depth: int) -> Tuple[Dict[str, Any], int]:
        if depth > 8:
            raise ValueError("nested too deeply")
        out: Dict[str, Any] = {}
        while at < len(data):
            kind = data[at]
            if kind == 8:
                return out, at + 1
            key, at = text(at + 1)
            value: Any
            if kind == 0:
                value, at = node(at, depth + 1)
            elif kind == 1:
                value, at = text(at)
            elif kind == 2:
                value, at = struct.unpack_from("<i", data, at)[0], at + 4
            elif kind == 7:
                value, at = struct.unpack_from("<Q", data, at)[0], at + 8
            else:
                raise ValueError("unknown type %d" % kind)
            out[key.lower()] = value
        return out, at
    return node(0, 0)[0]


def read(home: Path) -> List[Shortcut]:
    found: Dict[str, Shortcut] = {}
    for path in sorted((home / ".local/share/Steam/userdata").glob("*/config/shortcuts.vdf")):
        try:
            entries = parse(path.read_bytes()).get("shortcuts", {})
        except (OSError, ValueError, struct.error):
            continue
        for entry in entries.values() if isinstance(entries, dict) else []:
            if not isinstance(entry, dict):
                continue
            name, exe = str(entry.get("appname", "")), str(entry.get("exe", ""))
            number = entry.get("appid") or 0
            if not isinstance(number, int) or not name:
                continue
            appid = str(number & 0xFFFFFFFF if number else zlib.crc32((exe + name).encode()) | 0x80000000)
            tags = entry.get("tags", {})
            found.setdefault(appid, Shortcut(appid, name, exe, str(entry.get("launchoptions", "")),
                                             [str(t) for t in tags.values()] if isinstance(tags, dict) else []))
    return sorted(found.values(), key=lambda s: s.name.lower())
