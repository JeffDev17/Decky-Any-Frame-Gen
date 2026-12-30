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
                if item.startswith(b"SteamAppId="):
                    value = item[11:].decode("ascii", "replace")
                    if value.isdigit() and value != "0":
                        found.add(value)
        return found
