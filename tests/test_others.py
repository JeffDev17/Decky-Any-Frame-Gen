"""Taking games over from other plugins, with pretend files laid out the way those plugins leave them."""
import json
import os
import shutil
import unittest
from unittest import mock

from support import UPSCALER, DeckCase
from afg.infrastructure import launch_options
from afg.operations import games, others

ORIGINAL = UPSCALER[:-4] + ".original.dll"


class Others(DeckCase):
    def setUp(self):
        super().setUp()
        self.game = self.add_game("10", "Cyber", files={
            "bin/x64/Cyber.exe": "game", "bin/x64/nvngx_dlss.dll": "dlss", "bin/x64/version.dll": "a mod",
            "bin/x64/" + UPSCALER: "game amd", "bin/x64/plugins/mod.asi": "a mod's plugin"})
        self.dir = self.game / "bin/x64"
        self.before = self.snapshot(self.game)

    def framegen(self, multi=False):
        """The files and the record Decky Framegen leaves."""
        os.replace(self.dir / UPSCALER, self.dir / (UPSCALER + ".b"))
        for name, text in {"dxgi.dll": "an OptiScaler build", "OptiScaler.ini": "x", "fakenvapi.ini": "x", UPSCALER: "their amd",
                           "amd_fidelityfx_dx12.dll": "their amd", "plugins/OptiPatcher_rolling.asi": "x",
                           "D3D12_Optiscaler/D3D12Core.dll": "x"}.items():
            (self.dir / name).parent.mkdir(exist_ok=True)
            (self.dir / name).write_text(text)
        record = {"dll_name": "dxgi.dll", "original_launch_options": "-novid"}
        if multi:
            stat = (self.dir / UPSCALER).stat()
            record["file_stamps"] = {UPSCALER: [stat.st_size, stat.st_mtime_ns]}
        (self.dir / "FRAMEGEN_PATCH").write_text(json.dumps(record))
        return "WINEDLLOVERRIDES=dxgi=n,b SteamDeck=0 %command%"

    def take(self, options=""):
        return others.TakeOver(self.app)("10", options)

    def other(self, options=""):
        return self.ok(games.ShowGame(self.app)("10", options))["other"]

    def test_framegen_leaves_and_the_original_comes_back(self):
        self.assertFalse(self.other()["found"])
        options = self.framegen()
        theirs = self.snapshot(self.game)
        self.assertEqual({"found": True, "who": "Decky Framegen", "can": True}, self.other(options))
        data = self.ok(self.take(options))
        self.assertEqual(("-novid", {"upscaler": "optiscaler", "framegen": "none"}, False),
                         (data["launch_options"], data["setup"], data["verify"]))
        self.assertFalse(self.other()["found"])
        self.ok(others.GiveBack(self.app)("10"))
        self.assertEqual(theirs, self.snapshot(self.game))

        self.ok(self.take(options))
        self.ok(self.apply("10", "optiscaler", "none", "-novid"))
        self.ok(others.Settle(self.app)("10"))
        self.ok(self.apply("10"))
        self.assertEqual(self.before, self.snapshot(self.game))
        self.assertFalse((self.dir / "D3D12_Optiscaler").exists())
        self.assertEqual([], list(self.app.paths.settings.glob("taking-over/*")))

    def test_a_game_update_after_the_other_plugin_wins(self):
        self.framegen(multi=True)
        (self.dir / UPSCALER).write_text("newer game amd")
        self.assertEqual("Multi-Frame Gen", self.other()["who"])
        self.ok(self.take())
        self.ok(others.Settle(self.app)("10"))
        self.assertEqual(dict(self.before, **{"bin/x64/" + UPSCALER: b"newer game amd"}), self.snapshot(self.game))

    def test_a_file_whose_original_was_not_kept_stays_and_is_reported(self):
        self.framegen()
        (self.dir / "libxess.dll").write_text("whose is it")
        self.assertTrue(self.ok(self.take())["verify"])
        self.assertEqual("whose is it", (self.dir / "libxess.dll").read_text())

    def test_only_the_launcher(self):
        data = self.ok(self.take("MANGOHUD=1 ~/fgmod/fgmod ~/.local/bin/mako-run %command% -x"))
        self.assertEqual(("MANGOHUD=1 %command% -x", {"upscaler": "optiscaler", "framegen": "mako"}),
                         (data["launch_options"], data["setup"]))

    def test_helix_drop_in(self):
        shutil.move(self.dir / UPSCALER, self.dir / ORIGINAL)
        (self.dir / UPSCALER).write_text("HLX FSR 4 (4.1.2)")
        (self.dir / "helixsr-install.json").write_text("{}")
        self.assertEqual("no", {o["id"]: o["level"] for o in self.show("10")["options"]["upscaler"]}["helixsr"])
        self.assertEqual("helixsr", self.ok(self.take())["setup"]["upscaler"])
        self.ok(others.Settle(self.app)("10"))
        self.assertEqual(self.before, self.snapshot(self.game))

    def test_helix_copied_in_by_hand(self):
        shutil.move(self.dir / UPSCALER, self.dir / "amd_fidelityfx_upscaler_dx12.amd.dll")
        (self.dir / UPSCALER).write_text("who knows")
        self.fails(self.take(), "unclear")
        (self.dir / UPSCALER).write_text("HLX FSR 4 (4.1.2)")
        self.ok(self.take())
        self.ok(others.Settle(self.app)("10"))
        self.assertEqual(self.before, self.snapshot(self.game))

    def test_helix_scaler_with_its_backup(self):
        (self.dir / "HelixSR-Scaler-backup").mkdir()
        os.replace(self.dir / UPSCALER, self.dir / "HelixSR-Scaler-backup" / UPSCALER)
        for name in ("dxgi.dll", "OptiScaler.ini", UPSCALER, "OptiScaler/x/a.dll", "HelixSR/helixsr.dll", "HelixSR/helixsr.log"):
            (self.dir / name).parent.mkdir(parents=True, exist_ok=True)
            (self.dir / name).write_text("theirs")
        (self.dir / "HelixSR-Scaler.files").write_text(
            "# version=1\nname=dxgi.dll\ndxgi.dll\nOptiScaler.ini\n%s\nOptiScaler/x/a.dll\nHelixSR/helixsr.dll\n" % UPSCALER)
        theirs = self.snapshot(self.game)
        self.assertEqual("HelixSR Scaler", self.other()["who"])
        data = self.ok(self.take('WINEDLLOVERRIDES="dxgi=n,b" %command%'))
        self.assertEqual(("", "optiscaler+helixsr"), (data["launch_options"], data["setup"]["upscaler"]))
        self.ok(others.GiveBack(self.app)("10"))
        self.assertEqual(theirs, self.snapshot(self.game))
        self.ok(self.take())
        self.ok(others.Settle(self.app)("10"))
        self.assertEqual(self.before, self.snapshot(self.game))
        self.assertFalse((self.dir / "OptiScaler").exists() or (self.dir / "HelixSR").exists())

    def test_scaler_list_cannot_reach_outside(self):
        (self.dir / "HelixSR-Scaler.files").write_text("name=dxgi.dll\n../../../../../precious\n")
        self.assertFalse(self.take().ok)
        self.assertTrue((self.dir / "HelixSR-Scaler.files").exists())

    def test_by_hand_is_not_guessed(self):
        (self.dir / "OptiScaler.ini").write_text("x")
        self.assertEqual({"found": True, "who": "", "can": False}, self.other())
        before = self.snapshot(self.game)
        self.assertIn("Verify integrity", self.fails(self.take(), "unclear").message)
        self.assertEqual(before, self.snapshot(self.game))

    def test_refusals(self):
        self.fails(self.take(), "nothing")
        self.framegen()
        self.processes.open = {"10"}
        self.fails(self.take(), "running")

    def test_a_failed_move_puts_everything_back(self):
        self.framegen()
        theirs, real = self.snapshot(self.game), os.replace
        moves = len(others.TakeOver._plan(self.game, ["bin/x64"])[0])
        for at in range(1, moves + 1):
            count = [0]

            def fails_once(a, b):
                count[0] += 1
                if count[0] == at:
                    raise OSError("disk trouble")
                real(a, b)
            with self.subTest(at=at), mock.patch("afg.operations.others.os.replace", fails_once):
                self.assertFalse(self.take().ok)
            self.assertEqual(theirs, self.snapshot(self.game))

    def test_cut_off_after_the_moves_goes_back_at_the_next_start(self):
        self.framegen()
        theirs = self.snapshot(self.game)
        self.ok(self.take())
        self.ok(others.RecoverTakeOvers(self.app)())
        self.assertEqual(theirs, self.snapshot(self.game))

    def test_found_games_and_plugins(self):
        self.framegen()
        self.add_game("20", "Plain", files={"a.exe": "x"})
        for folder, name in (("fg", "Decky-Framegen"), ("mako", "MAKO - Frame Generation"), ("css", "CSS Loader")):
            (self.app.paths.plugins / folder).mkdir(parents=True)
            (self.app.paths.plugins / folder / "plugin.json").write_text(json.dumps({"name": name}))
        find = others.FindOthers(self.app)
        data = self.ok(find())
        self.assertEqual([{"appid": "10", "name": "Cyber", "who": "Decky Framegen"}], data["games"])
        self.assertEqual([("Decky-Framegen", ["Cyber"]), ("MAKO - Frame Generation", [])],
                         sorted((p["id"], p["games"]) for p in data["plugins"]))
        self.ok(others.HideOthers(self.app)())
        self.ok(self.take())
        self.ok(others.Settle(self.app)("10"))
        data = self.ok(find())
        self.assertEqual(([], True), (data["games"], data["hidden"]))

    def test_launch_options(self):
        managed = "WINEDLLOVERRIDES=dxgi=n,b SteamDeck=0 %command%"
        take = launch_options.take_out
        self.assertEqual("-novid", take(managed, ["dxgi"], managed, "-novid"))
        self.assertEqual("", take(managed, ["dxgi"], managed, ""))
        self.assertEqual("MANGOHUD=1 %command% -x", take("MANGOHUD=1 " + managed + " -x", ["dxgi"], managed, "-novid"))
        self.assertEqual('WINEDLLOVERRIDES="winmm=n,b" SteamDeck=1 %command%',
                         take('WINEDLLOVERRIDES="winmm=n,b;dxgi=n,b" SteamDeck=1 %command%', ["dxgi"]))
        self.assertEqual("SteamDeck=0 %command%", take("SteamDeck=0 %command%", ["dxgi"]))
        self.assertEqual("-novid", take("-novid", ["dxgi"]))


if __name__ == "__main__":
    unittest.main()
