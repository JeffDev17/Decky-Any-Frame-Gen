"""What OptiScaler wrote in its log: did it start, and did the game hand its picture over?"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

_LINE = re.compile(r"^\[(\d\d):(\d\d):(\d\d)[.\d]*\] \[\w\] (.*)$")
_MADE = re.compile(r"Creating new (?!modded)(\S+) (?:upscaler|feature)")
_GONE = re.compile(r"releasing feature with id")
_PART = 4_000_000       # read this much from the start and the end: a long session must not slow the screen
SHORT = 60              # seconds of use that still count as "the game turned it off again"


@dataclass
class Session:
    upscaler: str = ""          # what drew the picture last
    on: bool = False            # still in use at the end of the log
    used: int = 0               # seconds it was in use
    after: int = 0              # seconds the game went on after it was turned off
    patched: bool = False       # OptiPatcher found its place in the game


def read(path: Path) -> Optional[Session]:
    try:
        with open(path, "rb") as f:
            data = f.read(_PART)
            rest = f.seek(0, 2) - len(data)
            if rest > 0:
                f.seek(-min(rest, _PART), 2)
                data += b"\n" + f.read()
    except OSError:
        return None
    return parse(data.decode("utf-8", "replace"))


def parse(text: str) -> Session:
    out, since, now, off = Session(), 0, 0, 0
    for line in text.splitlines():
        found = _LINE.match(line)
        if not found:
            continue
        clock = int(found.group(1)) * 3600 + int(found.group(2)) * 60 + int(found.group(3))
        now += (clock - now) % 86400                # played past midnight
        words = found.group(4)
        made = _MADE.search(words)
        if made:
            if not out.on:
                since = now
            out.on, out.upscaler = True, made.group(1)
        elif _GONE.search(words) and out.on:
            out.on, off = False, now
            out.used += now - since
        elif "Game patching is successful" in words:
            out.patched = True
    if out.on:
        out.used += now - since
    elif out.upscaler:
        out.after = now - off
    return out
