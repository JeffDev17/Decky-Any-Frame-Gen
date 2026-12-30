"""Starts the finished package the way Decky does. Skipped until `npm run package` has made it."""
import asyncio
import json
import logging
import os
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path

STAGE = Path(__file__).resolve().parents[1] / "out/any-frame-gen"


def start():
    home, real = Path(sys.argv[2]), types.ModuleType("decky")

    async def emit(*args):
        pass
    real.__dict__.update({"DECKY_USER_HOME": str(home), "HOME": str(home), "DECKY_USER": "deck", "DECKY_PLUGIN_DIR": str(STAGE),
                          "DECKY_PLUGIN_SETTINGS_DIR": str(home / "s"), "DECKY_PLUGIN_RUNTIME_DIR": str(home / "r"),
                          "DECKY_PLUGIN_LOG_DIR": str(home / "l"), "DECKY_PLUGIN_VERSION": "0", "logger": logging.getLogger("x"), "emit": emit})
    sys.modules["decky"] = real
    sys.path[:0] = [str(STAGE), str(STAGE / "py_modules")]
    import main

    async def go():
        plugin = main.Plugin()
        await plugin._main()
        tools = (await plugin.list_tools())["data"]["tools"]
        installed = await plugin.install_tool("mako")
        after = (await plugin.list_tools())["data"]["tools"]
        profiles = await getattr(plugin, "mako__get_profiles")()
        removed = await plugin.remove_tool("mako")
        await plugin._unload()
        print("RESULT" + json.dumps([tools, installed, after, profiles["success"], removed, plugin.mako.error]))
    asyncio.run(go())


@unittest.skipUnless(STAGE.is_dir(), "no package built")
class Package(unittest.TestCase):
    def test_decky_loads_the_screen_as_a_module(self):
        # Decky picks how to load dist/index.js from "type" in package.json, and the backend from "api_version".
        package, plugin = (json.loads((STAGE / f).read_text()) for f in ("package.json", "plugin.json"))
        self.assertIn("export {", (STAGE / "dist/index.js").read_text())
        self.assertEqual("module", package.get("type"))
        self.assertGreaterEqual(plugin["api_version"], 1)
        self.assertTrue(package["version"] and plugin["name"] and plugin["author"])
        self.assertIsInstance(plugin["flags"], list)

    def test_starts_and_installs_mako(self):
        with tempfile.TemporaryDirectory() as home:
            done = subprocess.run([sys.executable, __file__, "start", home], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  env=dict(os.environ, HOME=home, PYTHONDONTWRITEBYTECODE="1"), timeout=100)
            out = done.stdout.decode()
            self.assertIn("RESULT", out, done.stderr.decode()[-3000:])
            before, installed, after, profiles, removed, error = json.loads(out.split("RESULT")[1])
            self.assertEqual("", error)
            self.assertEqual({"optiscaler": False, "mako": False, "helixsr": False}, {t["id"]: t["installed"] for t in before})
            self.assertTrue(installed["ok"], installed["message"])
            self.assertEqual("5.9.0", next(t for t in after if t["id"] == "mako")["version"])
            self.assertTrue(profiles)
            self.assertTrue(removed["ok"], removed["message"])
            self.assertFalse((Path(home) / ".local/bin/mako-run").exists())


if __name__ == "__main__":
    start() if sys.argv[1:2] == ["start"] else unittest.main()
