"""Decky's entry point. Each method hands over to one operation in afg/operations."""
import asyncio
import json
import os
import sys
from pathlib import Path

import decky

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "py_modules"))

from afg.app import App, Paths  # noqa: E402
from afg.operations import games, others, tools  # noqa: E402
from afg.tools.mako.host import MakoHost  # noqa: E402

PLUGIN_DIR = Path(decky.DECKY_PLUGIN_DIR)


def _mako_version():
    try:
        return json.loads((PLUGIN_DIR / "upstream.json").read_text("utf-8"))["mako"]["version"]
    except (OSError, ValueError, KeyError):
        return ""


class Plugin:
    def __init__(self):
        self.loop = None
        self.mako = MakoHost(decky, _mako_version())
        self.app = App(
            Paths(Path(decky.DECKY_USER_HOME), Path(decky.DECKY_PLUGIN_SETTINGS_DIR),
                  Path(decky.DECKY_PLUGIN_RUNTIME_DIR), PLUGIN_DIR),
            self.mako, decky.logger, self._emit)
        # MAKO's own panel calls its own backend: offered here under a prefix.
        for name, method in self.mako.methods().items():
            setattr(self, name, method)

    def _emit(self, event, *args):
        if self.loop is not None:
            asyncio.run_coroutine_threadsafe(decky.emit(event, *args), self.loop)

    async def _run(self, operation, *args):
        return (await asyncio.to_thread(operation(self.app), *args)).to_dict()

    async def list_tools(self):
        return await self._run(tools.ListTools)

    async def check_updates(self, force=False):
        return await self._run(tools.CheckUpdates, force)

    async def fetch_update(self):
        return await self._run(tools.FetchUpdate)

    async def install_tool(self, tool):
        return await self._run(tools.InstallTool, tool)

    async def remove_tool(self, tool):
        return await self._run(tools.RemoveTool, tool)

    async def list_games(self):
        await self._run(games.LeaveRecomps)
        return await self._run(games.ListGames)

    async def show_game(self, appid, options=None):
        return await self._run(games.ShowGame, appid, options)

    async def apply_setup(self, appid, upscaler, framegen, options):
        return await self._run(games.ApplySetup, appid, upscaler, framegen, options)

    async def fix_game(self, appid, fix, options):
        return await self._run(games.FixGame, appid, fix, options)

    async def watch_game(self, appid, since):
        return await self._run(games.WatchGame, appid, since)

    async def set_notices(self, on):
        return await self._run(tools.SetNotices, on)

    async def set_menu_button(self, button):
        return await self._run(tools.SetMenuButton, button)

    async def watch_menu_button(self, on):
        return await self._run(tools.WatchMenuButton, on)

    async def restore_game(self, appid, options):
        return await self._run(games.RestoreGame, appid, options)

    async def set_setting(self, appid, tool, key, value):
        return await self._run(games.SetSetting, appid, tool, key, value)

    async def find_others(self, again=False):
        return await self._run(others.FindOthers, again)

    async def hide_others(self):
        return await self._run(others.HideOthers)

    async def take_over(self, appid, options):
        return await self._run(others.TakeOver, appid, options)

    async def give_back(self, appid):
        return await self._run(others.GiveBack, appid)

    async def settle(self, appid):
        return await self._run(others.Settle, appid)

    async def _main(self):
        self.loop = asyncio.get_running_loop()
        await self._run(games.Recover)
        await asyncio.to_thread(tools.clear_update, self.app.paths.runtime)
        await self._run(others.RecoverTakeOvers)
        try:
            await self.mako.start()
        except Exception:
            decky.logger.exception("MAKO could not start")

    async def _unload(self):
        self.app.buttons.watch("", lambda: None)
        await self.mako.stop()

    async def _uninstall(self):
        await self.mako.stop(uninstall=True)
