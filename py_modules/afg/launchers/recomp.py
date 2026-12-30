"""RecompLauncher: native PC versions of console games. https://github.com/elripalda/RecompLauncher

MAKO goes into the launcher's own launch options in Steam, and reaches every game opened from it. Inside
RecompLauncher each game has launch options too, but versions before 0.95 beta 3 refuse to start a game with
a program in them. Versions 0.1.0 to 0.1.11 of this plugin wrote there: `take_back` undoes that.
"""
from __future__ import annotations

import json
import re
import zlib
from pathlib import Path
from typing import Any, Dict, Optional

from ..infrastructure import files, launch_options
from ..infrastructure.launch_options import Added
from ..infrastructure.process import Processes
from ..infrastructure.shortcuts import Shortcut
from ..infrastructure.steam import Game
from ..result import AfgError
from .base import Launcher

DATA = ".local/share/com.recomplauncher.app"
SANDBOX = ".var/app/com.recomplauncher.RecompLauncher/data/com.recomplauncher.app"
_PLAY = re.compile(r"--play\s+['\"]?([^\s'\"]+)")
_OLD = 10 ** 10                         # our own numbers for single recomps started here, above every Steam id


class Recomp(Launcher):
    id = "recomp"
    name = "RecompLauncher"
    folders = (DATA, SANDBOX)
    empty = "Add RecompLauncher itself to Steam, and it shows up here"

    def claim(self, shortcut: Shortcut) -> Optional[Game]:
        played = self._played(shortcut)
        if played is None:
            return None
        blocked = "RecompLauncher's Flatpak version can't start MAKO. Use its AppImage" if shortcut.flatpak else ""
        vulkan = "If nothing changes, choose Vulkan in the game's graphics settings"
        return self.game(shortcut, "Recomp" if played else "All its games", blocked=blocked,
                         hint=vulkan if played else "Every game you open from it gets MAKO. " + vulkan)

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

    @staticmethod
    def is_old(appid: str) -> bool:
        return int(appid) >= _OLD

    def take_back(self, appid: str, launch: Dict[str, Any], processes: Processes) -> None:
        """Takes MAKO out of the launch options of one game inside RecompLauncher."""
        if processes.is_open("recomplauncher"):         # it keeps its library in memory and saves over ours
            raise AfgError("running", "RecompLauncher is open. Close it first, also from its tray icon.")
        for folder in self.folders:
            path = self.home / folder / "library.json"
            data = files.read_json(path, None)
            installed = data.get("installed") if isinstance(data, dict) else None
            for key, entry in installed.items() if isinstance(installed, dict) else ():
                if str(_OLD + zlib.crc32(key.encode())) != str(appid) or not isinstance(entry, dict):
                    continue
                before = str(entry.get("args") or "")
                after = launch_options.remove(before, Added.from_dict(launch))
                if after != before:
                    entry["args"] = after
                    files.write_text(path, json.dumps(data, ensure_ascii=False, indent=2))
