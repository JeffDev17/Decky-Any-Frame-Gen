import os
import struct
import time
import unittest
from pathlib import Path

from support import DeckCase
from afg.infrastructure import launch_options, optiscaler_log, pe
from afg.infrastructure.launch_options import Added, Needs
from afg.known import KnownGames, key
from afg.operations import games, tools
from afg.tools.optiscaler import KEEP

EXE = "Ride/Binaries/Win64/Ride-Win64-Shipping.exe"
WIN = "Ride/Binaries/Win64/"


def program(*dlls):
    """The smallest Windows program that asks for these DLLs."""
    head, start = 0x40, 0x200
    names, table = b"", b""
    base = start + 20 * (len(dlls) + 1)
    for d in dlls:
        table += struct.pack("<IIIII", 0, 0, 0, 0x1000 + base - start + len(names), 0)
        names += d.encode() + b"\0"
    body = table + b"\0" * 20 + names
    out = b"MZ".ljust(0x3C, b"\0") + struct.pack("<I", head)
    out += b"PE\0\0" + struct.pack("<HHIIIHH", 0x8664, 1, 0, 0, 0, 240, 0)
    out += (struct.pack("<H", 0x20B).ljust(112, b"\0") + struct.pack("<IIII", 0, 0, 0x1000, len(table) + 20)).ljust(240, b"\0")
    out += b".rdata\0\0" + struct.pack("<IIII", len(body), 0x1000, len(body), start) + b"\0" * 16
    return out.ljust(start, b"\0") + body


def log(*lines):
    return "".join("[%s.123456] [I] %s\n" % line for line in lines)


class Reading(unittest.TestCase):
    def test_names_match_however_written(self):
        base = KnownGames()
        self.assertEqual(key("Marvel’s Spider-Man® (2018)"), key("MARVEL'S SPIDER MAN"))
        rv = base.about("RV There Yet?", ["Ride-Win64-Shipping.exe"])
        self.assertEqual((True, ["DLSS"], True), (rv.listed, rv.inputs, rv.patch))
        self.assertFalse(base.about("A game nobody knows", ["game.exe"]).listed)
        self.assertGreater(len(base.data["games"]), 500)

    def test_broken_base_means_nothing_known(self):
        self.assertFalse(KnownGames(Path("/nonexistent")).about("RV There Yet?", []).listed)

    def test_program_names_its_dlls(self):
        path = Path(self.enterContext(__import__("tempfile").TemporaryDirectory())) / "a.exe"
        path.write_bytes(program("KERNEL32.dll", "WINMM.dll"))
        self.assertEqual(["kernel32.dll", "winmm.dll"], pe.imports(path))
        for bad in (b"", b"MZ", b"not a program", path.read_bytes()[:300]):
            path.write_bytes(bad)
            self.assertEqual([], pe.imports(path))

    def test_log(self):
        made, gone = "Creating new xess upscaler", "releasing feature with id 1000000"
        on = optiscaler_log.parse(log(("23:59:00", "x"), ("23:59:30", made), ("00:10:00", "y")))
        self.assertEqual((True, "xess", 630), (on.on, on.upscaler, on.used))
        off = optiscaler_log.parse(log(("10:00:00", "Game patching is successful"), ("10:01:00", made), ("10:01:05", gone), ("10:09:00", "y")))
        self.assertEqual((False, 5, 475, True), (off.on, off.used, off.after, off.patched))
        again = optiscaler_log.parse(log(("10:00:00", made), ("10:00:10", gone), ("10:00:11", made)))
        self.assertTrue(again.on)
        self.assertEqual("", optiscaler_log.parse("garbage\n[1] x").upscaler)

    def test_launch_argument(self):
        needs = Needs(["dxgi"], "", ["-dx12"])
        for before in ("", "mangohud %command% -nointro", "%command%", "-nosplash"):
            text, added = launch_options.add(before, needs)
            self.assertTrue(text.endswith("-dx12"), text)
            self.assertTrue(launch_options.present(text, added))
            self.assertEqual(before, launch_options.remove(text, Added.from_dict(added.to_dict())))
        text, added = launch_options.add("%command% -dx12", needs)
        self.assertEqual("%command% -dx12", launch_options.remove(text, added))


