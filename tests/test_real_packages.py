"""Runs the real releases through a pretend game. Needs AFG_PACKAGES=<folder with the downloaded files>:
Optiscaler_*.7z and HelixSR-*.zip. Skipped without it, because the files are large."""
import os
import shutil
import unittest
from pathlib import Path

from support import UPSCALER, DeckCase, FakeGitHub
from afg.infrastructure import files, ini
from afg.operations import games

PACKAGES = Path(os.environ.get("AFG_PACKAGES", "/nonexistent"))


class Real(FakeGitHub):
    def download(self, release, target, progress=None):
        pattern = "HelixSR-*.zip" if "HelixSR" in release.url else "Optiscaler_*.7z"
        shutil.copyfile(next(PACKAGES.glob(pattern)), target)


@unittest.skipUnless(PACKAGES.is_dir(), "AFG_PACKAGES is not set")
class RealPackages(DeckCase):
    def test_setup_and_restore(self):
        self.app.github = Real()
        for tool in ("optiscaler", "helixsr"):
            self.app.tools[tool].github = self.app.github
        folder = self.add_game("10", "Game", files={"Game.exe": "x", UPSCALER: "game amd", "nvngx_dlss.dll": ""})
        before = self.snapshot(folder)
        self.ok(self.apply("10", "optiscaler+helixsr"))
        names = {p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()}
        for name in ("dxgi.dll", "OptiScaler.ini", "fakenvapi.dll", "libxess.dll", "D3D12_Optiscaler/D3D12Core.dll",
                     "amd_fidelityfx_upscaler_dx12.amd.dll", UPSCALER):
            self.assertIn(name, names)
        self.assertGreater((folder / UPSCALER).stat().st_size, 50_000_000)
        self.assertNotIn("setup_linux.sh", names)
        text = files.read_text(folder / "OptiScaler.ini")
        self.assertEqual("fsr31", ini.get(text, "Upscalers", "Dx12Upscaler"))
        known = ini.entries(text)
        for setting in self.app.tools["optiscaler"].settings:
            if setting.ini:
                for section, key, _ in setting.lines(setting.default):
                    self.assertIn("%s|%s" % (section, key), known, "this OptiScaler no longer has the setting")
        self.ok(games.RestoreGame(self.app)("10", ""))
        self.assertEqual(before, self.snapshot(folder))


if __name__ == "__main__":
    unittest.main()
