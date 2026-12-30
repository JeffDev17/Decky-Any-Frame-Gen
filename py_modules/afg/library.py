"""Every game on the Deck: Steam's own, and the ones other launchers brought."""
from __future__ import annotations

from pathlib import Path
from typing import List, Optional

from . import launchers
from .infrastructure import shortcuts
from .infrastructure.steam import Game, SteamLibrary


class Library:
    def __init__(self, home: Path):
        self.home = home
        self.steam = SteamLibrary(home)
        self.launchers = launchers.build(home)

    def games(self) -> List[Game]:
        """Only games installed through Steam: the ones with a folder that tools can change."""
        return self.steam.games()

    def everything(self) -> List[Game]:
        rest, found = shortcuts.read(self.home), self.games()
        for launcher in self.launchers:
            games, rest = launcher.collect(rest)
            found += games
        return sorted(found, key=lambda g: g.name.lower())

    def game(self, appid: str) -> Optional[Game]:
        return next((g for g in self.everything() if g.appid == str(appid)), None)

    def launcher(self, game: Game) -> launchers.Launcher:
        return next(x for x in self.launchers if x.id == game.source)