class KnownSetups(DeckCase):
    name = "Some Unreal Game"       # not on the list; RV There Yet? itself has its menu reversed

    def rv(self, **more):
        return self.add_game("3949040", self.name, files={EXE: "x", "Engine/nvngx_dlss.dll": ""}, **more)

    def play(self, folder, text=None, ago=0):
        """The game ran after the setup went in, leaving this log."""
        record = self.app.store.record("3949040")
        record["applied_at"] -= 1000
        self.app.store.save_record("3949040", record)
        self.rv(played=int(time.time()) - 500)
        if text is not None:
            (folder / WIN / "OptiScaler.log").write_text(text)

    def options_file(self):
        path = self.steam / "steamapps/compatdata/3949040/pfx/drive_c/users/steamuser/AppData/Local/Ride/Saved/Config/Windows/GameUserSettings.ini"
        path.parent.mkdir(parents=True)
        path.write_text("mine")
        return path

    def test_patch_goes_in_by_itself_and_out_again(self):
        self.name = "The Midnight Walk"
        folder = self.rv()
        before = self.snapshot(folder)
        shown = self.show("3949040")
        self.assertEqual((True, True, ["DLSS", "FSR"], "Unreal Engine"),
                         (shown["known"]["listed"], shown["known"]["patch"], shown["known"]["inputs"], shown["engine"]))
        self.ok(self.apply("3949040", "optiscaler"))
        self.assertEqual("patch 0.45", (folder / WIN / "plugins/OptiPatcher.asi").read_text())
        text = (folder / WIN / "OptiScaler.ini").read_text()
        for line in ("LoadAsiPlugins=true", "LogToFile=true", "LogLevel=2"):
            self.assertIn(line, text)
        shown = self.show("3949040")
        self.assertEqual(("active", "waiting", "In the game, turn on DLSS"), (shown["status"], shown["check"]["state"], shown["hint"]))
        self.ok(games.RestoreGame(self.app)("3949040", ""))
        self.assertEqual(before, self.snapshot(folder))
        self.assertFalse((folder / WIN / "plugins").exists())

    def test_offline_goes_on_without_the_patch_and_says_so(self):
        folder = self.rv()
        self.ok(self.install("optiscaler"))
        self.github.offline = True
        self.ok(self.apply("3949040", "optiscaler"))
        self.assertFalse((folder / WIN / "plugins").exists())
        self.assertEqual("pending", self.show("3949040")["status"])
        self.github.offline = False
        self.ok(self.apply("3949040", "optiscaler"))
        self.assertEqual("active", self.show("3949040")["status"])

    def test_works(self):
        folder = self.rv()
        self.ok(self.apply("3949040", "optiscaler"))
        self.play(folder, log(("10:00:00", "Creating new xess upscaler"), ("10:30:00", "releasing feature with id 1"), ("10:30:01", "bye")))
        self.assertEqual("working", self.show("3949040")["check"]["state"])

    def test_game_turns_it_off_and_its_options_are_reset(self):
        folder, own = self.rv(), self.options_file()
        self.ok(self.apply("3949040", "optiscaler"))
        self.play(folder, log(("10:00:00", "Creating new xess upscaler"), ("10:00:04", "releasing feature with id 1"), ("10:20:00", "bye")))
        check = self.show("3949040")["check"]
        self.assertEqual(("off", "keep"), (check["state"], check["fix"]))
        self.processes.open = {"3949040"}
        self.assertEqual(("off", ""), (self.show("3949040")["check"]["state"], self.show("3949040")["check"]["fix"]))
        self.fails(games.FixGame(self.app)("3949040", "options", ""), "running")
        self.processes.open = set()
        self.ok(games.FixGame(self.app)("3949040", "options", ""))
        self.assertFalse(own.exists())
        check = self.show("3949040")["check"]
        self.assertEqual(("waiting", "back"), (check["state"], check["fix"]))
        own.write_text("new")
        self.ok(games.FixGame(self.app)("3949040", "back", ""))
        self.assertEqual("mine", own.read_text())
        self.fails(games.FixGame(self.app)("3949040", "back", ""), "no_file")

    def test_keeps_dlss_on_when_the_game_turns_it_off(self):
        folder, own = self.rv(), self.options_file()
        before = self.snapshot(folder)
        options = self.ok(self.apply("3949040", "optiscaler"))["launch_options"]
        off = log(("10:00:00", "Creating new xess upscaler"), ("10:00:04", "releasing feature with id 1"), ("10:20:00", "bye"))
        self.play(folder, off)
        self.assertEqual("keep", self.show("3949040")["check"]["fix"])
        options = self.ok(games.FixGame(self.app)("3949040", "keep", options))["launch_options"]
        self.assertEqual(1, options.count(KEEP))
        shown = self.ok(games.ShowGame(self.app)("3949040", options))
        self.assertEqual(("active", "waiting"), (shown["status"], shown["check"]["state"]))
        self.play(folder, off)                      # not enough: the next step is offered
        self.assertEqual("options", self.show("3949040")["check"]["fix"])
        self.assertEqual("mine", own.read_text())
        self.assertEqual("", self.ok(games.RestoreGame(self.app)("3949040", options))["launch_options"])
        self.assertEqual(before, self.snapshot(folder))
        self.assertEqual("", self.app.store.prefs("3949040")["values"].get("keep", ""))

    def test_a_menu_with_dlss_reversed(self):
        self.name = "RV There Yet?"
        folder, own = self.rv(), self.options_file()
        self.ok(self.apply("3949040", "optiscaler"))
        shown = self.show("3949040")
        self.assertIn("set DLSS to Off", shown["hint"])
        self.assertTrue(shown["known"]["reversed"])
        self.assertIn("DLSS set to Off", shown["check"]["text"])
        self.assertNotIn("keep", [s["key"] for s in shown["settings"]["optiscaler"]])
        off = log(("10:00:00", "Creating new xess upscaler"), ("10:00:04", "releasing feature with id 1"), ("10:20:00", "bye"))
        self.play(folder, off)
        check = self.show("3949040")["check"]
        self.assertEqual(("off", ""), (check["state"], check["fix"]))
        self.assertIn("Set it to Off", check["text"])
        seen = self.ok(games.WatchGame(self.app)("3949040", 0))["tools"][0]
        self.assertEqual(("dropped", "Set DLSS to Off in-game"), (seen["state"], seen["text"]))
        self.assertTrue(own.exists())

    def test_switching_keep_on_is_not_forgotten(self):
        self.rv()
        self.ok(self.apply("3949040", "optiscaler"))
        put = games.SetSetting(self.app)
        self.assertTrue(self.ok(put("3949040", "optiscaler", "keep", "on"))["apply"])
        self.assertEqual("pending", self.show("3949040")["status"])
        options = self.ok(self.apply("3949040", "optiscaler"))["launch_options"]
        self.assertIn(KEEP, options)
        self.assertEqual("active", self.show("3949040")["status"])
        self.ok(put("3949040", "optiscaler", "keep", ""))
        self.assertEqual("pending", self.show("3949040")["status"])
        self.assertNotIn(KEEP, self.ok(self.apply("3949040", "optiscaler"))["launch_options"])
        self.assertEqual("active", self.show("3949040")["status"])

    def test_keep_is_only_offered_where_it_can_work(self):
        self.rv()
        self.add_game("7", "Some Other Game", files={"Game.exe": "x", "nvngx_dlss.dll": ""})
        keys = lambda appid: [s["key"] for s in self.show(appid)["settings"]["optiscaler"]]  # noqa: E731
        self.assertIn("keep", keys("3949040"))
        self.assertNotIn("keep", keys("7"))

    def test_never_loaded_tries_the_next_name_until_none_is_left(self):
        folder = self.rv()
        options = self.ok(self.apply("3949040", "optiscaler"))["launch_options"]
        seen = []
        for _ in range(9):
            self.play(folder)
            check = self.show("3949040")["check"]
            self.assertEqual("missing", check["state"])
            seen.append(self.app.store.record("3949040")["prefs"]["proxy"])
            if not check["fix"]:
                break
            options = self.ok(games.FixGame(self.app)("3949040", "way", options))["launch_options"]
        self.assertEqual(["dxgi", "winmm", "version", "dbghelp", "wininet", "winhttp"], seen)
        self.assertIn("winhttp=n,b", options)
        self.assertNotIn("dxgi=n,b", options)
        self.assertEqual("", self.ok(games.RestoreGame(self.app)("3949040", options))["launch_options"])
        self.ok(self.apply("3949040", "optiscaler"))
        self.assertTrue((folder / WIN / "dxgi.dll").exists())

    def test_watching_a_game_that_starts(self):
        folder = self.rv()
        watch = lambda since=0: self.ok(games.WatchGame(self.app)("3949040", since))  # noqa: E731
        self.assertEqual([], watch()["tools"])
        self.ok(self.apply("3949040", "optiscaler", "mako"))
        states = lambda since=0: [(t["id"], t["state"]) for t in watch(since)["tools"]]  # noqa: E731
        self.assertEqual([("optiscaler", "off"), ("mako", "off")], states())
        path = folder / WIN / "OptiScaler.log"
        path.write_text(log(("10:00:00", "hello")))
        self.host.contexts = [{"role": "frame-generation", "phase": "active", "frame_generation_active": False}]
        self.assertEqual([("optiscaler", "ready"), ("mako", "ready")], states())
        path.write_text(log(("10:00:00", "Creating new fsr31 upscaler")))
        self.host.contexts[0].update(frame_generation_active=True, applied={"multiplier": 3})
        self.assertEqual([("optiscaler", "on"), ("mako", "on")], states())
        self.assertEqual("3x", watch()["tools"][1]["text"])
        os.utime(path, (1, 1))                      # the log of an earlier session proves nothing
        self.assertEqual(("optiscaler", "off"), states(100)[0])

    def test_notices_can_be_turned_off(self):
        shown = lambda: self.ok(tools.ListTools(self.app)())["notices"]  # noqa: E731
        self.assertTrue(shown())
        self.ok(tools.SetNotices(self.app)(False))
        self.assertFalse(shown())
        button = lambda: self.ok(tools.ListTools(self.app)())["menu_button"]  # noqa: E731
        self.assertIsNone(button(), "never chosen")
        self.ok(tools.SetMenuButton(self.app)(""))
        self.assertEqual("", button(), "chosen: none")
        self.ok(tools.SetMenuButton(self.app)("R4"))
        self.assertEqual(("R4", False), (button(), shown()), "each choice is kept on its own")
        self.fails(tools.SetMenuButton(self.app)("A"), "bad_choice")

    def test_file_name_comes_from_the_base_or_the_program(self):
        quiet = self.add_game("1", "A Quiet Place: The Road Ahead", files={"game.exe": "x", "nvngx_dlss.dll": ""})
        vulkan = self.add_game("2", "Some Vulkan Game", files={"game.exe": "", "nvngx_dlss.dll": ""})
        (vulkan / "game.exe").write_bytes(program("vulkan-1.dll", "version.dll", "winmm.dll"))
        plain = self.add_game("3", "Some Game", files={"game.exe": "", "nvngx_dlss.dll": ""})
        (plain / "game.exe").write_bytes(program("winmm.dll", "d3d12.dll"))
        for appid, folder, name in (("1", quiet, "winmm"), ("2", vulkan, "winmm"), ("3", plain, "dxgi")):
            self.ok(self.apply(appid, "optiscaler"))
            self.assertTrue((folder / (name + ".dll")).exists(), name)

    def test_argument_from_the_base(self):
        self.add_game("4", "Bright Memory: Infinite", files={"game.exe": "x", "nvngx_dlss.dll": ""})
        options = self.ok(self.apply("4", "optiscaler", options="-nointro"))["launch_options"]
        self.assertTrue(options.endswith("%command% -nointro -dx12"), options)
        self.assertEqual("-nointro", self.ok(games.RestoreGame(self.app)("4", options))["launch_options"])

    def test_reported_as_not_working(self):
        self.add_game("5", "EA SPORTS™ WRC", files={"game.exe": "x"})
        option = next(o for o in self.show("5")["options"]["upscaler"] if o["id"] == "optiscaler")
        self.assertEqual("maybe", option["level"])
        self.assertIn("Others report", option["reason"])


if __name__ == "__main__":
    unittest.main()
