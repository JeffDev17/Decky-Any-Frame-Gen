import unittest
from unittest import mock

from support import UPSCALER, DeckCase
from afg.infrastructure import files, ini
from afg.operations import changes, games, tools

BOTH = "optiscaler+helixsr"


class Operations(DeckCase):
    def setUp(self):
        super().setUp()
        self.cp = self.add_game("10", "Cyber", files={
            "bin/x64/Cyber.exe": "game", "bin/x64/nvngx_dlss.dll": "dlss", "bin/x64/LibXeSS.dll": "game xess",
            "bin/x64/" + UPSCALER: "game amd", "launcher.exe": "l"})
        self.before = self.snapshot(self.cp)

    def read(self, name):
        return (self.cp / "bin/x64" / name).read_text()

    def test_apply_downloads_backs_up_and_restores_exactly(self):
        data = self.ok(self.apply("10", BOTH, "mako", "-novid"))
        self.assertEqual('WINEDLLOVERRIDES="dxgi=n,b" ~/.local/bin/mako-run %command% -novid', data["launch_options"])
        self.assertEqual("opti 0.9.4", self.read("dxgi.dll"))
        self.assertEqual("helix 3.4.1", self.read(UPSCALER))
        self.assertEqual("amd 0.9.4", self.read("amd_fidelityfx_upscaler_dx12.amd.dll"))
        self.assertEqual("xess", self.read("LibXeSS.dll"))
        self.assertFalse((self.cp / "bin/x64/libxess.dll").exists(), "a second spelling of the same file")
        text = files.read_text(self.cp / "bin/x64/OptiScaler.ini")
        self.assertEqual(("fsr31", "0", "false"), (ini.get(text, "Upscalers", "Dx12Upscaler"),
                         ini.get(text, "FSR", "UpscalerIndex"), ini.get(text, "Menu", "UseHQFont")))
        self.assertTrue(self.host.installed)
        shown = self.show("10")
        self.assertEqual(("active", {"upscaler": BOTH, "framegen": "mako"}), (shown["status"], shown["setup"]))
        self.assertIn(("progress", "helixsr", "downloading", 10, 10), self.events)

        (self.cp / "bin/x64/OptiScaler.log").write_text("made while playing")
        data = self.ok(games.RestoreGame(self.app)("10", data["launch_options"]))
        self.assertEqual("-novid", data["launch_options"])
        self.assertEqual(self.before, self.snapshot(self.cp))
        self.assertFalse((self.cp / "bin/x64/D3D12_Optiscaler").exists())
        self.assertEqual("none", self.show("10")["status"])

    def test_helix_on_its_own_and_switching(self):
        self.ok(self.apply("10", "helixsr"))
        self.assertEqual(("helix 3.4.1", "game amd"), (self.read(UPSCALER), self.read("amd_fidelityfx_upscaler_dx12.amd.dll")))
        self.ok(self.apply("10", "optiscaler"))
        self.assertEqual("amd 0.9.4", self.read(UPSCALER))
        self.assertFalse((self.cp / "bin/x64/amd_fidelityfx_upscaler_dx12.amd.dll").exists())
        self.ok(self.apply("10"))
        self.assertEqual(self.before, self.snapshot(self.cp))

    def test_mako_alone_changes_no_file(self):
        self.assertEqual("~/.local/bin/mako-run %command%", self.ok(self.apply("10", fg="mako"))["launch_options"])
        self.assertEqual(self.before, self.snapshot(self.cp))

    def test_edited_launch_options_are_noticed(self):
        options = self.ok(self.apply("10", "optiscaler", "mako"))["launch_options"]
        show = games.ShowGame(self.app)
        self.assertEqual("active", self.ok(show("10", options))["status"])
        self.assertEqual("pending", self.ok(show("10", "%command%"))["status"])
        self.assertEqual(options, self.ok(self.apply("10", "optiscaler", "mako", ""))["launch_options"])

    def test_open_game_is_left_alone(self):
        self.processes.open = {"10"}
        self.fails(self.apply("10", "optiscaler"), "running")
        self.processes.open = set()
        self.ok(self.apply("10", "optiscaler"))
        self.processes.open = {"10"}
        self.fails(games.RestoreGame(self.app)("10", ""), "running")

    def test_failure_in_the_middle_puts_the_game_back(self):
        self.ok(self.install("optiscaler"))
        real, count = files.copy_file, []

        def breaks(src, dst):
            count.append(dst)
            if len(count) == 3:
                raise OSError("disk")
            real(src, dst)
        with mock.patch.object(files, "copy_file", breaks):
            result = self.fails(self.apply("10", "optiscaler", options="-novid"), "apply_failed")
        self.assertEqual("-novid", result.data["launch_options"])
        self.assertEqual(self.before, self.snapshot(self.cp))

    def test_crash_in_the_middle_is_undone_at_the_next_start(self):
        self.ok(self.install("optiscaler"))
        real, count = files.copy_file, []

        def dies(src, dst):
            count.append(dst)
            if len(count) == 4:
                raise SystemExit
            real(src, dst)
        with mock.patch.object(files, "copy_file", dies), mock.patch.object(changes, "restore"):
            with self.assertRaises(SystemExit):
                self.apply("10", "optiscaler")
        self.assertNotEqual(self.before, self.snapshot(self.cp))
        self.assertEqual(["10"], self.ok(games.Recover(self.app)())["undone"])
        self.assertEqual(self.before, self.snapshot(self.cp))

    def test_game_update_is_noticed_and_its_newer_file_kept(self):
        self.ok(self.apply("10", "helixsr"))
        (self.cp / "bin/x64" / UPSCALER).write_text("newer from the game")
        self.assertEqual("damaged", self.show("10")["status"])
        self.ok(self.apply("10", "helixsr"))
        self.assertEqual("newer from the game", self.read("amd_fidelityfx_upscaler_dx12.amd.dll"))
        self.ok(games.RestoreGame(self.app)("10", ""))
        self.assertEqual("newer from the game", self.read(UPSCALER))
        self.assertEqual(len(self.before), len(self.snapshot(self.cp)))

    def test_missing_drive_keeps_the_record(self):
        self.ok(self.apply("10", "optiscaler"))
        record = self.app.store.record("10")
        record["folder"] = str(self.home / "sdcard/common/Cyber")
        self.app.store.save_record("10", record)
        self.fails(games.RestoreGame(self.app)("10", ""), "drive")
        self.assertIsNotNone(self.app.store.record("10"))

    def test_what_a_game_supports(self):
        def levels(appid):
            o = self.show(appid)["options"]
            return {x["id"]: x["level"] for x in o["upscaler"] + o["framegen"]}
        everything = {"none": "ok", "optiscaler": "ok", BOTH: "ok", "helixsr": "ok", "mako": "ok"}
        self.assertEqual(everything, levels("10"))
        self.add_game("20", "Native", files={"game.x86_64": "x"})
        self.assertEqual("no", levels("20")["optiscaler"])
        self.add_game("30", "Online", files={"a.exe": "x", "EasyAntiCheat/x.dll": "", UPSCALER: ""})
        self.assertEqual(("no", "no", "ok"), tuple(levels("30")[k] for k in ("optiscaler", "helixsr", "mako")))
        self.fails(self.apply("30", "optiscaler"), "not_supported")
        self.add_game("40", "Plain", files={"a.exe": "x"})
        self.assertEqual(("maybe", "no"), tuple(levels("40")[k] for k in ("optiscaler", "helixsr")))
        self.add_game("50", "Modded", files={"a.exe": "x", "OptiScaler.ini": "", "dxgi.dll": ""})
        self.assertEqual("no", levels("50")["optiscaler"])
        self.ok(self.apply("40", "optiscaler"))
        self.assertEqual("maybe", levels("40")["optiscaler"], "our own files are not the game's features")

    def test_taken_name_uses_the_next_one(self):
        folder = self.add_game("60", "ReShade", files={"a.exe": "x", "DXGI.dll": "reshade", "libxess.dll": ""})
        self.assertIn('"winmm=n,b"', self.ok(self.apply("60", "optiscaler"))["launch_options"])
        self.assertEqual("reshade", (folder / "DXGI.dll").read_text())

    def test_games_set_up_by_another_plugin(self):
        def levels(options=""):
            shown = self.ok(games.ShowGame(self.app)("10", options))["options"]
            return {o["id"]: o["level"] for kind in ("upscaler", "framegen") for o in shown[kind]}

        folder = self.cp / "bin/x64"
        free = {"none": "ok", "optiscaler": "ok", BOTH: "ok", "helixsr": "ok", "mako": "ok"}
        self.assertEqual(free, levels())
        self.assertEqual(dict(free, mako="maybe"), levels("~/.lsfg %command%"))
        self.assertEqual({"none": "ok", "optiscaler": "no", BOTH: "no", "helixsr": "no", "mako": "maybe"},
                         levels("~/fgmod/fgmod %command%"))
        self.assertFalse(self.apply("10", "helixsr", "none", "~/fgmod/fgmod %command%").ok)

        (folder / "amd_fidelityfx_upscaler_dx12.amd.dll").write_text("game amd")
        self.assertEqual(dict(free, helixsr="no", **{BOTH: "no"}), levels())
        (folder / "amd_fidelityfx_upscaler_dx12.amd.dll").unlink()
        (folder / "OptiScaler.ini").write_text("theirs")
        self.assertEqual(dict(free, optiscaler="no", helixsr="no", **{BOTH: "no"}), levels())
        before = self.snapshot(self.cp)
        for choice in ("optiscaler", BOTH, "helixsr"):
            self.assertEqual("not_supported", self.apply("10", choice).code)
        self.assertEqual(before, self.snapshot(self.cp))

    def test_our_own_files_do_not_count_as_another_plugin(self):
        for choice in ("helixsr", BOTH, "helixsr", "optiscaler", BOTH):
            self.ok(self.apply("10", choice))
            self.assertNotIn("no", [o["level"] for o in self.show("10")["options"]["upscaler"]])

    def test_newer_mako_from_its_own_plugin_is_kept(self):
        def mako():
            self.app.tools["mako"]._seen = None
            return next(t for t in self.ok(tools.ListTools(self.app)())["tools"] if t["id"] == "mako")

        self.host.installed = self.host.old = True
        for engine, update in (("5.8.0", True), ("5.9.0", True), ("5.10.0", False)):
            self.host.engine = engine
            self.assertEqual((engine, update), (mako()["version"], mako()["update"]))
        self.assertIn("5.10.0 is already installed", mako()["notice"])

    def test_settings(self):
        def value(key):
            return next(s["value"] for s in self.show("10")["settings"]["optiscaler"] if s["key"] == key)
        put = games.SetSetting(self.app)
        self.ok(put("10", "optiscaler", "fps", "true"))             # chosen before the tool is in the game
        self.assertEqual("true", value("fps"))
        self.ok(self.apply("10", BOTH))
        path = self.cp / "bin/x64/OptiScaler.ini"
        self.assertEqual("true", ini.get(files.read_text(path), "Menu", "ShowFps"))
        self.ok(put("10", "optiscaler", "output", "fsr22"))
        self.assertEqual("fsr22", ini.get(files.read_text(path), "Upscalers", "Dx12Upscaler"))
        files.write_text(path, ini.put(files.read_text(path), "Log", "LogToFile", "true"))   # the in-game menu
        self.assertEqual("true", value("log"))
        self.github.versions["optiscaler/OptiScaler"] = "0.9.5"
        self.assertEqual(["Cyber"], self.ok(self.install("optiscaler"))["updated"])
        self.assertEqual(("fsr22", "true", "true"), (ini.get(files.read_text(path), "Upscalers", "Dx12Upscaler"),
                                                     value("fps"), value("log")))
        self.ok(self.apply("10", "optiscaler"))
        self.ok(self.apply("10", BOTH))                             # HelixSR needs its own output again
        self.assertNotIn("output", [s["key"] for s in self.show("10")["settings"]["optiscaler"]])
        self.assertEqual("fsr31", ini.get(files.read_text(path), "Upscalers", "Dx12Upscaler"))
        self.ok(put("10", "optiscaler", "fps", "auto"))
        self.assertEqual("auto", value("fps"))
        self.fails(put("10", "optiscaler", "fps", "x"), "bad_choice")

        self.assertTrue(self.ok(put("10", "optiscaler", "proxy", "version"))["apply"])
        self.assertEqual("pending", self.show("10")["status"])
        options = self.ok(self.apply("10", BOTH, options='WINEDLLOVERRIDES="dxgi=n,b" %command%'))["launch_options"]
        self.assertEqual('WINEDLLOVERRIDES="version=n,b" %command%', options)
        self.assertFalse((self.cp / "bin/x64/dxgi.dll").exists())
        self.assertEqual("active", self.show("10")["status"])

    def test_fsr_31_and_fsr_4_are_two_choices(self):
        def value():
            return next(s["value"] for s in self.show("10")["settings"]["optiscaler"] if s["key"] == "output")

        def written():
            text = files.read_text(path)
            return tuple(ini.get(text, *name) for name in (("Upscalers", "Dx12Upscaler"), ("FSR", "Fsr4ForceEnableInt8"),
                                                           ("FSR", "UpscalerIndex")))
        put, path = games.SetSetting(self.app), self.cp / "bin/x64/OptiScaler.ini"
        self.ok(put("10", "optiscaler", "output", "fsr4"))          # chosen before the tool is in the game
        self.assertEqual("fsr4", value())
        self.ok(self.apply("10", "optiscaler"))
        self.assertEqual(("fsr31", "true", "auto"), written())
        files.write_text(path, ini.put(files.read_text(path), "FSR", "UpscalerIndex", "1"))     # the in-game menu
        self.assertEqual("fsr31", value())
        self.ok(put("10", "optiscaler", "output", "fsr31"))
        self.assertEqual((("fsr31", "auto", "auto"), "fsr31"), (written(), value()))
        self.ok(put("10", "optiscaler", "output", "auto"))
        self.assertEqual((("auto", "auto", "auto"), "auto"), (written(), value()))
        # From before the split: FSR with "FSR 4 on this GPU" switched on.
        for section, key, to in (("Upscalers", "Dx12Upscaler", "fsr31"), ("FSR", "Fsr4ForceEnableInt8", "true")):
            files.write_text(path, ini.put(files.read_text(path), section, key, to))
        self.assertEqual("fsr4", value())
        self.ok(self.apply("10", BOTH))
        self.ok(self.apply("10", "optiscaler"))
        self.assertEqual("auto", ini.get(files.read_text(path), "FSR", "UpscalerIndex"))

    def test_updates(self):
        def tool(tool_id):
            return next(t for t in self.ok(tools.ListTools(self.app)())["tools"] if t["id"] == tool_id)
        options = self.ok(self.apply("10", "optiscaler", "mako"))["launch_options"]
        self.assertEqual(("0.9.4", False, [{"appid": "10", "name": "Cyber", "keep": "steam"}]),
                         tuple(tool("optiscaler")[k] for k in ("version", "update", "games")))
        self.github.versions["optiscaler/OptiScaler"] = "0.10.0"
        self.ok(tools.CheckUpdates(self.app)(True))
        self.assertTrue(tool("optiscaler")["update"])
        self.assertFalse(self.ok(tools.CheckUpdates(self.app)())["checked"], "asked again too soon")
        self.processes.open = {"10"}
        self.assertEqual(["Cyber"], self.ok(self.install("optiscaler"))["waiting"])
        self.assertEqual("outdated", self.show("10")["status"])
        self.processes.open = set()
        self.assertEqual(["Cyber"], self.ok(self.install("optiscaler"))["updated"])
        self.assertEqual(("opti 0.10.0", "active"), (self.read("dxgi.dll"), self.show("10")["status"]))
        self.assertEqual("", self.ok(games.RestoreGame(self.app)("10", options))["launch_options"])
        self.assertEqual(self.before, self.snapshot(self.cp))

        self.github.versions["eugeniosegala/MAKO"] = "5.10.0"
        self.ok(tools.CheckUpdates(self.app)(True))
        self.assertIn("5.10.0", tool("mako")["notice"])
        self.github.offline = True
        self.fails(tools.CheckUpdates(self.app)(True), "offline")

    def test_bad_downloads_keep_what_was_there(self):
        self.ok(self.install("optiscaler"))
        self.github.versions["optiscaler/OptiScaler"] = "0.9.5"
        self.github.broken = True
        self.fails(self.install("optiscaler"), "bad_package")
        self.assertEqual("0.9.4", self.app.tools["optiscaler"].status().version)
        self.github.offline = True
        self.fails(self.apply("10", BOTH), "offline")
        self.assertEqual(self.before, self.snapshot(self.cp))

    def test_removing_a_tool(self):
        self.ok(self.apply("10", "optiscaler", "mako"))
        self.fails(tools.RemoveTool(self.app)("optiscaler"), "in_use")
        self.host.installed = False                                  # removed from MAKO's own panel
        self.app.tools["mako"]._seen = None
        self.assertEqual("missing", self.show("10")["status"])
        self.ok(games.RestoreGame(self.app)("10", ""))
        self.ok(tools.RemoveTool(self.app)("optiscaler"))
        self.assertFalse(self.app.tools["optiscaler"].status().installed)

    def test_one_change_at_a_time(self):
        with self.app.lock:
            self.fails(self.apply("10", "optiscaler"), "busy")
        self.ok(self.apply("10", "optiscaler"))

    def test_list_games(self):
        self.add_game("70", "Proton 9.0")
        self.processes.open = {"10"}
        data = self.ok(games.ListGames(self.app)())
        self.assertEqual((["Cyber"], ["10"]), ([g["name"] for g in data["games"]], data["running"]))


if __name__ == "__main__":
    unittest.main()
