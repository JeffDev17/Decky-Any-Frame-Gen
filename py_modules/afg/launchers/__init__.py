"""Where games come from besides Steam's store. Adding one: write its class, then list it in `build`."""
from __future__ import annotations

from pathlib import Path
from typing import List

from .base import Launcher
from .emudeck import EmuDeck
from .other import Other
from .recomp import Recomp
from .stores import Heroic, Lutris


def build(home: Path) -> List[Launcher]:
    """In order: a shortcut goes to the first one that knows it, and `Other` takes the rest."""
    return [kind(home) for kind in (EmuDeck, Recomp, Heroic, Lutris, Other)]
