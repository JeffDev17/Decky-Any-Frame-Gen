"""Other plugins that set up the same games. To recognise one more, add its class to KNOWN."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

from ..infrastructure import files
from .base import Other, Spot, Undo, first, unclear
from .framegen import Framegen
from .helixsr import HelixByHand, HelixDropIn, HelixScaler

KNOWN: List[Other] = [Framegen(), HelixScaler(), HelixDropIn(), HelixByHand()]

# Decky plugins that change the same games or files: name in Decky -> (shown name, what it leaves in games)
PLUGINS = {
    "Decky-Framegen": ("Decky Framegen", ("Decky Framegen",)),
    "Decky MultiFrameGen": ("Multi-Frame Gen", ("Multi-Frame Gen", "HelixSR", "HelixSR Scaler")),
    "MAKO - Frame Generation": ("MAKO", ()),
}


def installed_plugins(plugins_dir: Path) -> List[Dict[str, Any]]:
    names = {str(files.read_json(p, {}).get("name", "")) for p in plugins_dir.glob("*/plugin.json")}
    return [{"id": n, "name": shown, "leaves": list(leaves)} for n, (shown, leaves) in PLUGINS.items() if n in names]


def who(folder: Path, places: List[str]) -> str:
    """Who set the game up, or "" when it can't be told."""
    names = []
    for place in places:
        spot = Spot(folder / place)
        found = first(KNOWN, spot)
        if found is None:
            return ""
        names.append(found.title(spot))
    return " and ".join(dict.fromkeys(names))
