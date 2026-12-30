"""Wires the backend together once, so operations and tools get what they need handed to them."""
from __future__ import annotations

import logging
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict

from . import tools
from .infrastructure import files
from .infrastructure.github import GitHub
from .infrastructure.process import Processes
from .infrastructure.share import Share
from .known import KnownGames
from .library import Library
from .store import Store


@dataclass
class Paths:
    home: Path
    settings: Path
    runtime: Path
    plugin: Path

    @property
    def plugins(self) -> Path:
        return self.plugin.parent


class App:
    def __init__(self, paths: Paths, host: Any, logger: logging.Logger, emit: Callable[..., None],
                 github: Any = None, processes: Any = None):
        self.paths = paths
        self.logger = logger
        self.emit = emit
        self.github = github or GitHub()
        self.library = Library(paths.home)
        self.known = KnownGames()
        self.processes = processes or Processes()
        self.store = Store(paths.settings)
        self.tools: Dict[str, tools.Tool] = tools.build(paths, self.github, host)
        self.lock = threading.Lock()
        self.share = Share()
        self.seen_options: Dict[str, Dict[str, Any]] = {}     # for reports: see operations/report.py
        self.version = files.read_json(paths.plugin / "package.json", {}).get("version", "")
