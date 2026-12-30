"""The report: what it holds, what it leaves out, and how it is handed over."""
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from support import DeckCase
from afg.infrastructure.process import Processes
from afg.infrastructure.share import Share
from afg.operations import report

EXE, WIN = "Ride/Binaries/Win64/Ride-Win64-Shipping.exe", "Ride/Binaries/Win64"
LOCAL = "steamapps/compatdata/3949040/pfx/drive_c/users/steamuser/AppData/Local/Ride/Saved"


def get(url):
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url, timeout=5) as r:
        return r.read().decode()


class Reports(DeckCase):
    def setUp(self):
        super().setUp()
        self.addCleanup(self.app.share.close)

    def make(self, options=""):
        data = self.ok(report.MakeReport(self.app)("3949040", options))
        return data, (self.app.paths.home / "Downloads" / data["file"]).read_text()

    def test_holds_logs_options_and_what_changed(self):
        (self.app.paths.home / "Downloads").mkdir(exist_ok=True)
        folder = self.add_game("3949040", "RV There Yet?", files={EXE: "x", "Engine/nvngx_dlss.dll": ""})
        own = self.steam / LOCAL / "Config/Windows/GameUserSettings.ini"
        own.parent.mkdir(parents=True)
        own.write_text("DLSS=1\nQuality=0\n")
        (self.steam / LOCAL / "SaveGames").mkdir()
        (self.steam / LOCAL / "SaveGames/76561198000000001.sav").write_text("x")
        self.ok(self.apply("3949040", "optiscaler"))
        (folder / WIN / "OptiScaler.log").write_text(
            "[10:00:00.1] [I] Creating new xess upscaler\n[10:00:01.1] [I] chatter\n" + "[10:00:02.1] [E] Upscaler can't created\n" * 3)
        report.note_options(self.app, "3949040", 5)
        own.write_text("DLSS=0\nQuality=3\n")
        report.note_options(self.app, "3949040", 5)
        report.note_options(self.app, "3949040", 5)
        data, text = self.make("-ExecCmds=\"x\" %command%")
        self.assertEqual("any-frame-gen-rv-there-yet.txt", data["file"])
        for part in ("-DLSS=1", "+DLSS=0", "+Quality=3", "-ExecCmds=\"x\" %command%", "can't created  (x3)", "LogToFile=true", "SaveGames/(steam id).sav"):
            self.assertIn(part, text)
        self.assertEqual(1, text.count("-DLSS=1"))
        self.assertNotIn(str(self.app.paths.home), text)
        self.assertNotIn("76561198000000001", text)

    def test_works_with_nothing_there(self):
        (self.app.paths.home / "Downloads").mkdir(exist_ok=True)
        self.add_game("3949040", "RV There Yet?", files={EXE: "x"})
        self.assertIn("(not there)", self.make()[1])


class Sharing(unittest.TestCase):
    def test_only_its_own_address_and_only_while_open(self):
        share = Share()
        self.addCleanup(share.close)
        url = share.open("a.txt", "<b>é</b>", "127.0.0.1")
        self.assertEqual("<b>é</b>", get(url + "/file"))
        self.assertIn("&lt;b&gt;é", get(url))
        for other in ("/", "/file", "/../a.txt"):
            with self.assertRaises(urllib.error.HTTPError):
                get(url.rsplit("/", 1)[0] + other)
        second = share.open("b.txt", "b", "127.0.0.1")
        self.assertNotEqual(url, second)
        with self.assertRaises(urllib.error.HTTPError):
            get(url)
        share.close()
        with self.assertRaises(urllib.error.URLError):
            get(second)
        self.assertEqual("", share.open("c.txt", "c", ""))


class Commands(unittest.TestCase):
    def test_only_this_games_windows_programs(self):
        with tempfile.TemporaryDirectory() as tmp:
            for pid, app, words in (("1", "7", ["Z:\\g\\Ride.exe", "-ExecCmds=a 1,b 1"]), ("2", "7", ["/bin/reaper"]), ("3", "8", ["x.exe"])):
                p = Path(tmp) / pid
                p.mkdir()
                (p / "environ").write_bytes(b"A=1\0SteamAppId=" + app.encode() + b"\0")
                (p / "cmdline").write_bytes(b"\0".join(w.encode() for w in words) + b"\0")
            self.assertEqual(["Z:\\g\\Ride.exe | -ExecCmds=a 1,b 1"], Processes(Path(tmp)).commands("7"))
