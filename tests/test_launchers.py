import hashlib
import json
import tempfile
import unittest
import zipfile
import zlib
from pathlib import Path

from support import DeckCase, FakeGitHub
from afg.infrastructure import shortcuts
from afg.infrastructure.github import GitHub, Release, precedence
from afg.infrastructure.process import Processes
from afg.operations import games, others, tools

DOLPHIN = "#!/usr/bin/env bash\nlauncherInit\nflatpak run org.DolphinEmu.dolphin-emu \"${@}\"\n"
ZELDA, MARIO, PCSX = "3000000001", "3000000002", "3000000003"
WAKER = 'vblank_mode=0 %command% -b -e "/roms/Wind Waker.iso"'


class Launchers(DeckCase):
    def setUp(self):
        super().setUp()
        self.wrapper = str(self.home / ".local/bin/mako-run")
        self.host.flatpaks = {"org.DolphinEmu.dolphin-emu": False}

    def rows(self):
        return {g["name"]: g for g in self.ok(games.ListGames(self.app)())["games"]}

    def sources(self):
        return {s["id"]: s for s in self.ok(games.ListGames(self.app)())["sources"]}

    def restore(self, appid, options=""):
        return games.RestoreGame(self.app)(appid, options)

    def emulated(self):
        script = self.add_script("dolphin-emu.sh", DOLPHIN)
        self.add_shortcuts((ZELDA, "Wind Waker", script, WAKER), (MARIO, "Sunshine", script, '-b -e "/roms/Sun.iso"'),
                           (PCSX, "Ico", self.add_script("pcsx2-qt.sh", 'exe=("flatpak" "run" "$flatpakApp")'), '"/r/Ico.iso"'))

    def test_every_game_goes_to_its_launcher(self):
        self.add_game("10", "Cyber", files={"a.exe": ""})
        self.emulated()
        dolphin = str(self.home / "Emulation/tools/launchers/dolphin-emu.sh")
        self.add_shortcuts(
            (ZELDA, "Wind Waker", '"%s"' % dolphin, WAKER), ("3000000004", "Hades", '"/usr/bin/flatpak"', "run com.heroicgameslauncher.hgl --no-gui heroic://launch/x"),
            ("3000000005", "Witcher", "lutris", "lutris:rungame/witcher"), ("3000000006", "Celeste", '"/home/deck/Games/Celeste"', ""),
            ("3000000007", "Chrono", "/usr/bin/flatpak", "run net.retrodeck.retrodeck -e snes"),
            ("3000000008", "RecompLauncher", "/home/deck/Applications/RecompLauncher.AppImage", "--bigpicture"))
        rows = self.rows()
        self.assertEqual({"Cyber": "steam", "Wind Waker": "emudeck", "Hades": "heroic", "Witcher": "lutris", "Celeste": "other",
                          "Chrono": "other", "RecompLauncher": "recomp"}, {n: g["source"] for n, g in rows.items()})
        self.assertEqual(("Dolphin", "RetroDECK"), (rows["Wind Waker"]["detail"], rows["Chrono"]["detail"]))
        self.assertEqual("no", self.show("3000000004")["options"]["framegen"][1]["level"])
        self.assertIn("Settings > Advanced > Wrapper", self.show("3000000004")["options"]["framegen"][1]["reason"])
        self.assertTrue(all(o["level"] == "no" for o in self.show(ZELDA)["options"]["upscaler"][1:]))
        self.assertEqual({}, {g["appid"] for g in self.ok(others.FindOthers(self.app)(True))["games"]} or {})

    def test_emulator_game_gets_mako_and_goes_back(self):
        self.emulated()
        first = self.ok(self.apply(ZELDA, fg="mako", options=WAKER))["launch_options"]
        self.assertEqual('vblank_mode=0 %s %%command%% -b -e "/roms/Wind Waker.iso"' % self.wrapper, first)
        self.assertEqual({"25.08"}, self.host.extensions)
        self.assertTrue(self.host.flatpaks["org.DolphinEmu.dolphin-emu"])
        second = self.ok(self.apply(MARIO, fg="mako", options='-b -e "/roms/Sun.iso"'))["launch_options"]
        self.assertEqual(self.wrapper + ' %command% -b -e "/roms/Sun.iso"', second)
        self.assertEqual("active", self.rows()["Wind Waker"]["status"])
        self.assertEqual(WAKER, self.ok(self.restore(ZELDA, first))["launch_options"])
        self.assertTrue(self.host.flatpaks["org.DolphinEmu.dolphin-emu"], "Sunshine still needs it")
        self.assertEqual('-b -e "/roms/Sun.iso"', self.ok(self.apply(MARIO, options=second))["launch_options"])
        self.assertFalse(self.host.flatpaks["org.DolphinEmu.dolphin-emu"])

    def test_what_the_person_prepared_stays(self):
        self.emulated()
        self.host.flatpaks["org.DolphinEmu.dolphin-emu"] = True
        options = self.ok(self.apply(ZELDA, fg="mako", options=WAKER))["launch_options"]
        self.ok(self.restore(ZELDA, options))
        self.assertTrue(self.host.flatpaks["org.DolphinEmu.dolphin-emu"])

    def test_nothing_changes_when_the_emulator_is_missing(self):
        self.emulated()
        self.host.flatpaks = {}
        self.fails(self.apply(ZELDA, fg="mako", options=WAKER), "no_app")
        self.assertEqual({}, self.app.store.records())

    def test_appimage_wins_over_the_flatpak_fallback(self):
        self.emulated()
        self.assertEqual("net.pcsx2.PCSX2", self.app.library.game(PCSX).flatpak)
        (self.home / "Applications").mkdir()
        (self.home / "Applications/pcsx2-Qt.AppImage").write_text("")
        self.assertEqual("", self.app.library.game(PCSX).flatpak)

    def test_options_a_shell_would_change_are_left_alone(self):
        self.emulated()
        self.fails(self.apply(MARIO, fg="mako", options='"/roms/Ca$h.iso"'), "options")
        self.ok(self.apply(MARIO, fg="mako", options='%command% "/roms/Ca$h.iso"'))

    def test_open_shortcut_is_locked(self):
        self.emulated()
        self.processes.open = {ZELDA}
        self.fails(self.apply(ZELDA, fg="mako", options=WAKER), "running")

    def test_shortcut_that_already_starts_mako(self):
        self.add_shortcuts((ZELDA, "Old way", '"/home/deck/.local/bin/mako-run" "/usr/bin/flatpak"', "run org.x.Y"))
        self.assertEqual("no", self.show(ZELDA)["options"]["framegen"][1]["level"])
        script = self.add_script("dolphin-emu.sh", DOLPHIN)
        self.add_shortcuts((ZELDA, "By hand", script, ""))
        by_hand = "/home/deck/.local/bin/mako-run %command%"
        self.assertEqual(by_hand, self.ok(self.apply(ZELDA, fg="mako", options=by_hand))["launch_options"])

    def test_recomp_launcher_gets_mako_for_all_its_games(self):
        library = self.add_recomps(zelda64="--fullscreen")
        before = library.read_text()
        script = self.home / ".local/share/com.recomplauncher.app/steam-launch/zelda64.sh"
        script.parent.mkdir()
        script.write_text("#!/bin/sh\nexec '/x/RecompLauncher.AppImage' --play 'zelda64' \"$@\"\n")
        self.add_shortcuts((MARIO, "RecompLauncher", '"/home/deck/RecompLauncher.AppImage"', "--bigpicture"),
                           (ZELDA, "Zelda 64", '"%s"' % script, ""), (PCSX, "Sandboxed", "flatpak", "run com.recomplauncher.RecompLauncher"))
        rows = self.rows()
        self.assertEqual({"RecompLauncher": "All its games", "Zelda 64": "Recomp", "Sandboxed": "All its games"},
                         {n: r["detail"] for n, r in rows.items()})
        self.assertEqual({"recomp"}, {r["source"] for r in rows.values()})
        self.assertIn("Every game you open from it", self.show(MARIO)["notes"][0])
        with_mako = self.ok(self.apply(MARIO, fg="mako", options="--bigpicture"))["launch_options"]
        self.assertEqual(self.wrapper + " %command% --bigpicture", with_mako)
        self.assertEqual("--bigpicture", self.ok(self.restore(MARIO, with_mako))["launch_options"])
        self.assertEqual("no", self.show(PCSX)["options"]["framegen"][1]["level"])
        self.assertEqual(before, library.read_text())

    def old_recomp(self, key, launch):
        """What versions up to 0.1.11 kept for one game inside RecompLauncher."""
        appid = str(10 ** 10 + zlib.crc32(key.encode()))
        self.app.store.save_record(appid, {"name": key, "keep": "own", "setup": {"upscaler": "none", "framegen": "mako"}, "tools": ["mako"],
                                           "launch": launch, "versions": {}, "prefs": {}, "folder": str(self.home), "files": [], "state": "applied"})
        return appid

    def test_single_recomps_set_up_before_are_put_back(self):
        library = self.add_recomps(zelda64="--fullscreen", mario="", sonic="gamemoderun %command%")
        before = json.loads(library.read_text())
        changed = json.loads(library.read_text())
        changed["installed"]["zelda64"]["args"] = self.wrapper + " %command% --fullscreen"
        changed["installed"]["mario"]["args"] = self.wrapper + " %command%"
        library.write_text(json.dumps(changed))
        ours = {"wrapper": self.wrapper, "command": True}
        self.old_recomp("zelda64", ours)
        mario = self.old_recomp("mario", ours)
        self.old_recomp("gone", ours)
        self.processes.programs = {"recomplauncher"}
        self.fails(games.LeaveRecomps(self.app)(), "running")
        self.fails(self.restore(mario), "running")
        self.assertEqual(changed, json.loads(library.read_text()))
        self.assertIn("Close it once", self.sources()["recomp"]["text"])
        self.processes.programs = set()
        self.ok(self.restore(mario))
        self.ok(games.LeaveRecomps(self.app)())
        self.assertEqual(before, json.loads(library.read_text()))
        self.assertEqual({}, self.app.store.records())
        self.assertIn("Add RecompLauncher itself to Steam", self.sources()["recomp"]["text"])

    def test_signs_for_launchers_without_games(self):
        for folder in (".config/EmuDeck", ".config/heroic", ".local/share/com.recomplauncher.app"):
            (self.home / folder).mkdir(parents=True)
        found = self.sources()
        self.assertEqual({"steam", "emudeck", "heroic", "recomp"}, set(found))
        self.assertIn("Steam ROM Manager", found["emudeck"]["text"])

    def test_broken_shortcuts_file(self):
        self.emulated()
        path = self.steam / "userdata/42/config/shortcuts.vdf"
        path.write_bytes(path.read_bytes()[:60])
        self.assertIsInstance(shortcuts.read(self.home), list)
        path.write_bytes(b"\x05nonsense")
        self.assertEqual([], shortcuts.read(self.home))

    def test_running_shortcuts_are_seen(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = Path(tmp)
            (proc / "7").mkdir()
            (proc / "7/environ").write_bytes(b"SteamAppId=0\0SteamGameId=%d\0" % ((int(ZELDA) << 32) | 0x02000000))
            (proc / "7/comm").write_text("RecompLauncher_\n")
            self.assertEqual({ZELDA}, Processes(proc).running_apps())
            self.assertTrue(Processes(proc).is_open("recomplauncher"))
            (proc / "7/environ").write_bytes(b"SteamAppId=620\0SteamGameId=620\0")
            self.assertEqual({"620"}, Processes(proc).running_apps())


class SelfUpdate(DeckCase):
    REPO = "JeffDev17/Decky-Any-Frame-Gen"

    def publish(self, version, **changes):
        path = self.home / "new.zip"
        contents = {"plugin.json": '{"name": "Any Frame Gen"}', "package.json": '{"type": "module"}', "main.py": "", "dist/index.js": ""}
        contents.update(changes)
        with zipfile.ZipFile(path, "w") as z:
            for name, text in contents.items():
                if text is not None:
                    z.writestr("any-frame-gen/" + name, text)
        data = path.read_bytes()

        class Hub(FakeGitHub):
            early = None

            def latest(hub, repo, asset, early=False):
                if repo != self.REPO:
                    return super().latest(repo, asset)
                Hub.early = early
                return Release(version, "https://github.com/x/any-frame-gen.zip", len(data), hashlib.sha256(data).hexdigest())

            def download(hub, release, target, progress=None):
                target.write_bytes(data)
        self.app.github = Hub()
        tools.CheckUpdates(self.app)(True)
        return Hub

    def plugin(self):
        return self.ok(tools.ListTools(self.app)())["plugin"]

    def test_new_version_is_fetched_and_checked(self):
        self.app.version = "0.1.0-beta.4"
        self.assertFalse(self.publish("0.1.0-beta.4") and self.plugin()["update"])
        self.fails(tools.FetchUpdate(self.app)(), "no_release")
        self.assertTrue(self.publish("0.1.0-beta.5").early)
        self.assertTrue(self.plugin()["update"])
        got = self.ok(tools.FetchUpdate(self.app)())
        path = Path(got["file"][7:])
        self.assertEqual(got["sha256"], hashlib.sha256(path.read_bytes()).hexdigest())
        tools.clear_update(self.app.paths.runtime)
        self.assertFalse(path.exists())

    def test_finished_versions_do_not_hear_about_tests(self):
        self.app.version = "0.1.0"
        self.assertFalse(self.publish("0.2.0").early)

    def test_a_package_that_would_not_open_is_refused(self):
        self.app.version = "0.1.0"
        for change in ({"package.json": "{}"}, {"main.py": None}, {"plugin.json": '{"name": "Other"}'}, {"../../x": ""}):
            with self.subTest(change=change):
                self.publish("0.2.0", **change)
                self.fails(tools.FetchUpdate(self.app)(), "bad_package")

    def test_order_of_versions(self):
        order = ["0.1.0-beta.1", "0.1.0-beta.9", "0.1.0-beta.10", "0.1.0", "0.1.1-beta.1", "0.1.1", "0.2.0"]
        self.assertEqual(order, sorted(reversed(order), key=precedence))

    def test_reading_releases(self):
        def item(tag, early, name="any-frame-gen-v1.zip"):
            return {"tag_name": tag, "prerelease": early, "html_url": "u", "assets": [
                {"name": name, "browser_download_url": "https://github.com/x", "size": 5, "digest": "sha256:AB"}]}
        hub = GitHub()
        hub.fetch_json = lambda url: [item("v0.1.0-beta.2", True), item("v0.1.0-beta.10", True), item("v0.0.9", False), item("v9", True, "source.zip")]
        self.assertEqual("0.1.0-beta.10", hub.latest("r", tools.PLUGIN_FILE, True).version)
        self.assertEqual(("0.0.9", "ab"), (hub.latest("r", tools.PLUGIN_FILE).version, hub.latest("r", tools.PLUGIN_FILE).sha256))


if __name__ == "__main__":
    unittest.main()
