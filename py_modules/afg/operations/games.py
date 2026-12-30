"""What the plugin knows about games, and applying or undoing a setup."""
from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .. import others, tools
from ..infrastructure import files, ini, launch_options, steam
from ..infrastructure.launch_options import Added
from ..infrastructure.steam import Contents, Game
from ..result import AfgError, Result
from ..tools.base import FRAMEGEN, NO, UPSCALER, GameContext, Plan, Support
from . import changes
from .base import Operation


class GameOperation(Operation):
    def find(self, appid: str) -> Game:
        game = self.app.library.game(appid)
        if game is None:
            raise AfgError("no_game", "This game was not found in the Steam library.")
        return game

    def closed(self, appid: str) -> None:
        if str(appid) in self.app.processes.running_apps():
            raise AfgError("running", "This game is open. Close it first.")

    def look(self, game: Game, record: Optional[Dict[str, Any]]) -> Tuple[Contents, List[str]]:
        entries = (record or {}).get("files", [])
        added = [e["path"] for e in entries if not e["original"]]
        return steam.inspect(game.folder, added), [e["path"] for e in entries]

    def context(self, game: Game, contents: Contents, ours: List[str], choice: str,
                options: str = "") -> GameContext:
        prefs = self.app.store.prefs(game.appid)["values"]
        return GameContext(game, contents, tools.ids(choice), prefs, ours,
                           launch_options.other_tools(options))

    def support(self, ctx: GameContext) -> Support:
        """The weakest answer among the tools of a choice."""
        worst = Support()
        for tool_id in ctx.tools:
            answer = self.app.tools[tool_id].supports(ctx)
            if answer.level == NO:
                return answer
            if answer.level != "ok":
                worst = answer
        return worst

    def status(self, record: Optional[Dict[str, Any]], versions: Dict[str, str], prefs: Dict[str, Any]) -> str:
        if not record:
            return "none"
        if any(versions.get(t) == "" for t in record.get("tools", [])):
            return "missing"                        # its tool was removed, so the game may not start
        if changes.damaged(record):
            return "damaged"                        # a game update replaced or removed our files
        wanted = prefs["values"]
        if any(wanted.get(k, "") not in ("", record.get("prefs", {}).get(k, "")) for k in ("proxy", "exe_dir")):
            return "pending"
        if any(versions.get(t, v) != v for t, v in record.get("versions", {}).items() if versions.get(t)):
            return "outdated"                       # the tool was updated, this game still has the old files
        return "active"


def setup_of(record: Optional[Dict[str, Any]]) -> Dict[str, str]:
    return (record or {}).get("setup") or {UPSCALER: tools.NONE, FRAMEGEN: tools.NONE}


class ListGames(GameOperation):
    def perform(self) -> Result:
        records = self.app.store.records()
        versions = {t.id: t.status().version for t in self.app.tools.values()}
        games = [{"appid": g.appid, "name": g.name, "setup": setup_of(records.get(g.appid)),
                  "status": self.status(records.get(g.appid), versions, self.app.store.prefs(g.appid))}
                 for g in self.app.library.games()]
        return Result.success(games=games, running=sorted(self.app.processes.running_apps()))


