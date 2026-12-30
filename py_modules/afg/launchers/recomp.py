"""RecompLauncher: native PC versions of console games. https://github.com/elripalda/RecompLauncher

Its AppImage drops the Vulkan variables that Steam's launch options set, so MAKO can't start from
Steam here. Every game has launch options inside RecompLauncher, which take a wrapper the same way.
"""
from __future__ import annotations

import json
import re
import zlib
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ..infrastructure import files
from ..infrastructure.process import Processes
from ..infrastructure.shortcuts import Shortcut
from ..infrastructure.steam import Game
from ..result import AfgError
from .base import Launcher

DATA = ".local/share/com.recomplauncher.app"
SANDBOX = ".var/app/com.recomplauncher.RecompLauncher/data/com.recomplauncher.app"
_PLAY = re.compile(r"--play\s+['\"]?([^\s'\"]+)")


class Recomp(Launcher):
    id = "recomp"
    name = "RecompLauncher"
    folders = (DATA, SANDBOX)
    empty = "No recomps installed yet"

    def _library(self) -> Tuple[Path, Dict[str, Any]]:
        for folder in self.folders:
            path = self.home / folder / "library.json"
            data = files.read_json(path, None)
            if isinstance(data, dict) and isinstance(data.get("installed"), dict):
                return path, data
        return self.home / DATA / "library.json", {"installed": {}}

    def collect(self, shortcuts: List[Shortcut]) -> Tuple[List[Game], List[Shortcut]]:
        path, data = self._library()
        in_steam: Dict[str, str] = {}
        rest = []
        for shortcut in shortcuts:
            played = self._played(shortcut)
            if played is None:
                rest.append(shortcut)
            elif played:
                in_steam.setdefault(played, shortcut.appid)
        blocked = "RecompLauncher's Flatpak version can't start MAKO. Use its AppImage" if SANDBOX in str(path) else ""
        games = []
        for key, entry in data["installed"].items():
            if not isinstance(entry, dict) or not Path(str(entry.get("path") or "/nonexistent")).is_dir():
                continue
            # Its own number, above every Steam id, so adding the game to Steam later changes nothing here.
            appid = str(10 ** 10 + zlib.crc32(key.encode()))
            games.append(Game(appid, str(entry.get("name") or key), self.home, source=self.id, detail="Recomp",
                              steam=in_steam.get(key, ""), keep="own", own_id=key, blocked=blocked,
                              hint="If nothing changes, choose Vulkan in the game's graphics settings"))
        return games, rest

    def _played(self, shortcut: Shortcut) -> Optional[str]:
        """The recomp a shortcut plays, "" for the launcher itself, None for anything else."""
        exe = shortcut.command[0]
        if "/steam-launch/" in exe and "com.recomplauncher" in exe:
            try:
                found = _PLAY.search(files.read_text(Path(exe)))
            except OSError:
                found = None
        elif "recomplauncher" in (exe + " " + shortcut.flatpak).lower():
            found = _PLAY.search(" ".join(shortcut.command[1:]) + " " + shortcut.options)
        else:
            return None
        return found.group(1) if found else ""

    def ready(self, processes: Processes) -> None:
        if processes.is_open("recomplauncher"):         # it keeps its library in memory and saves over ours
            raise AfgError("running", "RecompLauncher is open. Close it first, also from its tray icon.")

    def read_options(self, game: Game) -> str:
        return str(self._library()[1]["installed"].get(game.own_id, {}).get("args") or "")

    def write_options(self, game: Game, options: str) -> None:
        path, data = self._library()
        entry = data["installed"].get(game.own_id)
        if entry is None:
            raise AfgError("no_game", "RecompLauncher no longer has this game.")
        if str(entry.get("args") or "") != options:
            entry["args"] = options
            files.write_text(path, json.dumps(data, ensure_ascii=False, indent=2))
