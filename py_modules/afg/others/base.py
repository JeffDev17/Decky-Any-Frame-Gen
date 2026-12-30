"""The contract for recognising what another plugin, or a person, put into a game, and how to take it out again.

A new one is a subclass listed in others/__init__.py. It only describes the moves; operations/others.py makes them.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Tuple

from ..result import AfgError


@dataclass
class Undo:
    """Everything here is relative to the folder it was found in."""
    takes: List[str] = field(default_factory=list)                  # files and folders that leave
    puts_back: List[Tuple[str, str]] = field(default_factory=list)  # (kept original, its real name)
    dlls: List[str] = field(default_factory=list)                   # overrides it added to the launch options
    managed: str = ""                                               # launch options it wrote itself...
    before: str = ""                                                # ...and what was there before
    verify: bool = False                                            # some originals may be lost


class Spot:
    """One folder of a game, read once."""

    def __init__(self, folder: Path):
        self.folder = folder
        self.names = set()
        try:
            self.names = set(os.listdir(folder))
        except OSError:
            pass

    def has(self, *names: str) -> bool:
        return any(n in self.names for n in names)

    def there(self, *names: str) -> List[str]:
        return [n for n in names if n in self.names]

    def contains(self, name: str, *marks: bytes) -> bool:
        try:
            data = (self.folder / name).read_bytes()
        except OSError:
            return False
        return any(m in data for m in marks)


class Other:
    name = ""                   # shown to the person
    gives = "none"              # the upscaler choice that stands in for it

    def claims(self, spot: Spot) -> bool:
        raise NotImplementedError

    def title(self, spot: Spot) -> str:
        return self.name

    def choice(self, spot: Spot) -> str:
        return self.gives

    def undo(self, spot: Spot) -> Undo:
        raise NotImplementedError


def unclear(what: str) -> AfgError:
    return AfgError("unclear", "%s Remove it where it was added, then use Verify integrity of game files in Steam." % what)


HELIX_MARKS = (b"HLX FSR 4 (", b"HLXFSR4D", b"HelixSR ")


def first(items: List[Other], spot: Spot) -> Optional[Other]:
    return next((o for o in items if o.claims(spot)), None)
