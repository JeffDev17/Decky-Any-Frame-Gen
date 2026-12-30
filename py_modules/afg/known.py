"""What is known about games before touching them: known_games.json, made by scripts/known-games.py."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from .infrastructure import files

LIST = "https://github.com/optiscaler/OptiScaler/wiki/Compatibility-List"


def key(name: str) -> str:
    """The same game, however its name is written: no signs, accents, spaces or (year)."""
    name = re.sub(r"[™®©]|\([^)]*\)", "", name)
    plain = unicodedata.normalize("NFKD", name).lower()
    return "".join(c for c in plain if c.isalnum())


@dataclass
class Known:
    listed: bool = False
    fails: bool = False                 # others report that it does not work
    inputs: List[str] = field(default_factory=list)     # what to turn on inside the game: DLSS, FSR, XeSS
    load_as: str = ""                   # the file name this game needs
    args: str = ""                      # the launch argument this game needs
    page: str = LIST
    reversed: bool = False              # its menu has DLSS the wrong way round: Off turns it on
    patch: bool = False                 # OptiPatcher has a fix for this very program


class KnownGames:
    def __init__(self, path: Path = Path(__file__).with_name("known_games.json")):
        self.path = path
        self._data: Optional[Dict[str, Any]] = None

    @property
    def data(self) -> Dict[str, Any]:
        if self._data is None:
            read = files.read_json(self.path, {})
            self._data = {"games": read.get("games", {}), "patched": set(read.get("patched", []))}
        return self._data

    def about(self, name: str, programs: List[str]) -> Known:
        entry = self.data["games"].get(key(name))
        patch = any(p.lower() in self.data["patched"] for p in programs)
        if not entry:
            return Known(patch=patch)
        return Known(True, bool(entry.get("fails")), list(entry.get("inputs", [])), entry.get("load_as", ""),
                     entry.get("args", ""), entry.get("page", LIST), bool(entry.get("reversed")), patch)
