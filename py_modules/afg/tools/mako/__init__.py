"""MAKO: frame generation from outside the game. https://github.com/eugeniosegala/MAKO

Its own Decky plugin runs unedited inside ours (see host.py). Here it is only put behind the
common contract: installed, version, and the program that has to start the game.
"""
from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from ...infrastructure import files
from ...infrastructure.github import GitHub, is_newer
from ...infrastructure.steam import Game
from ...result import AfgError
from ..base import FRAMEGEN, MAYBE, NO, GameContext, Plan, Report, Status, Support, Tool
from .host import MakoHost

WRAPPER = "~/.local/bin/mako-run"


class Mako(Tool):
    id = "mako"
    name = "MAKO"
    kind = FRAMEGEN
    about = "Adds frames from outside the game, so it works in almost any"
    combines = "Works with every upscaler"
    repo = "eugeniosegala/MAKO"
    size_mb = 0                 # comes with this plugin

    def __init__(self, root: Path, github: GitHub, host: MakoHost, plugins_dir: Path, home: Path):
        self.root = root / self.id
        self.home = home
        self.github = github
        self.host = host
        self.plugins_dir = plugins_dir
        self._seen: Optional[Dict[str, Any]] = None
        self._seen_at = 0.0

    def _check(self) -> Dict[str, Any]:
        # MAKO hashes its files on every check, so the answer is kept for a moment.
        if self._seen is None or time.monotonic() - self._seen_at > 20:
            self._seen, self._seen_at = self.host.call("check_mako_installed"), time.monotonic()
        return self._seen

    def status(self) -> Status:
        if self.host.error:
            return Status(notice="MAKO could not start: %s" % self.host.error)
        seen = self._check()
        installed = bool(seen.get("installed"))
        latest = files.read_json(self.root / "latest.json", {}).get("version", "")
        expected = seen.get("expected_engine_version") or ""
        version = seen.get("installed_engine_version") or ""
        newer = bool(installed and version and expected and is_newer(version, expected))
        notice = ""
        if not seen.get("host_architecture_supported", True):
            notice = seen.get("error") or "MAKO does not support this device"
        elif self._standalone():
            notice = "The separate MAKO plugin is also installed and shares MAKO's files. Remove one of the two in Decky"
        elif newer:
            notice = "MAKO %s is already installed and stays. Updating in MAKO's own panel would bring back %s" \
                     % (version, expected)
        elif latest and expected and is_newer(latest, expected):
            notice = "MAKO %s is out. It comes with the next Any Frame Gen update" % latest
        return Status(installed, version, bool(installed and not newer and seen.get("engine_update_required")),
                      expected, notice)

    def _standalone(self) -> bool:
        for manifest in self.plugins_dir.glob("*/plugin.json"):
            if "mako" in str(files.read_json(manifest, {}).get("name", "")).lower():
                return True
        return False

    def check_latest(self) -> None:
        release = self.github.latest(self.repo, r"mako-renderer-v[\d.]+-linux\.tar\.xz")
        files.write_json(self.root / "latest.json", release.to_dict())

    def _do(self, method: str) -> None:
        self._seen = None
        answer = self.host.call(method, timeout=600)
        self._seen = None
        if not answer.get("success"):
            raise AfgError("mako", answer.get("error") or answer.get("message") or "MAKO could not finish.")

    def install(self, report: Report) -> None:
        report("unpacking", 0, 0)
        self._do("install_mako")

    def remove(self) -> None:
        self._do("uninstall_mako")

    def supports(self, ctx: GameContext) -> Support:
        if ctx.game.blocked:
            return Support(NO, ctx.game.blocked)
        if ctx.game.unsure:
            return Support(MAYBE, ctx.game.unsure)
        if "Decky Framegen" in ctx.others:
            return Support(MAYBE, "Decky Framegen also starts here. Use frame generation in only one of them")
        if "LSFG-VK" in ctx.others:                 # MAKO's launcher disables its layer
            return Support(MAYBE, "LSFG-VK is also set up here. MAKO turns it off in this game")
        return Support()

    def contribute(self, plan: Plan, ctx: GameContext) -> None:
        plan.needs.wrapper = WRAPPER
        if ctx.game.source != "steam":
            plan.needs.wrapper = str(self.home / WRAPPER[2:])       # not every launcher knows what ~ is
            plan.hint = plan.hint or ctx.game.hint

    # A Flatpak app sees neither MAKO's files nor its settings until it is allowed to. MAKO has the
    # code for that; here it is only asked, and what we allowed is remembered so it can be taken back.
    @property
    def _allowed(self) -> Path:
        return self.root / "flatpaks.json"

    def _ask(self, method: str, *args: Any) -> Dict[str, Any]:
        answer = self.host.call(method, *args, timeout=600)
        if not answer.get("success"):
            raise AfgError("mako", answer.get("error") or answer.get("message") or "MAKO could not finish.")
        return answer

    def prepare(self, ctx: GameContext, report: Report) -> None:
        game = ctx.game
        if not game.flatpak:
            return
        report("preparing", 0, 0)
        app = next((a for a in self._ask("get_flatpak_apps")["apps"] if a["app_id"] == game.flatpak), None)
        if app is None:
            raise AfgError("no_app", "%s is not installed as a Flatpak app (%s)." % (game.detail, game.flatpak))
        if app.get("has_filesystem_override") and app.get("has_required_env_override"):
            return
        version = app.get("runtime_version")
        if not version:
            raise AfgError("runtime", "MAKO doesn't support the Flatpak version of %s yet." % game.detail)
        if not self._ask("check_flatpak_extension_status").get("installed_" + version.replace(".", "_")):
            self._ask("install_flatpak_extension", version)
        self._ask("set_flatpak_app_override", game.flatpak)
        allowed = files.read_json(self._allowed, [])
        files.write_json(self._allowed, sorted(set(allowed) | {game.flatpak}))

    def live(self) -> Optional[Tuple[str, str]]:
        """From the status MAKO's renderer keeps while it is inside a game."""
        answer = self.host.call("get_runtime_status")
        if not answer.get("success"):
            return None
        found = [c for c in answer.get("contexts", []) if c.get("role") == "frame-generation"]
        active = next((c for c in found if c.get("frame_generation_active")), None)
        if active:
            applied = active.get("applied", {})
            return "on", "adaptive" if applied.get("adaptive") else "%sx" % applied.get("multiplier", "")
        if any(c.get("phase") != "failed" for c in found):
            return "ready", "MAKO is loaded, but its frame generation is off"
        return "off", "MAKO did not load" if not found else "MAKO could not start"

    def release(self, flatpak: str) -> None:
        allowed = files.read_json(self._allowed, [])
        if flatpak in allowed:                      # prepared by the person in MAKO's panel: theirs to undo
            self._ask("remove_flatpak_app_override", flatpak)
            files.write_json(self._allowed, [a for a in allowed if a != flatpak])
