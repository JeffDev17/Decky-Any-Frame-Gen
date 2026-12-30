"""What the plugin knows about games, and applying or undoing a setup."""
from __future__ import annotations

import re
import time
from dataclasses import replace
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from .. import others, tools
from ..infrastructure import files, ini, launch_options, steam
from ..infrastructure.launch_options import Added
from ..infrastructure.steam import Contents, Game
from ..launchers.recomp import Recomp
from ..result import AfgError, Result
from ..tools.base import FRAMEGEN, NO, UPSCALER, GameContext, Plan, Support
from ..tools.optiscaler import LOG
from . import changes, checkup
from .base import Operation


class GameOperation(Operation):
    def find(self, appid: str) -> Game:
        game = self.app.library.game(appid)
        if game is None:
            raise AfgError("no_game", "This game was not found on this Deck.")
        return game

    def closed(self, appid: str) -> None:
        if str(appid) in self.app.processes.running_apps():
            raise AfgError("running", "This game is open. Close it first.")

    def recomp(self) -> Recomp:
        return next(x for x in self.app.library.launchers if isinstance(x, Recomp))

    def let_go(self, record: Optional[Dict[str, Any]]) -> None:
        """Takes back what a tool allowed a Flatpak app, once no game needs it."""
        app = (record or {}).get("flatpak")
        for tool_id in (record or {}).get("tools", []) if app else []:
            if any(r.get("flatpak") == app and tool_id in r.get("tools", []) for r in self.app.store.records().values()):
                continue
            try:
                self.app.tools[tool_id].release(app)
            except AfgError as error:               # the game itself is already back to how it was
                self.app.logger.warning("%s stays prepared: %s", app, error.message)

    def look(self, game: Game, record: Optional[Dict[str, Any]]) -> Tuple[Contents, List[str]]:
        if game.source != "steam":
            return Contents(), []                   # no folder of its own that tools could change
        entries = (record or {}).get("files", [])
        added = [e["path"] for e in entries if not e["original"]]
        return steam.inspect(game.folder, added), [e["path"] for e in entries]

    def context(self, game: Game, contents: Contents, ours: List[str], choice: str,
                options: str = "") -> GameContext:
        prefs, record = self.app.store.prefs(game.appid)["values"], self.app.store.record(game.appid)
        ctx = GameContext(game, contents, tools.ids(choice), prefs, ours, launch_options.other_tools(options),
                          loaded_as=(record or {}).get("prefs", {}).get("proxy", ""))
        if game.source == "steam":
            ctx.known = self.app.known.about(game.name, contents.programs.get(ctx.exe_dir, []))
        return ctx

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
        if "optiscaler" in record["tools"] and wanted.get("keep", "") != record.get("prefs", {}).get("keep", ""):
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
        all_games = self.app.library.everything()
        running = self.app.processes.running_apps()
        games = [{"appid": g.appid, "name": g.name, "source": g.source, "detail": g.detail, "steam": g.steam,
                  "keep": g.keep, "setup": setup_of(records.get(g.appid)),
                  "status": self.status(records.get(g.appid), versions, self.app.store.prefs(g.appid))}
                 for g in all_games]
        return Result.success(games=games, running=[g.appid for g in all_games if g.steam in running],
                              sources=self._sources(all_games))

    def _sources(self, games: List[Game]) -> List[Dict[str, Any]]:
        waiting = any(self.recomp().is_old(a) for a in self.app.store.records())
        out = [{"id": "steam", "name": "Steam", "games": sum(g.source == "steam" for g in games), "text": ""}]
        for launcher in self.app.library.launchers:
            count = sum(g.source == launcher.id for g in games)
            if count or launcher.present():
                how = getattr(launcher, "how", "")
                if waiting and launcher is self.recomp():
                    how = "Close it once, also from its tray icon. An earlier version's changes in its games are taken out then"
                out.append({"id": launcher.id, "name": launcher.name, "games": count,
                            "text": how or ("" if count else launcher.empty)})
        return out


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
        plain = self.context(game, contents, ours, "")
        if status == "active" and "optiscaler" in record["tools"] and plain.known.patch and not record["prefs"].get("patcher"):
            status = "pending"                      # set up before the plugin knew about this game's fix
        settings, inside = {}, replace(plain, tools=(record or {}).get("tools", []))
        for tool in self.app.tools.values():
            settings[tool.id] = [
                {"key": s.key, "label": s.label, "help": s.help, "group": s.group,
                 "options": [{"value": v, "name": n} for v, n in s.options],
                 "value": self._value(s, chosen, prefs["values"], record)} for s in tool.settings if tool.offers(s, inside)]
        return Result.success(
            appid=game.appid, name=game.name, source=game.source, detail=game.detail, steam=game.steam, keep=game.keep,
            notes=self._notes(game), setup=setup_of(record), status=status,
            features=contents.features, anticheat=contents.anticheat, folders=contents.exe_dirs,
            folder=plain.exe_dir, engine=contents.engine, known=self._known(plain),
            check=checkup.look(self.app, plain, record if status == "active" else None).to_dict(), options=offered, settings=settings,
            hint=(record or {}).get("hint", ""), other=self._other(game, contents, options or "", record),
            running=game.steam in self.app.processes.running_apps())

    @staticmethod
    def _known(ctx: GameContext) -> Dict[str, Any]:
        known = ctx.known
        return {"listed": known.listed, "fails": known.fails, "inputs": known.inputs, "patch": known.patch, "page": known.page,
                "reversed": known.reversed}

    @staticmethod
    def _notes(game: Game) -> List[str]:
        """What to know before using MAKO in a game from another launcher."""
        if game.source == "steam" or game.blocked:
            return []
        app = game.detail if game.detail != "Flatpak app" else game.name
        shared = "%s is a Flatpak app, so MAKO loads in everything it runs" % app if game.flatpak else ""
        return [n for n in (shared, game.hint) if n]

    @staticmethod
    def _other(game: Game, contents: Contents, options: str, record: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """Another plugin's setup in this game: who made it, and whether we can take it over."""
        launcher = "Decky Framegen" in launch_options.other_tools(options)
        if game.source != "steam" or record or not (contents.places or launcher):
            return {"found": False, "who": "", "can": False}
        name = others.who(game.folder, contents.places) if contents.places else "Decky Framegen"
        return {"found": True, "who": name, "can": bool(name)}

    @staticmethod
    def _value(setting: Any, chosen: Dict[str, str], prefs: Dict[str, str], record: Optional[Dict[str, Any]]) -> str:
        if not setting.ini:
            return prefs.get(setting.key, setting.default)
        written = ((record or {}).get("ini") or {}).get("written", {})
        return setting.read(dict(written, **chosen))


class ApplySetup(GameOperation):
    """Gives a game its upscaler and frame generator. `options` are its current launch options in Steam;
    the answer holds the ones to save, also when it failed halfway."""
    changes_things = True

    def perform(self, appid: str, upscaler: str, framegen: str, options: str) -> Result:
        game = self.find(appid)
        self.closed(game.steam)
        if game.source != "steam" and launch_options.COMMAND not in options and re.search(r"[$`]", options):
            raise AfgError("options", "This game's launch options have a $ or a `. Add MAKO by hand in Steam's Properties.")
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
            self.app.tools[tool_id].prepare(ctx, self._report(tool_id))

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
            self.let_go(old)
            return Result.success(launch_options=clean)
        new_options, added = launch_options.add(clean, plan.needs)
        record = {"name": game.name, "keep": game.keep, "flatpak": game.flatpak, "setup": setup,
                  "tools": used, "hint": plan.hint, "launch": added.to_dict(),
                  "versions": {t: self.app.tools[t].status().version for t in used},
                  "prefs": dict(plan.prefs, exe_dir=ctx.exe_dir), "applied_at": int(time.time())}
        try:
            changes.apply(self.app.store, appid, game.folder, plan, record, prefs["ini"])
        except Exception as error:
            self.app.logger.exception("apply %s", appid)
            self.let_go(record)
            text = error.message if isinstance(error, AfgError) else str(error)
            return Result.failure("apply_failed", "%s The game has its original files." % text, launch_options=clean)
        return Result.success(launch_options=new_options, hint=plan.hint)

    def _report(self, tool_id: str) -> Callable[[str, int, int], None]:
        return lambda stage, done, total: self.app.emit("progress", tool_id, stage, done, total)

    def _install(self, tool_id: str) -> None:
        self.app.tools[tool_id].install(self._report(tool_id))


class WatchGame(GameOperation):
    """For the notices while a game starts: what it should be using, and what is really running.
    `since` is when it opened, so an older log is not taken for this time's."""

    def perform(self, appid: str, since: float) -> Result:
        record = self.app.store.record(appid)
        if not record:
            return Result.success(tools=[], status="none", setup=setup_of(None))
        game = self.find(appid)
        versions = {t.id: t.status().version for t in self.app.tools.values()}
        found = []
        for tool_id in record["tools"]:
            tool = self.app.tools[tool_id]
            if tool_id == "optiscaler":
                contents, ours = self.look(game, record)
                now = checkup.upscaler_now(self.context(game, contents, ours, ""), record, since)
            else:
                now = tool.live()
            if now:
                found.append({"id": tool_id, "name": tool.name, "state": now[0], "text": now[1]})
        return Result.success(tools=found, setup=setup_of(record), name=game.name,
                              status=self.status(record, versions, self.app.store.prefs(appid)))


class FixGame(ApplySetup):
    """The next step the check after playing offers. Answers like ApplySetup."""

    def perform(self, appid: str, fix: str, options: str) -> Result:
        game, record = self.find(appid), self.app.store.record(appid)
        self.closed(game.steam)
        if not record:
            raise AfgError("bad_choice", "This game has no setup.")
        if fix == "way":
            tried = [t for t in self.app.store.prefs(appid)["values"].get("tried", "").split(",") if t]
            return self._again(appid, record, options, "tried", ",".join(dict.fromkeys([*tried, record["prefs"].get("proxy", "")])))
        if fix == "keep":
            return self._again(appid, record, options, "keep", "on")
        own = self.app.library.steam.own_options(appid)
        if own is None or fix not in ("options", "back"):
            raise AfgError("no_file", "The game's own options were not found.")
        kept = checkup.saved(own)
        if fix == "back":
            if not kept.exists():
                raise AfgError("no_file", "There is no copy of the game's own options.")
            kept.replace(own)
        elif own.exists() and not kept.exists():
            own.replace(kept)
        self._forget_last_play(game, record)
        return Result.success()

    def _again(self, appid: str, record: Dict[str, Any], options: str, key: str, value: str) -> Result:
        """The same setup once more, with one choice changed."""
        before, prefs = self.app.store.prefs(appid), self.app.store.prefs(appid)
        prefs["values"][key] = value
        self.app.store.save_prefs(appid, prefs)
        try:
            result = super().perform(appid, record["setup"][UPSCALER], record["setup"][FRAMEGEN], options)
        except Exception:
            self.app.store.save_prefs(appid, before)
            raise
        if not result.ok:
            self.app.store.save_prefs(appid, before)
        return result

    def _forget_last_play(self, game: Game, record: Dict[str, Any]) -> None:
        """So the next look is about the next time it is played."""
        log = game.folder / record["prefs"].get("exe_dir", ".") / LOG
        if log.exists():
            log.unlink()
        record["applied_at"] = int(time.time())
        self.app.store.save_record(game.appid, record)


class RestoreGame(GameOperation):
    changes_things = True

    def perform(self, appid: str, options: str) -> Result:
        record = self.app.store.record(appid)
        if not record:
            return Result.success(launch_options=options, left=[])
        if self.recomp().is_old(appid):
            self.recomp().take_back(appid, record.get("launch") or {}, self.app.processes)
            self.app.store.drop_record(appid)
            return Result.success(launch_options=options, left=[])
        game = self.app.library.game(appid)         # None when it was removed since
        self.closed(game.steam if game else appid)
        prefs = self.app.store.prefs(appid)
        prefs["ini"].update(changes.tuned(record))
        prefs["values"].pop("tried", None)
        prefs["values"].pop("keep", None)
        self.app.store.save_prefs(appid, prefs)
        clean = launch_options.remove(options, Added.from_dict(record.get("launch")))
        left = changes.restore(self.app.store, appid, record)
        self.let_go(record)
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
        lines = setting.lines(value)
        prefs["ini"].update(("%s|%s" % (section, name), to) for section, name, to in lines)
        self.app.store.save_prefs(appid, prefs)
        if record and tool_id in record["tools"] and record.get("ini"):
            path = files.child(Path(record["folder"]), record["ini"]["path"])
            text = files.read_text(path)
            for line in lines:
                text = ini.put(text, *line)
            files.write_text(path, text)
        return Result.success(apply=False)


class LeaveRecomps(GameOperation):
    """Earlier versions put MAKO into single games inside RecompLauncher, which kept them from starting."""
    changes_things = True

    def perform(self) -> Result:
        for appid, record in self.app.store.records().items():
            if self.recomp().is_old(appid):
                self.recomp().take_back(appid, record.get("launch") or {}, self.app.processes)
                self.app.store.drop_record(appid)
        return Result.success()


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
