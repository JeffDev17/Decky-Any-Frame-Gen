"""HelixSR put into a game by its own installer (used by Multi-Frame Gen and HelixSR Desktop) or by hand.

https://github.com/lonewolf0622/HelixSR
"""
from __future__ import annotations

import os
from typing import List

from ..infrastructure import files
from .base import HELIX_MARKS, Other, Spot, Undo, unclear

LIST, BACKUP, REMOVER = "HelixSR-Scaler.files", "HelixSR-Scaler-backup", "HelixSR-Scaler-remove.sh"
RECORD, ORIGINAL = "helixsr-install.json", ".original.dll"
UPSCALER, BY_HAND = "amd_fidelityfx_upscaler_dx12.dll", "amd_fidelityfx_upscaler_dx12.amd.dll"
NETWORK = ("helixsr_weights.bin", "helixsr_kernels.pak")
MADE = ("OptiScaler.log", "HelixSR-fsrfg/helixsr.log", "HelixSR-fsrfg/helixsr.ini", "HelixSR-fsrfg/k/helixsr.log",
        "HelixSR-fsrfg/amd_fidelityfx_upscaler_dx12.amd.dll", "HelixSR-fsrfg/helixsr-fg/nvexec.log",
        "HelixSR-fsrfg/helixsr-fg.off", "HelixSR/k/helixsr.log", "HelixSR/helixsr_upscaler.dll", "HelixSR/helixsr.log",
        "HelixSR/helixsr.ini", "HelixSR/helixsr-fg/nvexec.log", "HelixSR/helixsr-fg.off")


class HelixScaler(Other):
    """OptiScaler with HelixSR. It lists every file it placed and keeps the game's in a folder."""
    name = "HelixSR Scaler"
    gives = "optiscaler+helixsr"

    def claims(self, spot: Spot) -> bool:
        return spot.has(LIST)

    def undo(self, spot: Spot) -> Undo:
        loader, listed = "dxgi.dll", []
        for line in files.read_text(spot.folder / LIST).splitlines():
            line = line.strip()
            if line.startswith("name="):
                loader = line[5:].strip()
            elif line and not line.startswith("#"):
                listed.append(line.replace("\\", "/"))
        out = Undo(dlls=[loader[:-4]])
        for name in dict.fromkeys(listed + list(MADE) + [LIST, REMOVER]):
            if os.path.lexists(files.child(spot.folder, name)):
                out.takes.append(name)
        for current, _, names in os.walk(spot.folder / BACKUP):
            for n in sorted(names):
                kept = os.path.relpath(os.path.join(current, n), spot.folder)
                target = os.path.relpath(kept, BACKUP)
                if target not in out.takes and os.path.lexists(spot.folder / target):
                    out.takes.append(target)
                out.puts_back.append((kept, target))
        return out


class HelixDropIn(Other):
    """HelixSR in place of the game's FSR file, which it keeps as `<name>.original.dll`."""
    name = "HelixSR"
    gives = "helixsr"

    def claims(self, spot: Spot) -> bool:
        return spot.has(RECORD) or bool(self._kept(spot))

    @staticmethod
    def _kept(spot: Spot) -> List[str]:
        return sorted(n for n in spot.names if n.startswith("amd_fidelityfx") and n.endswith(ORIGINAL))

    def undo(self, spot: Spot) -> Undo:
        out = Undo(takes=spot.there(RECORD, "helixsr.log", *NETWORK))
        listed = files.read_json(spot.folder / RECORD, {})
        if isinstance(listed, dict) and listed.get("ini_made"):
            out.takes += spot.there("helixsr.ini")
        kept = self._kept(spot)
        for name in kept:
            target = name[:-len(ORIGINAL)] + ".dll"
            if target in spot.names and not spot.contains(target, *HELIX_MARKS):
                out.takes.append(name)              # a game update brought its own file back
                continue
            out.takes += spot.there(target)
            out.puts_back.append((name, target))
        if UPSCALER in spot.names and UPSCALER[:-4] + ORIGINAL not in kept and spot.contains(UPSCALER, *HELIX_MARKS):
            raise unclear("HelixSR replaced a file of this game without keeping the original.")
        return out


class HelixByHand(Other):
    """Copied in as HelixSR's guide says: the game's file renamed to `.amd.dll`."""
    name = "HelixSR"
    gives = "helixsr"

    def claims(self, spot: Spot) -> bool:
        return spot.has(BY_HAND) and not spot.has("OptiScaler.ini")

    def undo(self, spot: Spot) -> Undo:
        if not spot.contains(UPSCALER, *HELIX_MARKS):
            raise unclear("It is not clear which file is this game's own.")
        return Undo(takes=[UPSCALER] + spot.there("HLX_FSR.log", "HLX_FSR_skip.txt"), puts_back=[(BY_HAND, UPSCALER)])
