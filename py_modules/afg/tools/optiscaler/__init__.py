"""OptiScaler: replaces a game's upscaler. https://github.com/optiscaler/OptiScaler"""
from __future__ import annotations

import logging
import shutil
from typing import List, Optional

from ...infrastructure import files, pe
from ...infrastructure.github import Release
from ...result import AfgError
from ..base import (MAYBE, NO, DownloadedTool, FileChange, GameContext, Plan, Report, Setting, Support,
                    added_elsewhere, anticheat_or_native)

ON_OFF = [("auto", "Off"), ("true", "On")]
PROXIES = ("dxgi", "winmm", "version", "dbghelp", "wininet", "winhttp")
INI = "OptiScaler.ini"
NOT_NEEDED = (".sh", ".bat", ".txt")
LOG = "OptiScaler.log"
# Typed into the game's console as it starts. That outranks what an Unreal game's own menu sets later: NVIDIA's plugin
# switches DLSS with a lower rank, and quality presets rank lower still.
KEEP = '-ExecCmds="r.NGX.DLSS.Enable 1,r.TemporalAA.Upscaler 1,r.AntiAliasingMethod 4"'
# AMD's file offers FSR 4 only to newer GPUs than the Deck's, unless its int8 model is forced. Whatever it offers first
# is what runs (index "auto"), so on the Deck that switch alone tells FSR 3.1 and FSR 4 apart.
OUTPUTS = {choice: [("Upscalers", "Dx12Upscaler", upscaler), ("FSR", "Fsr4ForceEnableInt8", int8), ("FSR", "UpscalerIndex", "auto")]
           for choice, upscaler, int8 in (("fsr31", "fsr31", "auto"), ("fsr4", "fsr31", "true"),
                                          ("auto", "auto", "auto"), ("fsr22", "fsr22", "auto"))}
