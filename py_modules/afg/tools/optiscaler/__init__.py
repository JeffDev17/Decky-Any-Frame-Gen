"""OptiScaler: replaces a game's upscaler. https://github.com/optiscaler/OptiScaler"""
from __future__ import annotations

from typing import Optional

from ..base import (MAYBE, NO, DownloadedTool, FileChange, GameContext, Plan, Setting, Support,
                    anticheat_or_native)

ON_OFF = [("auto", "Off"), ("true", "On")]
PROXIES = ("dxgi", "winmm", "version", "dbghelp", "wininet", "winhttp")
INI = "OptiScaler.ini"
NOT_NEEDED = (".sh", ".bat", ".txt")


class OptiScaler(DownloadedTool):
    id = "optiscaler"
    name = "OptiScaler"
    about = "Swaps the game's upscaler for FSR or XeSS"
    combines = "Works with MAKO and HelixSR"
    repo = "optiscaler/OptiScaler"
    asset = r"optiscaler.*\.7z"
    required = ("OptiScaler.dll", INI)
    size_mb = 55
    settings = (
        Setting("output", "Output", "What draws the final picture.",
                [("auto", "XeSS"), ("fsr31", "FSR 3.1 / 4"), ("fsr22", "FSR 2.2")], "auto",
                ("Upscalers", "Dx12Upscaler")),
        Setting("int8", "FSR 4 on this GPU", "Asks FSR for its lighter FSR 4 model. Needs the FSR output.",
                ON_OFF, "auto", ("FSR", "Fsr4ForceEnableInt8")),
        Setting("sharp", "Sharpness", "Replaces the game's own sharpening.",
                [("auto", "Game's own"), ("true", "Custom")], "auto", ("Sharpness", "OverrideSharpness"), "Picture"),
        Setting("sharpness", "Sharpness level", "Used when Sharpness is Custom.",
                [("0.0", "None"), ("auto", "Low"), ("0.5", "Medium"), ("0.8", "High")], "auto",
                ("Sharpness", "Sharpness"), "Picture"),
        Setting("fps", "FPS overlay", "OptiScaler's own counter, to check that it is running.",
                ON_OFF, "auto", ("Menu", "ShowFps"), "Picture"),
        Setting("proxy", "Load as", "If the game doesn't start, try the next one.",
                [("", "Automatic")] + [(p, p) for p in PROXIES], "", None, "Loading"),
        Setting("log", "Log file", "Writes OptiScaler.log next to the game. For finding problems.",
                ON_OFF, "auto", ("Log", "LogToFile"), "Loading"),
    )

    def pick(self, name: str) -> Optional[str]:
        # Newer packages may wrap everything in one folder; licences are kept with the files.
        return None if name.lower().endswith((".sh", ".bat")) else name

    def supports(self, ctx: GameContext) -> Support:
        blocked = anticheat_or_native(ctx)
        if blocked:
            return blocked
        if ctx.has_foreign(INI):
            return Support(NO, "OptiScaler was already added by something else. Remove it there first")
        if not self._proxy(ctx):
            return Support(NO, "Every file name OptiScaler can load as is taken")
        if not ctx.contents.features:
            return Support(MAYBE, "No DLSS, FSR 3.1 or XeSS found. It may do nothing here")
        return Support()

    @staticmethod
    def _proxy(ctx: GameContext) -> str:
        chosen = ctx.prefs.get("proxy", "")
        order = (chosen,) if chosen in PROXIES else PROXIES
        return next((p for p in order if not ctx.has_foreign(p + ".dll")), "")

    def contribute(self, plan: Plan, ctx: GameContext) -> None:
        proxy = self._proxy(ctx)
        for source in sorted(p for p in self.files_dir.rglob("*") if p.is_file()):
            rel = source.relative_to(self.files_dir).as_posix()
            if rel == "afg-package.json" or rel.lower().endswith(NOT_NEEDED) or rel.lower().startswith("licenses/"):
                continue
            plan.files.append(FileChange(source, ctx.path(proxy + ".dll" if rel == "OptiScaler.dll" else rel)))
        plan.ini_file = ctx.path(INI)
        plan.ini.append(("Menu", "UseHQFont", "false"))     # its large font can break the menu under Proton
        plan.needs.dlls.append(proxy)
        plan.leftovers += [ctx.path(n) for n in ("OptiScaler.log", "fakenvapi.log", "dlssg_to_fsr3.log")]
        plan.prefs["proxy"] = proxy
        plan.hint = "In the game, choose DLSS, or FSR if there is no DLSS"
