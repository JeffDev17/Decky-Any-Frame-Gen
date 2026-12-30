"""The tools in the plugin. Adding one: write its folder, then list it in `build`."""
from __future__ import annotations

from typing import Dict, List

from .base import FRAMEGEN, UPSCALER, Tool
from .helixsr import HelixSR
from .mako import Mako
from .optiscaler import OptiScaler

NONE = "none"


def build(paths, github, host) -> Dict[str, Tool]:
    data = paths.runtime / "tools"
    tools: List[Tool] = [OptiScaler(data, github), Mako(data, github, host, paths.plugins, paths.home), HelixSR(data, github)]
    return {t.id: t for t in tools}


def choices(tools: Dict[str, Tool], kind: str) -> List[str]:
    """Every value of one half of a setup. "a+b" means b running inside a."""
    out = [NONE]
    for tool in (t for t in tools.values() if t.kind == kind):
        out += ["%s+%s" % (host, tool.id) for host in tool.runs_inside if host in tools]
        if tool.standalone:
            out.append(tool.id)
    return out


def ids(choice: str) -> List[str]:
    return [] if choice in ("", NONE) else choice.split("+")
