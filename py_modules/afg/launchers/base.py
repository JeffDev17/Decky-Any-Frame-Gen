"""The contract for programs that bring their own games: emulators, recomps, other stores."""
from __future__ import annotations

from pathlib import Path
from typing import List, Optional, Tuple

from ..infrastructure.shortcuts import Shortcut
from ..infrastructure.steam import Game

WRAPPER = ".local/bin/mako-run"         # MAKO's launcher, inside the home folder


class Launcher:
    id = ""
    name = ""
    folders: Tuple[str, ...] = ()       # one of these in the home folder means it is installed
    empty = ""                          # what to do when it is installed and none of its games are known

    def __init__(self, home: Path):
        self.home = home

    @property
    def wrapper(self) -> str:
        return str(self.home / WRAPPER)

    def present(self) -> bool:
        return any((self.home / f).exists() for f in self.folders)

    def claim(self, shortcut: Shortcut) -> Optional[Game]:
        """The game behind a Steam shortcut, when it is one of this launcher's."""
        return None

    def collect(self, shortcuts: List[Shortcut]) -> Tuple[List[Game], List[Shortcut]]:
        """This launcher's games, and the shortcuts that are not its own."""
        games, rest = [], []
        for shortcut in shortcuts:
            game = self.claim(shortcut)
            games.append(game) if game else rest.append(shortcut)
        return games, rest

    def game(self, shortcut: Shortcut, detail: str = "", **more: object) -> Game:
        if any(Path(word).name in ("mako-run", "mako-launch") for word in shortcut.command):
            more["blocked"] = "MAKO already starts from this shortcut's Target. Change it in Steam's Properties"
        return Game(shortcut.appid, shortcut.name, self.home, source=self.id, detail=detail, keep="shortcut",
                    **more)  # type: ignore[arg-type]
