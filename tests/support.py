"""A pretend Steam Deck in a temporary folder."""
import json
import logging
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "py_modules"))

from afg.app import App, Paths  # noqa: E402
from afg.infrastructure.github import Release  # noqa: E402
from afg.operations import games, tools  # noqa: E402
from afg.result import AfgError  # noqa: E402

INI = "; note\r\n[Upscalers]\r\nDx12Upscaler=auto\r\n\r\n[FSR]\r\nUpscalerIndex=auto\r\nFsr4ForceEnableInt8=auto\r\n" \
      "\r\n[Menu]\r\nUseHQFont=auto\r\nShowFps=auto\r\n\r\n[Log]\r\nLogToFile=auto\r\n"
UPSCALER = "amd_fidelityfx_upscaler_dx12.dll"


class FakeGitHub:
    def __init__(self):
        self.versions = {"optiscaler/OptiScaler": "0.9.4", "lonewolf0622/HelixSR": "3.4.1", "eugeniosegala/MAKO": "5.9.0"}
        self.offline = self.broken = False

    def latest(self, repo, asset):
        if self.offline:
            raise AfgError("offline", "Could not reach GitHub.")
        if repo not in self.versions:
            raise AfgError("no_release", "none")
        return Release(self.versions[repo], "https://github.com/%s/x" % repo, 10)

    def download(self, release, target, progress=None):
        if self.offline:
            raise AfgError("offline", "The download failed.")
        v = release.version
        content = {"readme.txt": "x"} if self.broken else {
            "HelixSR-3/HLX-FSR4/" + UPSCALER: "helix " + v, "HelixSR-3/LICENSE": "free", "HelixSR-3/setup/a.py": "no",
        } if "HelixSR" in release.url else {
            "OptiScaler.dll": "opti " + v, "OptiScaler.ini": INI, UPSCALER: "amd " + v, "libxess.dll": "xess",
            "D3D12_Optiscaler/D3D12Core.dll": "core", "setup_linux.sh": "no", "Licenses/a.txt": "l"}
        with zipfile.ZipFile(target, "w") as z:
            for name, text in content.items():
                z.writestr(name, text)
        if progress:
            progress(10, 10)


class FakeHost:
    error = ""

    def __init__(self):
        self.installed, self.calls = False, []
        self.engine, self.old = "5.9.0", False

    def call(self, method, *args, timeout=0):
        self.calls.append(method)
        if method == "check_mako_installed":
            return {"installed": self.installed, "installed_engine_version": self.engine if self.installed else None,
                    "expected_engine_version": "5.9.0", "engine_update_required": self.old,
                    "host_architecture_supported": True}
        self.installed = method == "install_mako"
        return {"success": True}


class FakeProcesses:
    def __init__(self):
        self.open = set()

    def running_apps(self):
        return self.open


class DeckCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.steam = self.home / ".local/share/Steam"
        (self.steam / "steamapps/common").mkdir(parents=True)
        (self.steam / "steamapps/libraryfolders.vdf").write_text(
            '"libraryfolders"\n{\n "0"\n {\n  "path" "%s"\n }\n}' % self.steam)
        plugin = self.home / "homebrew/plugins/afg"
        plugin.mkdir(parents=True)
        (plugin / "package.json").write_text(json.dumps({"version": "0.1.0"}))
        self.github, self.host, self.processes, self.events = FakeGitHub(), FakeHost(), FakeProcesses(), []
        logger = logging.getLogger("afg-test")
        logger.disabled = True
        self.app = App(Paths(self.home, self.home / "settings", self.home / "data", plugin), self.host, logger,
                       lambda *a: self.events.append(a), self.github, self.processes)

    def add_game(self, appid, name, **contents):
        """contents: files={path: text}"""
        folder = self.steam / "steamapps/common" / name
        for path, text in contents.get("files", {}).items():
            (folder / path).parent.mkdir(parents=True, exist_ok=True)
            (folder / path).write_text(text)
        folder.mkdir(exist_ok=True)
        (self.steam / ("steamapps/appmanifest_%s.acf" % appid)).write_text(
            '"AppState"\n{\n "appid" "%s"\n "name" "%s"\n "installdir" "%s"\n "buildid" "1"\n}' % (appid, name, name))
        return folder

    def snapshot(self, folder):
        return {p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*") if p.is_file()}

    def ok(self, result):
        self.assertTrue(result.ok, result.message)
        return result.data

    def fails(self, result, code):
        self.assertFalse(result.ok)
        self.assertEqual(code, result.code, result.message)
        return result

    def apply(self, appid, up="none", fg="none", options=""):
        return games.ApplySetup(self.app)(appid, up, fg, options)

    def show(self, appid):
        return self.ok(games.ShowGame(self.app)(appid))

    def install(self, tool):
        return tools.InstallTool(self.app)(tool)
