"""Reads the Steam library and looks at what is inside a game's folder."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

_TOKEN = re.compile(r'"((?:[^"\\]|\\.)*)"|([{}])')
_NOT_GAMES = re.compile(r"^(proton\b|steam linux runtime|steamworks common|steamvr\b)", re.I)
_NOT_THE_GAME = re.compile(
    r"unins|crash|launcher|setup|redist|dxwebsetup|easyanticheat|eac|battleye|beservice|report|helper|cefprocess|"
    r"touchup|cleanup|installer|vc_?redist|dotnet|benchmark", re.I)
_ANTICHEAT = ("easyanticheat", "battleye", "beclient", "equ8", "start_protected_game", "anticheatexpert",
              "xigncode", "nprotect", "gameguard")
ASIDE = ".afg-taking-over"       # where another plugin's files wait while a game changes hands
_SKIP_DIRS = {"_commonredist", "__installer", "redist", "directx", "mono", "monobleedingedge", ASIDE}
_FEATURES = {
    "nvngx_dlss.dll": "dlss", "sl.dlss.dll": "dlss", "nvngx_dlssg.dll": "dlssg",
    "amd_fidelityfx_upscaler_dx12.dll": "fsr31", "amd_fidelityfx_dx12.dll": "fsr31", "amd_fidelityfx_vk.dll": "fsr31",
    "libxess.dll": "xess", "libxess_dx11.dll": "xess",
    "ffx_fsr2_api_x64.dll": "fsr2", "ffx_fsr2_api_dx12_x64.dll": "fsr2",
    "ffx_fsr3upscaler_x64.dll": "fsr3", "amd_fidelityfx_loader_dx12.dll": "fsr31",
}

# Files that only exist where someone installed these tools.
_MARKS = {"optiscaler.ini": ["OptiScaler"], "framegen_patch": ["OptiScaler"], "helixsr-install.json": ["HelixSR"],
          "helixsr-scaler.files": ["OptiScaler", "HelixSR"], "amd_fidelityfx_upscaler_dx12.amd.dll": ["HelixSR"]}


def _marks(low: str) -> List[str]:
    if low.startswith("amd_fidelityfx") and low.endswith(".original.dll"):
        return ["HelixSR"]                          # the game's own file, kept by HelixSR's installer
    return _MARKS.get(low, [])


def parse_vdf(text: str) -> Dict[str, Any]:
    root: Dict[str, Any] = {}
    stack, key = [root], None
    for quoted, brace in _TOKEN.findall(text):
        if brace == "{":
            node: Dict[str, Any] = {}
            stack[-1][(key or "").lower()] = node
            stack.append(node)
            key = None
        elif brace == "}":
            if len(stack) > 1:
                stack.pop()
            key = None
        elif key is None:
            key = quoted.replace("\\\\", "\\").replace('\\"', '"')
        else:
            stack[-1][key.lower()] = quoted.replace("\\\\", "\\").replace('\\"', '"')
            key = None
    return root


@dataclass
class Game:
    appid: str
    name: str
    folder: Path
    build: str = ""
    # For games that did not come from Steam's store (see afg/launchers).
    source: str = "steam"
    detail: str = ""            # the emulator, or what kind of game it is
    steam: str = ""             # its id in Steam, "" when Steam doesn't have it
    keep: str = "steam"         # who keeps the launch options: "steam", "shortcut" (also Steam) or "own"
    own_id: str = ""            # its id in a launcher that keeps them
    flatpak: str = ""           # the Flatpak app it runs in
    blocked: str = ""           # why MAKO can't start from here
    unsure: str = ""            # why it might not work
    hint: str = ""              # what to choose inside the game
    played: int = 0             # when Steam last started it

    def __post_init__(self) -> None:
        if not self.steam and self.keep != "own":
            self.steam = self.appid


@dataclass
class Contents:
    """What a game's folder holds. Paths are relative to it."""
    exe_dirs: List[str] = field(default_factory=list)     # best guess first
    features: List[str] = field(default_factory=list)     # dlss, dlssg, fsr31, xess
    fsr_files: List[str] = field(default_factory=list)    # AMD's separate FSR 3.1 upscaler DLLs
    anticheat: bool = False
    foreign: List[str] = field(default_factory=list)      # tools in there that we did not place
    places: List[str] = field(default_factory=list)       # the folders they are in
    programs: Dict[str, List[str]] = field(default_factory=dict)    # programs per folder, the likely game first
    engine: str = ""                                      # "Unreal Engine" or "Unity", when it shows

    @property
    def windows(self) -> bool:
        return bool(self.exe_dirs)


