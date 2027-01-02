"""Installing, updating and removing tools, and looking for new versions."""
from __future__ import annotations

import json
import shutil
import time
import zipfile
from pathlib import Path
from typing import Any, Dict

from ..infrastructure.buttons import BITS
from ..infrastructure import files
from ..infrastructure.github import Release, precedence
from ..result import AfgError, Result
from ..tools.base import FRAMEGEN, UPSCALER, Tool
from .base import Operation
from .games import ApplySetup

PLUGIN_REPO = "JeffDev17/Decky-Any-Frame-Gen"
PLUGIN_PAGE = "https://github.com/JeffDev17/Decky-Any-Frame-Gen/releases"
PLUGIN_NAME = "Any Frame Gen"
PLUGIN_FILE = r".*any-frame-gen.*\.zip"
CHECK_EVERY = 6 * 60 * 60


def newer_plugin(latest: str, current: str) -> bool:
    return bool(latest and precedence(latest) > precedence(current))


class ListTools(Operation):
    def perform(self) -> Result:
        checked = files.read_json(self.app.paths.runtime / "checked.json", {})
        found = checked.get("release") or {}
        latest = found.get("version", "")
        return Result.success(
            tools=[self._show(t) for t in self.app.tools.values()],
            plugin={"version": self.app.version, "latest": latest, "url": found.get("notes_url") or PLUGIN_PAGE,
                    "size_mb": found.get("size", 0) // 1000000, "update": newer_plugin(latest, self.app.version)},
            notices=self.app.store.notices(), menu_button=self.app.store.option("menu_button", None),     # None: never chosen
            back_buttons=bool(self.app.buttons.device()), checked_at=checked.get("at", 0), check_error=checked.get("error", ""))

    def _show(self, tool: Tool) -> Dict[str, Any]:
        try:
            status = tool.status().to_dict()
        except Exception as error:                  # one broken tool must not hide the others
            self.app.logger.exception("status of %s", tool.id)
            status = {"installed": False, "version": "", "update": False, "latest": "", "notice": str(error)}
        records = self.app.store.records()
        return dict(status, id=tool.id, name=tool.name, kind=tool.kind, about=tool.about, combines=tool.combines,
                    size_mb=tool.size_mb, page="https://github.com/" + tool.repo,
                    games=[{"appid": a, "name": r.get("name", a), "keep": r.get("keep", "steam")} for a, r in records.items()
                           if tool.id in r.get("tools", [])])


class SetNotices(Operation):
    changes_things = True

    def perform(self, on: bool) -> Result:
        self.app.store.set_notices(on)
        return Result.success()


class SetMenuButton(Operation):
    """The back button that opens OptiScaler's menu in the game, "" for none."""
    changes_things = True

    def perform(self, button: str) -> Result:
        if button and button not in BITS:
            raise AfgError("bad_choice", "Unknown button.")
        self.app.store.set_option("menu_button", button)
        return Result.success()


class WatchMenuButton(Operation):
    """While a game with OptiScaler is open: says "back_button" each time the chosen button is pressed."""

    def perform(self, on: bool) -> Result:
        button = self.app.store.option("menu_button", "") if on else ""
        return Result.success(works=self.app.buttons.watch(button, lambda: self.app.emit("back_button")))


class CheckUpdates(Operation):
    """Asks GitHub for new versions, at most every six hours unless the person asks."""

    def perform(self, force: bool = False) -> Result:
        path = self.app.paths.runtime / "checked.json"
        seen = files.read_json(path, {})
        if not force and time.time() - seen.get("at", 0) < CHECK_EVERY:
            return Result.success(checked=False)
        errors, release = {}, seen.get("release")
        for tool in self.app.tools.values():
            try:
                tool.check_latest()
            except AfgError as error:
                errors[tool.id] = error.message
        try:
            # Someone on a test version hears about the next test version, everyone else only about finished ones.
            release = self.app.github.latest(PLUGIN_REPO, PLUGIN_FILE, "-" in self.app.version).to_dict()
        except AfgError:
            pass                                    # no published release yet
        message = "" if len(errors) < len(self.app.tools) else next(iter(errors.values()))
        files.write_json(path, {"at": seen.get("at", 0) if message else int(time.time()),
                                "release": release, "error": message})
        if message:
            return Result.failure("offline", message)
        return Result.success(checked=True, errors=errors)


class FetchUpdate(Operation):
    """Downloads the plugin's own new version and checks it. Decky then installs that file: it removes the
    old version before it looks at the new one, so a bad download must never get that far."""
    changes_things = True

    def perform(self) -> Result:
        found = files.read_json(self.app.paths.runtime / "checked.json", {}).get("release")
        if not found or not newer_plugin(found.get("version", ""), self.app.version):
            raise AfgError("no_release", "This is already the newest version.")
        release = Release(**found)
        if not release.sha256:
            raise AfgError("bad_package", "GitHub has no checksum for this version, so it was not used.")
        folder = clear_update(self.app.paths.runtime)
        folder.mkdir(parents=True)
        if shutil.disk_usage(folder).free < release.size * 4:
            raise AfgError("no_space", "Not enough free space. The update needs about %d MB." % (release.size * 4 // 1000000))
        target = folder / "any-frame-gen.zip"
        self.app.github.download(release, target, lambda done, total: self.app.emit("progress", "plugin", "downloading", done, total))
        self._check(target)
        return Result.success(file="file://%s" % target, name=PLUGIN_NAME, version=release.version, sha256=files.sha256(target))

    @staticmethod
    def _check(path: Path) -> None:
        try:
            with zipfile.ZipFile(path) as package:
                names = package.namelist()
                plugin = json.loads(package.read("any-frame-gen/plugin.json"))
                info = json.loads(package.read("any-frame-gen/package.json"))
            good = plugin["name"] == PLUGIN_NAME and info["type"] == "module" and \
                {"any-frame-gen/main.py", "any-frame-gen/dist/index.js"} <= set(names) and \
                all(n.startswith("any-frame-gen/") and ".." not in n.split("/") for n in names)
        except (KeyError, ValueError, OSError, zipfile.BadZipFile):
            good = False
        if not good:
            raise AfgError("bad_package", "The new version is packed differently than expected, so it was not used.")


def clear_update(runtime: Path) -> Path:
    folder = runtime / "update"
    shutil.rmtree(folder, ignore_errors=True)
    return folder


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
