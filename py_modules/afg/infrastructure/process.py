"""Child processes and running games."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Dict, List, Set


def clean_env() -> Dict[str, str]:
    """Decky's own bundled libraries break system programs, so they must not see them."""
    env = dict(os.environ)
    env.pop("LD_LIBRARY_PATH", None)
    env.pop("LD_PRELOAD", None)
    return env


def run(args: List[str], timeout: int = 120) -> "subprocess.CompletedProcess[bytes]":
    return subprocess.run(args, env=clean_env(), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          stdin=subprocess.DEVNULL, timeout=timeout)


class Processes:
    """Finds the Steam games that are open, from the app id Steam puts in their environment."""

    def __init__(self, proc: Path = Path("/proc")):
        self.proc = proc

    def running_apps(self) -> Set[str]:
        found: Set[str] = set()
        try:
            entries = os.listdir(self.proc)
        except OSError:
            return found
        for pid in entries:
            if not pid.isdigit():
                continue
            try:
                data = (self.proc / pid / "environ").read_bytes()
            except OSError:
                continue
            for item in data.split(b"\0"):
                name, _, raw = item.partition(b"=")
                value = raw.decode("ascii", "replace")
                if name not in (b"SteamAppId", b"SteamGameId") or not value.isdigit():
                    continue
                number = int(value)
                if name == b"SteamGameId":          # a shortcut has its id in the upper half
                    number = number >> 32 if number >> 63 else 0
                if number:
                    found.add(str(number))
        return found

    def commands(self, appid: str) -> List[str]:
        """How the programs of an open Steam game were started. Only Windows programs: the rest is Steam's own."""
        found = []
        for path in sorted(self.proc.glob("[0-9]*/cmdline")):
            try:
                if ("SteamAppId=%s" % appid).encode() not in (path.parent / "environ").read_bytes().split(b"\0"):
                    continue
                words = [w.decode("utf-8", "replace") for w in path.read_bytes().split(b"\0") if w]
            except OSError:
                continue
            if words and ".exe" in words[0].lower():
                found.append(" | ".join(words))
        return found

    def is_open(self, program: str) -> bool:
        """Whether a program is running, by the start of its name (Linux keeps 15 letters)."""
        for path in self.proc.glob("[0-9]*/comm"):
            try:
                if path.read_text("utf-8", "replace").strip().lower().startswith(program):
                    return True
            except OSError:
                continue
        return False
