"""The contract every tool follows. A new tool is one folder with a subclass, listed in tools/__init__.py."""
from __future__ import annotations

import os
import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from ..infrastructure import archive, files
from ..infrastructure.github import GitHub, Release, is_newer
from ..infrastructure.launch_options import Needs
from ..infrastructure.steam import Contents, Game
from ..known import Known
from ..result import AfgError

UPSCALER, FRAMEGEN = "upscaler", "framegen"
OK, MAYBE, NO = "ok", "maybe", "no"
Report = Callable[[str, int, int], None]        # stage, done, total


@dataclass
class Support:
    level: str = OK
    reason: str = ""

    def to_dict(self) -> Dict[str, str]:
        return {"level": self.level, "reason": self.reason}


@dataclass
class Status:
    installed: bool = False
    version: str = ""
    update: bool = False        # a newer version can be installed right now
    latest: str = ""
    notice: str = ""            # something the person should know or fix

    def to_dict(self) -> Dict[str, Any]:
        return dict(self.__dict__)


@dataclass
class Setting:
    """One control. `ini` is (section, key); without it the value is a preference used when applying."""
    key: str
    label: str
    help: str
    options: List[Tuple[str, str]]              # (value, shown name)
    default: str = ""
    ini: Optional[Tuple[str, str]] = None
    group: str = "Upscaler"
    writes: Dict[str, List[Tuple[str, str, str]]] = field(default_factory=dict)     # choices that need several ini values

    def lines(self, value: str) -> List[Tuple[str, str, str]]:
        """What choosing `value` writes in the ini."""
        return self.writes.get(value) or ([(*self.ini, value)] if self.ini else [])

    def read(self, values: Dict[str, str]) -> str:
        """The choice these ini values ("section|key") stand for."""
        def fits(lines: List[Tuple[str, str, str]]) -> bool:
            return all(values.get("%s|%s" % (section, key), "auto") == value for section, key, value in lines)
        current = values.get("|".join(self.ini or ()), self.default)
        return next((v for v in self.writes if fits(self.writes[v])), None) or \
            next((v for v in self.writes if self.writes[v][0][2] == current), current)


@dataclass
class GameContext:
    game: Game
    contents: Contents
    tools: List[str] = field(default_factory=list)      # every tool of the setup being looked at
    prefs: Dict[str, str] = field(default_factory=dict)
    ours: List[str] = field(default_factory=list)       # files we already placed
    others: List[str] = field(default_factory=list)     # other plugins' tools in the launch options
    known: Known = field(default_factory=Known)         # what the base of games says about it
    loaded_as: str = ""                                 # the file name in use there now

    @property
    def exe_dir(self) -> str:
        chosen = self.prefs.get("exe_dir", "")
        return chosen if chosen in self.contents.exe_dirs else (self.contents.exe_dirs or ["."])[0]

    @property
    def program(self) -> Optional[Path]:
        names = self.contents.programs.get(self.exe_dir)
        return self.game.folder / self.exe_dir / names[0] if names else None

    def path(self, name: str) -> str:
        return os.path.normpath(os.path.join(self.exe_dir, name))

    def has_foreign(self, name: str) -> bool:
        """True if the game folder has `name` and we did not put it there."""
        folder = self.game.folder / self.exe_dir
        try:
            names = os.listdir(folder)
        except OSError:
            return False
        ours = {p.lower() for p in self.ours}
        return any(n.lower() == name.lower() and self.path(n).lower() not in ours for n in names)


@dataclass
class FileChange:
    source: Path
    target: str                 # relative to the game's folder


@dataclass
class Plan:
    """What a setup does to a game. Operations carry it out; tools only describe it."""
    files: List[FileChange] = field(default_factory=list)
    ini_file: str = ""
    ini: List[Tuple[str, str, str]] = field(default_factory=list)
    needs: Needs = field(default_factory=Needs)
    leftovers: List[str] = field(default_factory=list)  # files the tool writes while the game runs
    prefs: Dict[str, str] = field(default_factory=dict)
    hint: str = ""


