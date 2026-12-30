"""Finding games other plugins set up, and taking them over: their files leave, the game's own come back.

Files are only renamed, inside the game's folder, and the list of moves is saved first. So a take over
can be undone completely until `Settle` says the new setup is in place.
"""
from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Any, Dict, List, Tuple

from .. import others
from ..infrastructure import files, launch_options, steam
from ..others.base import Spot, Undo, unclear
from ..result import AfgError, Result
from ..tools.base import FRAMEGEN, UPSCALER
from .games import GameOperation

ASIDE = steam.ASIDE


class OtherOperation(GameOperation):
    @property
    def cache(self) -> Path:
        return self.app.paths.runtime / "others.json"

    def journal(self, appid: str) -> Path:
        return self.app.paths.settings / "taking-over" / (str(int(appid)) + ".json")

    def back(self, path: Path) -> None:
        """Undoes the moves of a journal, last first. Safe to repeat."""
        data = files.read_json(path, None)
        if not data:
            return
        folder = Path(data["folder"])
        if not folder.is_dir():
            raise AfgError("drive", "The drive with this game is not connected.")
        for source, target in reversed(data["moves"]):
            now, then = files.child(folder, target), files.child(folder, source)
            if os.path.lexists(now) and not os.path.lexists(then):
                then.parent.mkdir(parents=True, exist_ok=True)
                os.replace(now, then)
        shutil.rmtree(folder / ASIDE, ignore_errors=True)
        path.unlink()

    def settle(self, path: Path) -> None:
        data = files.read_json(path, None)
        if not data:
            return
        folder = Path(data["folder"])
        if not folder.is_dir():
            raise AfgError("drive", "The drive with this game is not connected.")
        shutil.rmtree(folder / ASIDE, ignore_errors=True)
        for name in sorted({os.path.dirname(s) for s, _ in data["moves"]}, key=len, reverse=True):
            place = Path(os.path.normpath(folder / name))
            while name and place != folder and folder in place.parents and place.is_dir() and not os.listdir(place):
                place.rmdir()                       # folders the other tool brought
                place = place.parent
        path.unlink()


class FindOthers(OtherOperation):
    """The plugins are looked up every time; the games only the first time or when asked, since it reads every folder."""

    def perform(self, again: bool = False) -> Result:
        seen = files.read_json(self.cache, {})
        if again or "games" not in seen:
            seen["games"] = {}
            for game in self.app.library.games():
                if self.app.store.record(game.appid):
                    continue
                places = steam.inspect(game.folder).places
                if places:
                    seen["games"][game.appid] = others.who(game.folder, places)
            files.write_json(self.cache, seen)
        names = {g.appid: g.name for g in self.app.library.games()}
        games = [{"appid": a, "name": names[a], "who": w} for a, w in seen["games"].items() if a in names]
        plugins = others.installed_plugins(self.app.paths.plugins)
        for plugin in plugins:
            leaves = set(plugin.pop("leaves"))
            plugin["games"] = [g["name"] for g in games if leaves & set(g["who"].split(" and "))]
        return Result.success(games=games, plugins=plugins, hidden=bool(seen.get("hidden")))


class HideOthers(OtherOperation):
    """"Not now": the first card stays away. The list under Tools remains."""

    def perform(self) -> Result:
        files.write_json(self.cache, dict(files.read_json(self.cache, {}), hidden=True))
        return Result.success()


class TakeOver(OtherOperation):
    changes_things = True

    def perform(self, appid: str, options: str) -> Result:
        game = self.find(appid)
        self.closed(appid)
        if self.app.store.record(appid):
            raise AfgError("ours", "This plugin already set this game up. Restore the original first.")
        path = self.journal(appid)
        if path.exists():
            self.back(path)
        places = steam.inspect(game.folder).places
        launchers = launch_options.other_tools(options)
        if not places and "Decky Framegen" not in launchers:
            raise AfgError("nothing", "Nothing from another plugin was found in this game.")

        moves, undos, choice = self._plan(game.folder, places)
        files.write_json(path, {"folder": str(game.folder), "name": game.name, "moves": moves})
        try:
            for source, target in moves:
                to = files.child(game.folder, target)
                to.parent.mkdir(parents=True, exist_ok=True)
                if os.path.lexists(to):
                    raise AfgError("unclear", "%s is in the way. Nothing was changed." % to.name)
                os.replace(files.child(game.folder, source), to)
        except BaseException:
            self.back(path)
            raise

        clean, framegen = options, "none"
        for undo in undos or [Undo(dlls=["dxgi"])]:
            clean = launch_options.take_out(clean, undo.dlls, undo.managed, undo.before)
        if launch_options.runs_mako(clean):
            clean, framegen = launch_options.without_mako(clean), "mako"
        contents, ours = self.look(game, None)
        upscaler = choice or "optiscaler"
        if contents.foreign or self.support(self.context(game, contents, ours, upscaler, clean)).level == "no":
            upscaler = "none"
        return Result.success(launch_options=clean, setup={UPSCALER: upscaler, FRAMEGEN: framegen},
                              verify=any(u.verify for u in undos))

    @staticmethod
    def _plan(folder: Path, places: List[str]) -> Tuple[List[List[str]], List[Undo], str]:
        aside: List[str] = []
        returns: List[List[str]] = []
        undos: List[Undo] = []
        choice = ""
        for place in places:
            spot = Spot(folder / place)
            claims = [o for o in others.KNOWN if o.claims(spot)]
            if not claims:
                raise unclear("OptiScaler was put in this game by hand.")
            for other in claims:
                undo = other.undo(spot)
                undos.append(undo)
                aside += [os.path.normpath(os.path.join(place, n)) for n in undo.takes]
                returns += [[os.path.normpath(os.path.join(place, n)) for n in pair] for pair in undo.puts_back]
                if len(other.choice(spot)) > len(choice):
                    choice = other.choice(spot)
        aside = list(dict.fromkeys(aside))
        aside = [p for p in aside if not any(p.startswith(o + "/") for o in aside)]     # inside a folder that leaves
        targets = [t for _, t in returns]
        if len(set(targets)) != len(targets):
            raise unclear("Two tools changed the same file of this game.")
        return [[p, "%s/%s" % (ASIDE, p)] for p in aside] + returns, undos, choice


class GiveBack(OtherOperation):
    """The new setup did not work out: the game goes back to how the other plugin had it."""
    changes_things = True

    def perform(self, appid: str) -> Result:
        self.back(self.journal(appid))
        return Result.success()


class Settle(OtherOperation):
    changes_things = True

    def perform(self, appid: str) -> Result:
        self.settle(self.journal(appid))
        seen: Dict[str, Any] = files.read_json(self.cache, {})
        if seen.get("games", {}).pop(str(appid), None) is not None:
            files.write_json(self.cache, seen)
        return Result.success()


class RecoverTakeOvers(OtherOperation):
    """At start: a take over that was cut off goes back to how the game was."""
    changes_things = True

    def perform(self) -> Result:
        for path in sorted((self.app.paths.settings / "taking-over").glob("*.json")):
            try:
                if self.app.store.record(path.stem):
                    self.settle(path)               # the new setup is already in place
                else:
                    self.back(path)
            except (AfgError, OSError):
                self.app.logger.exception("take over %s", path.stem)
        return Result.success()
