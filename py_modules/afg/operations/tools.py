"""Installing, updating and removing tools, and looking for new versions."""
from __future__ import annotations

import time
from typing import Any, Dict

from ..infrastructure import files
from ..infrastructure.github import is_newer
from ..result import AfgError, Result
from ..tools.base import FRAMEGEN, UPSCALER, Tool
from .base import Operation
from .games import ApplySetup

PLUGIN_REPO = "JeffDev17/Decky-Any-Frame-Gen"
PLUGIN_PAGE = "https://github.com/JeffDev17/Decky-Any-Frame-Gen/releases"
CHECK_EVERY = 6 * 60 * 60


class ListTools(Operation):
    def perform(self) -> Result:
        checked = files.read_json(self.app.paths.runtime / "checked.json", {})
        latest = checked.get("plugin", "")
        return Result.success(
            tools=[self._show(t) for t in self.app.tools.values()],
            plugin={"version": self.app.version, "latest": latest, "url": PLUGIN_PAGE,
                    "update": bool(latest and is_newer(latest, self.app.version))},
            checked_at=checked.get("at", 0), check_error=checked.get("error", ""))

    def _show(self, tool: Tool) -> Dict[str, Any]:
        try:
            status = tool.status().to_dict()
        except Exception as error:                  # one broken tool must not hide the others
            self.app.logger.exception("status of %s", tool.id)
            status = {"installed": False, "version": "", "update": False, "latest": "", "notice": str(error)}
        records = self.app.store.records()
        return dict(status, id=tool.id, name=tool.name, kind=tool.kind, about=tool.about, combines=tool.combines,
                    size_mb=tool.size_mb, page="https://github.com/" + tool.repo,
                    games=[{"appid": a, "name": r.get("name", a)} for a, r in records.items()
                           if tool.id in r.get("tools", [])])


class CheckUpdates(Operation):
    """Asks GitHub for new versions, at most every six hours unless the person asks."""

    def perform(self, force: bool = False) -> Result:
        path = self.app.paths.runtime / "checked.json"
        seen = files.read_json(path, {})
        if not force and time.time() - seen.get("at", 0) < CHECK_EVERY:
            return Result.success(checked=False)
        errors, plugin = {}, seen.get("plugin", "")
        for tool in self.app.tools.values():
            try:
                tool.check_latest()
            except AfgError as error:
                errors[tool.id] = error.message
        try:
            plugin = self.app.github.latest(PLUGIN_REPO, r".*any-frame-gen.*\.zip").version
        except AfgError:
            pass                                    # no published release yet
        message = "" if len(errors) < len(self.app.tools) else next(iter(errors.values()))
        files.write_json(path, {"at": seen.get("at", 0) if message else int(time.time()),
                                "plugin": plugin, "error": message})
        if message:
            return Result.failure("offline", message)
        return Result.success(checked=True, errors=errors)


class InstallTool(Operation):
    """Installs or updates a tool, then brings the closed games that use it to the new version."""
    changes_things = True

    def perform(self, tool_id: str) -> Result:
        tool = self._tool(tool_id)
        tool.install(lambda stage, done, total: self.app.emit("progress", tool_id, stage, done, total))
        updated, waiting, failed = [], [], []
        again = ApplySetup(self.app)
        for appid in self.app.store.using(tool_id):
            record = self.app.store.record(appid) or {}
            if not record.get("files"):
                continue                            # nothing copied into this game
            name = record.get("name", appid)
            try:
                # Files only: the launch options keep our part as it is, so Steam need not be touched.
                self._refresh(again, appid, record)
                updated.append(name)
            except AfgError as error:
                self.app.logger.warning("%s keeps the old version: %s", name, error.message)
                (failed if error.code == "apply_failed" else waiting).append(name)
        return Result.success(version=tool.status().version, updated=updated, waiting=waiting, failed=failed)

    def _refresh(self, again: ApplySetup, appid: str, record: Dict[str, Any]) -> None:
        if again.status(record, {}, self.app.store.prefs(appid)) == "pending":
            raise AfgError("pending", "It has a change waiting to be applied.")
        launch = record["launch"]
        result = again.perform(appid, record["setup"][UPSCALER], record["setup"][FRAMEGEN], "")
        fresh = self.app.store.record(appid)
        if not result.ok or fresh is None:
            raise AfgError(result.code, result.message)
        fresh["launch"] = launch
        self.app.store.save_record(appid, fresh)

    def _tool(self, tool_id: str) -> Tool:
        if tool_id not in self.app.tools:
            raise AfgError("bad_choice", "Unknown tool.")
        return self.app.tools[tool_id]


class RemoveTool(InstallTool):
    """Refuses while a game uses the tool: those are restored first, with their launch options."""

    def perform(self, tool_id: str) -> Result:
        tool = self._tool(tool_id)
        games = self.app.store.using(tool_id)
        if games:
            raise AfgError("in_use", "%d game(s) still use %s. Restore them first." % (len(games), tool.name))
        tool.remove()
        return Result.success()
