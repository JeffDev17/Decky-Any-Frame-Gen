"""EmuDeck: Steam shortcuts that start one script per emulator. https://github.com/dragoonDorise/EmuDeck"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

from ..infrastructure import files
from ..infrastructure.shortcuts import Shortcut, flatpak_app
from ..infrastructure.steam import Game
from .base import Launcher

_SCRIPT = re.compile(r"/tools/launchers/([^/]+)\.sh$")
_NAMES = {"ares-emu": "ares", "armsx2": "ARMSX2", "azahar": "Azahar", "bigpemu": "BigPEmu", "cemu": "Cemu", "cemu-native": "Cemu",
          "citron": "Citron", "dolphin-emu": "Dolphin", "duckstation": "DuckStation", "eden": "Eden", "flycast": "Flycast",
          "mame": "MAME", "melonds": "melonDS", "mgba": "mGBA", "model-2-emulator": "Model 2 Emulator",
          "pcsx2-qt": "PCSX2", "ppsspp": "PPSSPP", "primehack": "PrimeHack", "retroarch": "RetroArch",
          "rosaliesmupengui": "RMG", "rpcs3": "RPCS3", "ryujinx": "Ryujinx", "scummvm": "ScummVM", "shadps4": "shadPS4",
          "supermodel": "Supermodel", "vita3k": "Vita3K", "xemu-emu": "xemu", "xenia": "Xenia", "xenia-emu": "Xenia",
          "yuzu": "Yuzu"}
# These scripts look for a program in ~/Applications and use the Flatpak app when there is none.
_FALLBACK = {"mgba": "io.mgba.mGBA", "pcsx2-qt": "net.pcsx2.PCSX2", "rpcs3": "net.rpcs3.RPCS3",
             "ryujinx": "org.ryujinx.Ryujinx", "shadps4": "net.shadps4.shadPS4"}


class EmuDeck(Launcher):
    id = "emudeck"
    name = "EmuDeck"
    folders = (".config/EmuDeck", "emudeck")
    empty = "No games in Steam yet. Add them with EmuDeck's Steam ROM Manager"

    def claim(self, shortcut: Shortcut) -> Optional[Game]:
        script = next((w for w in shortcut.command if _SCRIPT.search(w)), "")
        if not script:
            return None
        key = _SCRIPT.search(script).group(1).lower()       # type: ignore[union-attr]
        name = _NAMES.get(key, key)
        return self.game(shortcut, name, flatpak=self._flatpak(Path(script), key),
                         hint="In %s's graphics settings, choose Vulkan" % name)

    def _flatpak(self, script: Path, key: str) -> str:
        try:
            lines = files.read_text(script).splitlines()
        except OSError:
            return ""
        for line in lines:
            if re.match(r"\s*flatpak\s+run\s", line):
                return flatpak_app(line.split())
        if key not in _FALLBACK:
            return ""
        stem = key.split("-")[0]
        try:
            own = any(stem in p.name.lower() for p in (self.home / "Applications").iterdir())
        except OSError:
            own = False
        return "" if own else _FALLBACK[key]