class ShowGame(GameOperation):
    """`options` are the game's launch options in Steam, or None when they could not be read."""

    def perform(self, appid: str, options: Optional[str] = None) -> Result:
        game, record = self.find(appid), self.app.store.record(appid)
        contents, ours = self.look(game, record)
        prefs = self.app.store.prefs(appid)
        offered = {}
        for kind in (UPSCALER, FRAMEGEN):
            offered[kind] = [dict(id=choice, tools=tools.ids(choice),
                                  **self.support(self.context(game, contents, ours, choice, options or "")).to_dict())
                             for choice in tools.choices(self.app.tools, kind)]
        versions = {t.id: t.status().version for t in self.app.tools.values()}
        chosen = dict(prefs["ini"], **(changes.tuned(record) if record else {}))
        status = self.status(record, versions, prefs)
        if status == "active" and options is not None and \
                not launch_options.present(options, Added.from_dict((record or {}).get("launch"))):
            status = "pending"                      # someone edited the launch options
        settings = {}
        for tool in self.app.tools.values():
            settings[tool.id] = [
                {"key": s.key, "label": s.label, "help": s.help, "group": s.group,
                 "options": [{"value": v, "name": n} for v, n in s.options],
                 "value": self._value(s, chosen, prefs["values"], record)} for s in tool.settings]
        return Result.success(
            appid=game.appid, name=game.name, setup=setup_of(record), status=status,
            features=contents.features, anticheat=contents.anticheat, folders=contents.exe_dirs,
            folder=self.context(game, contents, ours, "").exe_dir, options=offered, settings=settings,
            hint=(record or {}).get("hint", ""), other=self._other(game, contents, options or "", record),
            running=appid in self.app.processes.running_apps())

    @staticmethod
    def _other(game: Game, contents: Contents, options: str, record: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """Another plugin's setup in this game: who made it, and whether we can take it over."""
        launcher = "Decky Framegen" in launch_options.other_tools(options)
        if record or not (contents.places or launcher):
            return {"found": False, "who": "", "can": False}
        name = others.who(game.folder, contents.places) if contents.places else "Decky Framegen"
        return {"found": True, "who": name, "can": bool(name)}

    @staticmethod
    def _value(setting: Any, chosen: Dict[str, str], prefs: Dict[str, str], record: Optional[Dict[str, Any]]) -> str:
        if not setting.ini:
            return prefs.get(setting.key, setting.default)
        name = "|".join(setting.ini)
        written = ((record or {}).get("ini") or {}).get("written", {})
        return chosen.get(name, written.get(name, setting.default))


class ApplySetup(GameOperation):
    """Gives a game its upscaler and frame generator. `options` are its current launch options in Steam;
    the answer holds the ones to save, also when it failed halfway."""
    changes_things = True

    def perform(self, appid: str, upscaler: str, framegen: str, options: str) -> Result:
        game = self.find(appid)
        self.closed(appid)
        old = self.app.store.record(appid)
        contents, ours = self.look(game, old)
        for kind, choice in ((UPSCALER, upscaler), (FRAMEGEN, framegen)):
            if choice not in tools.choices(self.app.tools, kind):
                raise AfgError("bad_choice", "Unknown option: %s" % choice)
        used = tools.ids(upscaler) + tools.ids(framegen)
        ctx = self.context(game, contents, ours, "+".join(used), options)
        answer = self.support(ctx)
        if answer.level == NO:
            raise AfgError("not_supported", answer.reason)

        for tool_id in used:
            if not self.app.tools[tool_id].status().installed:
                self._install(tool_id)

        prefs = self.app.store.prefs(appid)
        if old:
            prefs["ini"].update(changes.tuned(old))
        clean = launch_options.remove(options, Added.from_dict((old or {}).get("launch")))
        setup = {UPSCALER: upscaler, FRAMEGEN: framegen}
        plan = Plan()
        for tool_id in used:
            self.app.tools[tool_id].contribute(plan, ctx)
        if setup_of(old)[UPSCALER] != upscaler:     # a new setup's own values win over older choices
            for section, key, _ in plan.ini:
                prefs["ini"].pop("%s|%s" % (section, key), None)
        self.app.store.save_prefs(appid, prefs)

        if old:
            changes.restore(self.app.store, appid, old)
        if not used:
            return Result.success(launch_options=clean)
        new_options, added = launch_options.add(clean, plan.needs)
        record = {"name": game.name, "setup": setup, "tools": used, "hint": plan.hint, "launch": added.to_dict(),
                  "versions": {t: self.app.tools[t].status().version for t in used},
                  "prefs": dict(plan.prefs, exe_dir=ctx.exe_dir), "applied_at": int(time.time())}
        try:
            changes.apply(self.app.store, appid, game.folder, plan, record, prefs["ini"])
        except Exception as error:
            self.app.logger.exception("apply %s", appid)
            text = error.message if isinstance(error, AfgError) else str(error)
            return Result.failure("apply_failed", "%s The game has its original files." % text, launch_options=clean)
        return Result.success(launch_options=new_options, hint=plan.hint)

    def _install(self, tool_id: str) -> None:
        self.app.tools[tool_id].install(
            lambda stage, done, total: self.app.emit("progress", tool_id, stage, done, total))


class RestoreGame(GameOperation):
    changes_things = True

    def perform(self, appid: str, options: str) -> Result:
        record = self.app.store.record(appid)
        if not record:
            return Result.success(launch_options=options, left=[])
        self.closed(appid)
        prefs = self.app.store.prefs(appid)
        prefs["ini"].update(changes.tuned(record))
        self.app.store.save_prefs(appid, prefs)
        clean = launch_options.remove(options, Added.from_dict(record.get("launch")))
        left = changes.restore(self.app.store, appid, record)
        return Result.success(launch_options=clean, left=left)


class SetSetting(GameOperation):
    """Saves one setting of a tool in a game. Ini values go straight into the game's file."""
    changes_things = True

    def perform(self, appid: str, tool_id: str, key: str, value: str) -> Result:
        self.find(appid)
        prefs, record = self.app.store.prefs(appid), self.app.store.record(appid)
        if key == "exe_dir":
            prefs["values"][key] = value
            self.app.store.save_prefs(appid, prefs)
            return Result.success(apply=bool(record))
        setting = next((s for s in self.app.tools[tool_id].settings if s.key == key), None)
        if setting is None or value not in [v for v, _ in setting.options]:
            raise AfgError("bad_choice", "Unknown setting.")
        if not setting.ini:
            prefs["values"][key] = value
            self.app.store.save_prefs(appid, prefs)
            return Result.success(apply=bool(record and tool_id in record["tools"]))
        name = "|".join(setting.ini)
        prefs["ini"][name] = value
        self.app.store.save_prefs(appid, prefs)
        if record and tool_id in record["tools"] and record.get("ini"):
            path = files.child(Path(record["folder"]), record["ini"]["path"])
            files.write_text(path, ini.put(files.read_text(path), *setting.ini, value))
        return Result.success(apply=False)


class Recover(GameOperation):
    """At start: undoes a change that was cut off in the middle."""
    changes_things = True

    def perform(self) -> Result:
        undone = []
        for appid, record in self.app.store.records().items():
            if record.get("state") == "applying":
                try:
                    changes.restore(self.app.store, appid, record)
                    undone.append(appid)
                except (AfgError, OSError):
                    self.app.logger.exception("recover %s", appid)
        return Result.success(undone=undone)