class SteamLibrary:
    def __init__(self, home: Path):
        self.home = home

    def _roots(self) -> List[Path]:
        roots: List[Path] = []
        for base in (self.home / ".local/share/Steam", self.home / ".steam/steam"):
            for vdf in (base / "steamapps/libraryfolders.vdf", base / "config/libraryfolders.vdf"):
                try:
                    data = parse_vdf(vdf.read_text("utf-8", "replace")).get("libraryfolders", {})
                except OSError:
                    continue
                roots += [Path(v["path"]) for v in data.values() if isinstance(v, dict) and v.get("path")]
            roots.append(base)
        unique: Dict[str, Path] = {}
        for r in roots:
            if (r / "steamapps").is_dir():
                unique.setdefault(os.path.realpath(r), r)
        return list(unique.values())

    def games(self) -> List[Game]:
        found: Dict[str, Game] = {}
        for root in self._roots():
            for acf in sorted((root / "steamapps").glob("appmanifest_*.acf")):
                try:
                    app = parse_vdf(acf.read_text("utf-8", "replace")).get("appstate", {})
                except OSError:
                    continue
                appid, name, folder = app.get("appid", ""), app.get("name", ""), app.get("installdir", "")
                path = root / "steamapps/common" / folder
                if appid.isdigit() and folder and not _NOT_GAMES.match(name) and path.is_dir():
                    found.setdefault(appid, Game(appid, name or folder, path, app.get("buildid", ""),
                                                 played=int(app.get("lastplayed") or 0)))
        return sorted(found.values(), key=lambda g: g.name.lower())

    def own_options(self, appid: str) -> Optional[Path]:
        """The file where an Unreal game keeps the options of its own menu, inside its Proton folder."""
        for root in self._roots():
            local = root / "steamapps/compatdata" / appid / "pfx/drive_c/users/steamuser/AppData/Local"
            found = [p for place in ("Windows", "WindowsNoEditor", "WindowsClient")
                     for name in ("", ".afg-saved") for p in local.glob("*/Saved/Config/%s/GameUserSettings.ini%s" % (place, name))]
            if found:
                return found[0].with_name("GameUserSettings.ini")
        return None

    def game(self, appid: str) -> Optional[Game]:
        return next((g for g in self.games() if g.appid == str(appid)), None)


def inspect(folder: Path, ignore: Iterable[str] = (), max_depth: int = 7) -> Contents:
    exes: List[Tuple[int, int, str]] = []
    places: List[str] = []
    features, fsr_files, foreign, anticheat = set(), [], set(), False
    ignored = {p.lower() for p in ignore}
    base, engine = str(folder), ""
    for current, dirs, names in os.walk(base):
        rel = os.path.relpath(current, base)
        depth = 0 if rel == "." else rel.count(os.sep) + 1
        lowered = [d.lower() for d in dirs]
        anticheat = anticheat or any(a in d for d in lowered for a in _ANTICHEAT)
        dirs[:] = [] if depth >= max_depth else sorted(d for d in dirs if d.lower() not in _SKIP_DIRS)
        for name in names:
            low = name.lower()
            path = os.path.normpath(os.path.join(rel, name))
            if path.lower() in ignored:
                continue
            anticheat = anticheat or any(a in low for a in _ANTICHEAT)
            if low == "unityplayer.dll":
                engine = "Unity"
            elif re.search(r"-(win64|wingdk)-shipping\.exe$", low):
                engine = "Unreal Engine"
            found = _marks(low)
            foreign.update(found)
            if found and rel not in places:
                places.append(rel)
            if low in _FEATURES:
                features.add(_FEATURES[low])
                if low == "amd_fidelityfx_upscaler_dx12.dll":
                    fsr_files.append(path)
            if low.endswith(".exe") and not _NOT_THE_GAME.search(low):
                exes.append((_rank(rel, low), _size(os.path.join(current, name)), rel, name))
    ordered: List[str] = []
    programs: Dict[str, List[str]] = {}
    for _, _, rel, name in sorted(exes, key=lambda e: (-e[0], -e[1], len(e[2]))):
        programs.setdefault(rel, []).append(name)
        if rel not in ordered:
            ordered.append(rel)
    return Contents(ordered[:6], sorted(features), sorted(fsr_files), anticheat, sorted(foreign), places, programs, engine)


def _rank(rel: str, exe: str) -> int:
    path = rel.lower().replace("\\", "/")
    if "engine/" in path + "/":
        return 0                                    # Unreal's own helper programs
    if exe.endswith("-shipping.exe"):
        return 4                                    # Unreal: the real game, not the starter in the root
    if re.search(r"(^|/)binaries/(win64|wingdk)$", path):
        return 3
    if re.search(r"(^|/)(bin/x64_dx12|x64_dx12)$", path):
        return 3
    if re.search(r"(^|/)(x64|win64|bin64)$", path):
        return 2
    return 1


def _size(path: str) -> int:
    try:
        return os.path.getsize(path)
    except OSError:
        return 0
