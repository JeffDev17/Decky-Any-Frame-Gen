"""HelixSR: its own FSR 4 upscaler ("HLX FSR 4"). https://github.com/lonewolf0622/HelixSR

Freeware that may not be repackaged, so it is only ever downloaded from its author's releases.
"""
from __future__ import annotations

import re
from typing import Optional

from ...result import AfgError
from ..base import (NO, DownloadedTool, FileChange, GameContext, Plan, Support, added_elsewhere,
                    anticheat_or_native)

DLL = "amd_fidelityfx_upscaler_dx12.dll"
AMD = "amd_fidelityfx_upscaler_dx12.amd.dll"     # HelixSR falls back to AMD's own file under this name


class HelixSR(DownloadedTool):
    id = "helixsr"
    name = "HelixSR"
    about = "FSR 4 upscaling on GPUs that don't have it"
    combines = "Runs inside OptiScaler, or on its own"
    repo = "lonewolf0622/HelixSR"
    asset = r"helixsr-\d[\w.\-]*\.zip"
    required = (DLL,)
    size_mb = 295
    runs_inside = ("optiscaler",)

    def pick(self, name: str) -> Optional[str]:
        found = re.match(r"^(?:[^/]+/)?(HLX-FSR4/%s|LICENSE|THIRD_PARTY_NOTICES\.md)$" % re.escape(DLL), name)
        return found.group(1).split("/")[-1] if found else None

    def supports(self, ctx: GameContext) -> Support:
        blocked = anticheat_or_native(ctx) or added_elsewhere(ctx, "OptiScaler", "HelixSR")
        if blocked:
            return blocked
        if "optiscaler" not in ctx.tools and not ctx.contents.fsr_files:
            return Support(NO, "Needs a game with FSR 3.1. Use it inside OptiScaler instead")
        return Support()

    def contribute(self, plan: Plan, ctx: GameContext) -> None:
        ours = self.files_dir / DLL
        if "optiscaler" in ctx.tools:
            dll = ctx.path(DLL)
            amd = next((f for f in plan.files if f.target == dll), None)
            if amd is None:
                raise AfgError("bad_package", "This OptiScaler version has no FSR file for HelixSR to take over.")
            amd.target = ctx.path(AMD)
            plan.files.append(FileChange(ours, dll))
            plan.ini += [("Upscalers", "Dx12Upscaler", "fsr31"), ("FSR", "UpscalerIndex", "0")]
        else:
            for dll in ctx.contents.fsr_files:
                base = dll[:-len(DLL)]
                plan.files.append(FileChange(ctx.game.folder / dll, base + AMD))
                plan.files.append(FileChange(ours, dll))
                plan.leftovers += [base + "HLX_FSR.log", base + "HLX_FSR_skip.txt"]
            plan.hint = "In the game, choose AMD FSR"