class Tool:
    id = ""
    name = ""
    kind = UPSCALER
    about = ""
    combines = ""
    repo = ""
    size_mb = 0
    standalone = True           # can be used without a host tool
    runs_inside: Tuple[str, ...] = ()
    settings: Tuple[Setting, ...] = ()

    def status(self) -> Status:
        raise NotImplementedError

    def install(self, report: Report) -> None:
        raise NotImplementedError

    def remove(self) -> None:
        raise NotImplementedError

    def check_latest(self) -> None:
        """Looks for a newer version online and remembers the answer."""

    def supports(self, ctx: GameContext) -> Support:
        return Support()

    def offers(self, setting: Setting, ctx: GameContext) -> bool:
        """False hides a setting that does nothing in this game."""
        return True

    def contribute(self, plan: Plan, ctx: GameContext) -> None:
        raise NotImplementedError

    def prepare(self, ctx: GameContext, report: Report) -> None:
        """Before a game gets this tool: whatever has to be ready outside the game."""

    def live(self) -> Optional[Tuple[str, str]]:
        """While a game runs: ("on", "ready", "dropped" or "off", what to say). None when it can't be told."""
        return None

    def release(self, flatpak: str) -> None:
        """After the last game in this Flatpak app stopped using the tool."""


class DownloadedTool(Tool):
    """A tool that is a GitHub release unpacked into the plugin's data folder."""
    asset = ""                          # pattern of the release file's name
    required: Tuple[str, ...] = ()      # files without which a package is unusable

    def __init__(self, root: Path, github: GitHub):
        self.root = root / self.id
        self.github = github

    @property
    def files_dir(self) -> Path:
        return self.root / "files"

    def pick(self, name: str) -> Optional[str]:
        """Which archive files to keep, and under what name."""
        return name

    def _info(self) -> Dict[str, Any]:
        return files.read_json(self.files_dir / "afg-package.json", {})

    def _latest(self) -> Optional[Release]:
        data = files.read_json(self.root / "latest.json", None)
        return Release(**data) if data else None

    def status(self) -> Status:
        info, latest = self._info(), self._latest()
        installed = bool(info) and all((self.files_dir / f).is_file() for f in self.required)
        version = info.get("version", "") if installed else ""
        return Status(installed, version, bool(installed and latest and is_newer(latest.version, version)),
                      latest.version if latest else "")

    def check_latest(self) -> None:
        files.write_json(self.root / "latest.json", self.github.latest(self.repo, self.asset).to_dict())

    def install(self, report: Report) -> None:
        report("checking", 0, 0)
        self.check_latest()
        release = self._latest()
        assert release is not None
        self.root.mkdir(parents=True, exist_ok=True)
        if shutil.disk_usage(self.root).free < release.size * 3:
            raise AfgError("no_space", "Not enough free space. %s needs about %d MB while it installs."
                           % (self.name, release.size * 3 // 1000000))
        with tempfile.TemporaryDirectory(dir=str(self.root), prefix=".install-") as tmp:
            package, fresh = Path(tmp) / "package", Path(tmp) / "files"
            self.github.download(release, package, lambda done, total: report("downloading", done, total))
            report("unpacking", 0, 0)
            archive.extract(package, fresh, self.pick)
            missing = [f for f in self.required if not (fresh / f).is_file()]
            if missing:
                raise AfgError("bad_package", "%s %s is packed differently than expected (no %s). "
                               "The installed version was kept." % (self.name, release.version, missing[0]))
            files.write_json(fresh / "afg-package.json", {"version": release.version, "url": release.url})
            old = Path(tmp) / "old"
            if self.files_dir.exists():
                os.replace(self.files_dir, old)
            try:
                os.replace(fresh, self.files_dir)
            except OSError:
                if old.exists():
                    os.replace(old, self.files_dir)
                raise

    def remove(self) -> None:
        shutil.rmtree(self.files_dir, ignore_errors=False) if self.files_dir.exists() else None


def added_elsewhere(ctx: GameContext, *names: str) -> Optional[Support]:
    """A tool that another plugin, or the person, already put in this game: two copies would fight."""
    if "Decky Framegen" in ctx.others and "OptiScaler" in names:
        return Support(NO, "Decky Framegen starts its own OptiScaler here. Remove it there first")
    for name in names:
        if name in ctx.contents.foreign:
            return Support(NO, "%s was already added by something else. Remove it there first" % name)
    return None


def anticheat_or_native(ctx: GameContext) -> Optional[Support]:
    """Shared by every tool that changes files inside the game."""
    if ctx.game.source != "steam":
        return Support(NO, "Only for games installed through Steam")
    if not ctx.contents.windows:
        return Support(NO, "No Windows program found in this game's folder")
    if ctx.contents.anticheat:
        return Support(NO, "Has anti-cheat. Changing its files can get an account banned")
    return None
