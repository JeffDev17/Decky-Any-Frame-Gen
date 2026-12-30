import unittest

import support  # noqa: F401
from afg.infrastructure.launch_options import Needs, add, other_tools, remove

MAKO = "~/.local/bin/mako-run"


class LaunchOptions(unittest.TestCase):
    def test_what_is_added_comes_out_again(self):
        both = Needs(["dxgi"], MAKO)
        for original in ("", "-novid -w 1280", "%command%", "gamemoderun %command% -x", "PROTON_LOG=1 %command%",
                         'WINEDLLOVERRIDES="d3d9=n,b" %command%', "WINEDLLOVERRIDES=d3d9=n,b mangohud %command% --a 'b c'",
                         "~/other/mako-run %command%"):
            for needs in (both, Needs(["dxgi"]), Needs([], MAKO), Needs()):
                with self.subTest(original=original, needs=needs):
                    options, added = add(original, needs)
                    back = remove(options, added)
                    self.assertEqual(original.replace('"', ""), back.replace('"', ""))
                    self.assertEqual(options, add(back, needs)[0])

    def test_result(self):
        self.assertEqual('WINEDLLOVERRIDES="dxgi=n,b" ~/.local/bin/mako-run %command% -novid',
                         add("-novid", Needs(["dxgi"], MAKO))[0])
        self.assertEqual('WINEDLLOVERRIDES="d3d9=n,b;dxgi=n,b" %command%',
                         add("WINEDLLOVERRIDES=d3d9=n,b %command%", Needs(["dxgi"]))[0])

    def test_things_the_person_already_had_stay_theirs(self):
        mine = 'WINEDLLOVERRIDES="dxgi=n,b" ~/.local/bin/mako-run %command%'
        options, added = add(mine, Needs(["dxgi"], MAKO))
        self.assertEqual(mine, options)
        self.assertEqual(mine, remove(options, added))

    def test_edits_made_after_us_are_kept(self):
        options, added = add("", Needs(["dxgi"], MAKO))
        self.assertEqual("mangohud %command% -dx12", remove("mangohud " + options + " -dx12", added))

    def test_other_plugins_launchers(self):
        for options, names in (("~/.lsfg %command%", ["LSFG-VK"]), ("/home/deck/lsfg %command%", ["LSFG-VK"]),
                               ("A=1 ~/fgmod/fgmod %command%", ["Decky Framegen"]),
                               ("~/fgmod/fgmod-uninstaller.sh %command%", []), ("%command% ~/.lsfg", []),
                               (MAKO + " %command%", []), ("-lsfg", []), ("", [])):
            with self.subTest(options=options):
                self.assertEqual(names, other_tools(options))


if __name__ == "__main__":
    unittest.main()
