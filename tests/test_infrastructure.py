import tempfile
import unittest
import zipfile
from pathlib import Path

import support  # noqa: F401
from afg.infrastructure import archive, files, ini, steam
from afg.infrastructure.github import GitHub, is_newer
from afg.infrastructure.process import Processes
from afg.result import AfgError


class Infrastructure(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def test_ini_keeps_everything_else(self):
        text = "; hi\r\n[A]\r\nx = 1 \r\n\r\n[B]\r\nx=2\r\n"
        self.assertEqual("; hi\r\n[A]\r\nx = 1 \r\n\r\n[B]\r\nx=3\r\n", ini.put(text, "b", "X", "3"))
        self.assertEqual("[A]\nx=1\ny=2\n\n[B]\n", ini.put("[A]\nx=1\n\n[B]\n", "A", "y", "2"))
        self.assertEqual("5", ini.get(ini.put("", "New", "k", "5"), "New", "k"))
        self.assertEqual({"A|x": "1", "B|x": "2"}, ini.entries(text))

    def test_archive_refuses_paths_outside(self):
        with zipfile.ZipFile(self.dir / "a.zip", "w") as z:
            z.writestr("../evil.txt", "x")
        with self.assertRaises(AfgError):
            archive.extract(self.dir / "a.zip", self.dir / "out", lambda n: n)
        self.assertFalse((self.dir / "evil.txt").exists())
        with self.assertRaises(ValueError):
            files.child(self.dir, "../x")

    def test_versions(self):
        self.assertTrue(is_newer("0.10.0", "0.9.4"))
        self.assertFalse(is_newer("3.4.1", "3.4.1"))

    def test_latest_release_skips_previews_and_other_files(self):
        def release(tag, names, **more):
            return dict({"tag_name": tag, "html_url": "p", "assets": [
                {"name": n, "browser_download_url": "https://github.com/x/" + n, "size": 5, "digest": "sha256:AB"}
                for n in names]}, **more)
        hub = GitHub()
        hub.fetch_json = lambda url: [release("v4.0", ["HelixSR-4.0.zip"], prerelease=True),
                                      release("render-v3.4.1", ["HelixSR-Scaler-2.zip", "HelixSR-3.4.1.zip"])]
        found = hub.latest("a/b", r"helixsr-\d[\w.\-]*\.zip")
        self.assertEqual(("3.4.1", "https://github.com/x/HelixSR-3.4.1.zip", "ab"), (found.version, found.url, found.sha256))

    def test_finds_the_real_program(self):
        for path, size in {"Game.exe": 10, "Engine/Binaries/Win64/CrashReportClient.exe": 99,
                           "Engine/Binaries/Win64/EpicWebHelper.exe": 99, "Name/Binaries/Win64/Name-Win64-Shipping.exe": 50,
                           "Name/Binaries/Win64/nvngx_dlss.dll": 1, "redist/vc_redist.exe": 500}.items():
            (self.dir / path).parent.mkdir(parents=True, exist_ok=True)
            (self.dir / path).write_text("x" * size)
        seen = steam.inspect(self.dir)
        self.assertEqual("Name/Binaries/Win64", seen.exe_dirs[0])
        self.assertEqual(["dlss"], seen.features)
        self.assertFalse(seen.anticheat)
        (self.dir / "EasyAntiCheat").mkdir()
        self.assertTrue(steam.inspect(self.dir).anticheat)

    def test_running_games(self):
        (self.dir / "42").mkdir()
        (self.dir / "42/environ").write_bytes(b"A=1\0SteamAppId=1091500\0")
        (self.dir / "43").mkdir()
        self.assertEqual({"1091500"}, Processes(self.dir).running_apps())


if __name__ == "__main__":
    unittest.main()
