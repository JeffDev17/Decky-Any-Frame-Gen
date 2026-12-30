"""Runs MAKO's own Decky backend, unedited, inside this plugin.

MAKO imports `decky`; it gets a proxy whose events carry the prefix `mako__`, matching the shim its
frontend is built with (src/shims/mako-api.ts). Its public methods are offered as `mako__<name>`.
"""
from __future__ import annotations

import asyncio
import importlib
import inspect
import sys
import types
from typing import Any, Callable, Dict, Optional

PREFIX = "mako__"


class _Decky(types.ModuleType):
    def __init__(self, real: Any, version: str):
        super().__init__("decky")
        self.__dict__["_real"] = real
        self.__dict__["DECKY_PLUGIN_VERSION"] = version

    def __getattr__(self, name: str) -> Any:
        return getattr(self.__dict__["_real"], name)

    async def emit(self, event: str, *args: Any) -> None:
        await self.__dict__["_real"].emit(PREFIX + event, *args)


class MakoHost:
    def __init__(self, decky: Any, version: str = ""):
        self.plugin: Any = None
        self.error = ""
        self.loop: Optional[asyncio.AbstractEventLoop] = None
        saved = sys.modules.get("decky")
        sys.modules["decky"] = _Decky(decky, version)
        try:
            self.plugin = importlib.import_module("mako_plugin").Plugin()
        except Exception as error:      # a broken MAKO must not take the other tools down
            self.error = str(error) or type(error).__name__
            decky.logger.exception("MAKO could not be loaded")
        finally:
            if saved is not None:
                sys.modules["decky"] = saved
            else:
                sys.modules.pop("decky", None)

    async def start(self) -> None:
        self.loop = asyncio.get_running_loop()
        if self.plugin is not None:
            await self.plugin._main()

    async def stop(self, uninstall: bool = False) -> None:
        if self.plugin is not None:
            await (self.plugin._uninstall() if uninstall else self.plugin._unload())

    def call(self, method: str, *args: Any, timeout: float = 60) -> Dict[str, Any]:
        """Calls MAKO from one of our worker threads; its code always runs on Decky's own loop."""
        if self.plugin is None or self.loop is None:
            return {"success": False, "error": self.error or "MAKO is still starting"}
        return asyncio.run_coroutine_threadsafe(getattr(self.plugin, method)(*args), self.loop).result(timeout)

    def methods(self) -> Dict[str, Callable[..., Any]]:
        if self.plugin is None:
            return {}
        return {PREFIX + name: fn for name, fn in inspect.getmembers(self.plugin, inspect.iscoroutinefunction)
                if not name.startswith("_")}
