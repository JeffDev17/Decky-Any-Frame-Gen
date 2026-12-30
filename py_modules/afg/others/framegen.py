"""Decky Framegen, and Multi-Frame Gen, which patches games the same way.

https://github.com/xXJSONDeruloXx/Decky-Framegen, https://github.com/MWGIH/DeckyMultiFrameGen
Both keep the game's own files as `<name>.b` and leave a record named FRAMEGEN_PATCH.
"""
from __future__ import annotations

import os
from typing import Any, Dict, List

from ..infrastructure import files
from .base import Other, Spot, Undo

RECORD = "FRAMEGEN_PATCH"
UPSCALER = "amd_fidelityfx_upscaler_dx12.dll"
PROXIES = ("dxgi.dll", "winmm.dll", "dbghelp.dll", "version.dll", "wininet.dll", "winhttp.dll", "OptiScaler.asi")
XESS = ("libxess.dll", "libxess_dx11.dll", "libxess_fg.dll", "libxell.dll")
AMD = ("amd_fidelityfx_dx12.dll", "amd_fidelityfx_framegeneration_dx12.dll", "amd_fidelityfx_vk.dll", UPSCALER,
       "amdxcffx64.dll", "amdxc64.dll")
OWN = ("OptiScaler.dll", "OptiScaler.ini", "OptiScaler.log", "fakenvapi.dll", "fakenvapi.ini", "fakenvapi.log",
       "dlssg_to_fsr3_amd_is_better.dll", "dlssg_to_fsr3.ini", "dlssg_to_fsr3.log", "fgmod-uninstaller.sh", RECORD,
       "D3D12_Optiscaler", "HelixSR-OptiScaler")
KEPT = PROXIES + AMD + XESS + ("d3dcompiler_47.dll", "nvngx.dll", "_nvngx.dll", "nvngx-wrapper.dll", "dlss-enabler.dll",
                               "dlss-enabler-upscaler.dll", "OptiScaler.dll", "nvapi64.dll", "fakenvapi.dll",
                               "dlssg_to_fsr3_amd_is_better.dll", "dlssg_to_fsr3_amd_is_better-3.0.dll")
ASI_LOADER = "0fe291f24e3a15ea942fab8756e1fa89b4a8860ace1db604cfbfad5401a51e05"     # Multi-Frame Gen's dinput8.dll


class Framegen(Other):
    name = "Decky Framegen"
    gives = "optiscaler"

    def claims(self, spot: Spot) -> bool:
        return spot.has(RECORD) or (spot.has("OptiScaler.ini") and spot.has("fakenvapi.ini") and
                                    any(n.endswith(".dll.b") for n in spot.names))

    def _record(self, spot: Spot) -> Dict[str, Any]:
        data = files.read_json(spot.folder / RECORD, {})
        return data if isinstance(data, dict) else {}

    def title(self, spot: Spot) -> str:
        return "Multi-Frame Gen" if "file_stamps" in self._record(spot) else self.name

    def choice(self, spot: Spot) -> str:
        return "optiscaler+helixsr" if spot.has("HelixSR-OptiScaler") else self.gives

    def undo(self, spot: Spot) -> Undo:
        record = self._record(spot)
        stamps, used = record.get("file_stamps"), record.get("dll_name") or ""
        base = "dinput8" if used == "OptiScaler.asi" else (used or "dxgi.dll")[:-4]
        out = Undo(dlls=[base], managed="WINEDLLOVERRIDES=%s=n,b SteamDeck=0 %%command%%" % base if used else "",
                   before=str(record.get("original_launch_options") or ""))
        out.takes += spot.there(*OWN)
        # The other loader names may belong to a mod: only OptiScaler's own copy leaves.
        mods = [n for n in spot.there(*PROXIES) if n != used and not spot.contains(n, b"OptiScaler")]
        out.takes += [n for n in spot.there(*PROXIES) if n not in mods]
        for name in spot.there(*AMD, *XESS):
            if stamps and name in stamps and self._stamp(spot, name) != stamps[name]:
                mods.append(name)                   # Steam brought a newer file: that one is the game's now
            elif name + ".b" in spot.names or name in AMD or stamps:
                out.takes.append(name)
            else:
                out.verify = True                   # copied over the game's own without keeping it, so it stays
        for name in KEPT:
            kept = name + ".b"
            if kept not in spot.names:
                continue
            if name in mods:
                if name not in PROXIES:
                    out.takes.append(kept)          # older than what the game has now
                continue
            if name in spot.names and name not in out.takes:
                out.takes.append(name)
            out.puts_back.append((kept, name))
        out.takes += self._plugins(spot)
        if used == "OptiScaler.asi" and spot.has("dinput8.dll") and \
                files.sha256(spot.folder / "dinput8.dll") == ASI_LOADER:
            out.takes.append("dinput8.dll")
        return out

    @staticmethod
    def _stamp(spot: Spot, name: str) -> List[int]:
        st = os.stat(spot.folder / name)
        return [st.st_size, st.st_mtime_ns]

    @staticmethod
    def _plugins(spot: Spot) -> List[str]:
        """Its one plugin; the folder may hold mods of the game too."""
        folder = spot.folder / "plugins"
        if not folder.is_dir():
            return []
        return ["plugins/" + n for n in sorted(os.listdir(folder)) if n.lower().startswith("optipatcher")]
