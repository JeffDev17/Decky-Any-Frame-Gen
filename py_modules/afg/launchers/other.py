"""Everything else that was added to Steam as a non-Steam game."""
from __future__ import annotations

from typing import Optional

from ..infrastructure.shortcuts import Shortcut
from ..infrastructure.steam import Game
from .base import Launcher


class Other(Launcher):
    id = "other"
    name = "Other"

    def claim(self, shortcut: Shortcut) -> Optional[Game]:
        app = shortcut.flatpak
        detail = "RetroDECK" if app == "net.retrodeck.retrodeck" else "Flatpak app" if app else "Added to Steam"
        return self.game(shortcut, detail, flatpak=app, hint="It has to use Vulkan" if app else "",
                         unsure="MAKO's guide sets this up by hand. Not confirmed on a Deck yet" if app else "")