PATCHER, PATCHER_REPO = "OptiPatcher.asi", "optiscaler/OptiPatcher"
logger = logging.getLogger("afg")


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
        Setting("output", "Output", "What draws the final picture. FSR 3.1 runs lighter on the Deck, FSR 4 looks better.",
                [("auto", "XeSS"), ("fsr31", "FSR 3.1"), ("fsr4", "FSR 4"), ("fsr22", "FSR 2.2")], "auto",
                ("Upscalers", "Dx12Upscaler"), writes=OUTPUTS),
        Setting("keep", "Keep DLSS on", "For when this game turns DLSS off after you change its graphics options.",
                [("", "Off"), ("on", "On")]),
        Setting("sharp", "Sharpness", "Replaces the game's own sharpening.",
                [("auto", "Game's own"), ("true", "Custom")], "auto", ("Sharpness", "OverrideSharpness"), "Picture"),
        Setting("sharpness", "Sharpness level", "Used when Sharpness is Custom.",
                [("0.0", "None"), ("auto", "Low"), ("0.5", "Medium"), ("0.8", "High")], "auto",
                ("Sharpness", "Sharpness"), "Picture"),
        Setting("fps", "FPS overlay", "OptiScaler's own counter, in the top left corner. In an open game it changes at once.",
                ON_OFF, "auto", ("Menu", "ShowFps"), "Picture"),
        Setting("proxy", "Load as", "Automatic picks what this game loads. Change it only if you know which one it needs.",
                [("", "Automatic")] + [(p, p) for p in PROXIES], "", None, "Loading"),
        Setting("log", "Log file", "Lets this plugin tell whether it worked after you play.",
                ON_OFF, "true", ("Log", "LogToFile"), "Loading"),
    )

    def pick(self, name: str) -> Optional[str]:
        # Newer packages may wrap everything in one folder; licences are kept with the files.
        return None if name.lower().endswith((".sh", ".bat")) else name

    def supports(self, ctx: GameContext) -> Support:
        blocked = anticheat_or_native(ctx) or added_elsewhere(ctx, "OptiScaler")
        if blocked:
            return blocked
        if not self._proxy(ctx):
            return Support(NO, "Every file name OptiScaler can load as is taken")
        if ctx.known.fails:
            return Support(MAYBE, "Others report that it doesn't work in this game")
        if not ctx.contents.features and not ctx.known.listed and not ctx.known.patch:
            return Support(MAYBE, "No DLSS, FSR 3.1 or XeSS found. It may do nothing here")
        return Support()

    @staticmethod
    def ways(ctx: GameContext) -> List[str]:
        """The names OptiScaler can load as here, best first, without those that already failed."""
        chosen = ctx.prefs.get("proxy", "")
        if chosen in PROXIES:
            order = [chosen]
        else:
            asked = pe.imports(ctx.program) if ctx.program else []
            draws = any(d in asked for d in ("dxgi.dll", "d3d11.dll", "d3d12.dll"))
            first = [p for p in PROXIES if p + ".dll" in asked]
            order = [ctx.loaded_as, ctx.known.load_as, "dxgi" if draws or not first else "", *first, *PROXIES]
        failed = ctx.prefs.get("tried", "").split(",")
        free = [p for p in dict.fromkeys(order) if p in PROXIES and not ctx.has_foreign(p + ".dll")]
        return [p for p in free if p not in failed or p == chosen]

    def offers(self, setting: Setting, ctx: GameContext) -> bool:
        if setting.key == "output":
            return "helixsr" not in ctx.tools       # HelixSR draws the picture then
        return setting.key != "keep" or self.can_keep(ctx)

    @staticmethod
    def can_keep(ctx: GameContext) -> bool:
        return ctx.contents.engine == "Unreal Engine" and not ctx.known.reversed and "DLSS" in (ctx.known.inputs or ["DLSS"])

    def _proxy(self, ctx: GameContext) -> str:
        return next(iter(self.ways(ctx)), "")

    @property
    def _patcher(self):
        return self.root / "patcher" / PATCHER

    def prepare(self, ctx: GameContext, report: Report) -> None:
        """Fetches OptiPatcher for the games it has a fix for. Without internet the game goes on without it."""
        if not ctx.known.patch:
            return
        known = files.read_json(self._patcher.with_name("release.json"), None)
        try:
            latest = self.github.latest(PATCHER_REPO, r"optipatcher\S*\.asi").to_dict()
            if self._patcher.is_file() and latest == known:
                return
            report("downloading", 0, 0)
            self.github.download(Release(**latest), self._patcher)
            files.write_json(self._patcher.with_name("release.json"), latest)
        except AfgError as error:
            logger.warning("OptiPatcher: %s", error.message)

    def patched(self) -> str:
        """The OptiPatcher version at hand, "" when there is none."""
        info = files.read_json(self._patcher.with_name("release.json"), {})
        return info.get("version", "") if self._patcher.is_file() else ""

    def remove(self) -> None:
        super().remove()
        shutil.rmtree(self._patcher.parent, ignore_errors=True)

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
        plan.leftovers += [ctx.path(n) for n in (LOG, "fakenvapi.log", "dlssg_to_fsr3.log")]
        # Its short log is how the plugin knows afterwards whether it worked.
        plan.ini += [("Log", "LogToFile", "true"), ("Log", "LogLevel", "2")]
        plan.needs.args += [ctx.known.args] if ctx.known.args else []
        plan.prefs["proxy"] = proxy
        if ctx.prefs.get("keep") and self.can_keep(ctx):
            plan.needs.args.append(KEEP)
        plan.prefs["keep"] = ctx.prefs.get("keep", "")
        plan.prefs["patcher"] = self.patched() if ctx.known.patch else ""
        if plan.prefs["patcher"]:
            plan.files.append(FileChange(self._patcher, ctx.path("plugins/" + PATCHER)))
            plan.ini.append(("Plugins", "LoadAsiPlugins", "true"))
        plan.hint = "In the game, set DLSS to Off" if ctx.known.reversed else \
            "In the game, turn on %s" % ctx.known.inputs[0] if ctx.known.inputs else \
            "In the game, choose DLSS, or FSR if there is no DLSS"
