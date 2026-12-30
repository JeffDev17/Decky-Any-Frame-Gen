"""Heroic and Lutris. They start games themselves, so MAKO is set inside them, game by game."""
from __future__ import annotations

from typing import Optional

from ..infrastructure.shortcuts import Shortcut
from ..infrastructure.steam import Game
from .base import Launcher


class Store(Launcher):
    app = ""                            # its Flatpak id
    word = ""                           # in the program's name or in its links
    where = ""                          # the field in its settings

    @property
    def how(self) -> str:
        first = "Turn %s on under MAKO > Flatpak Setup. Then set" % self.name if (self.home / ".var/app" / self.app).exists() else "Set"
        return "%s MAKO inside %s: %s, enter %s" % (first, self.name, self.where, self.wrapper)

    @property
    def empty(self) -> str:             # type: ignore[override]
        return self.how

    def claim(self, shortcut: Shortcut) -> Optional[Game]:
        program = shortcut.command[0].rsplit("/", 1)[-1].lower()
        link = (shortcut.exe + " " + shortcut.options).lower()
        if shortcut.flatpak != self.app and self.word not in program and self.word + ":" not in link:
            return None
        return self.game(shortcut, self.name, blocked=self.how)


class Heroic(Store):
    id = "heroic"
    name = "Heroic"
    app = "com.heroicgameslauncher.hgl"
    word = "heroic"
    where = "the game's Settings > Advanced > Wrapper"
    folders = (".var/app/com.heroicgameslauncher.hgl", ".config/heroic")


class Lutris(Store):
    id = "lutris"
    name = "Lutris"
    app = "net.lutris.Lutris"
    word = "lutris"
    where = "the game's Configure > System options > Command prefix"
    folders = (".var/app/net.lutris.Lutris", ".local/share/lutris")
