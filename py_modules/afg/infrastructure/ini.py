"""Edits single keys of an ini file and leaves comments, order and line endings alone."""
from __future__ import annotations

import re
from typing import Dict, Optional

_SECTION = re.compile(r"^\s*\[(.+?)\]\s*$")
_ENTRY = re.compile(r"^(\s*)([^;#=\s][^=]*?)(\s*=\s*)(.*?)(\s*)$")


def get(text: str, section: str, key: str) -> Optional[str]:
    current = None
    for line in text.splitlines():
        header = _SECTION.match(line)
        if header:
            current = header.group(1).lower()
            continue
        entry = _ENTRY.match(line) if current == section.lower() else None
        if entry and entry.group(2).lower() == key.lower():
            return entry.group(4)
    return None


def put(text: str, section: str, key: str, value: str) -> str:
    newline = "\r\n" if "\r\n" in text else "\n"
    lines = text.splitlines()
    current, end = None, None
    for i, line in enumerate(lines):
        header = _SECTION.match(line)
        if header:
            current = header.group(1).lower()
            if current == section.lower():
                end = i + 1
            continue
        if current != section.lower():
            continue
        entry = _ENTRY.match(line)
        if entry:
            end = i + 1
            if entry.group(2).lower() == key.lower():
                lines[i] = "%s%s%s%s" % (entry.group(1), entry.group(2), entry.group(3), value)
                return newline.join(lines) + newline
    if end is None:
        lines += ["", "[%s]" % section, "%s=%s" % (key, value)]
    else:
        lines.insert(end, "%s=%s" % (key, value))
    return newline.join(lines) + newline


def entries(text: str) -> Dict[str, str]:
    """Every value, keyed "Section|Key"."""
    out, current = {}, ""
    for line in text.splitlines():
        header = _SECTION.match(line)
        if header:
            current = header.group(1)
            continue
        entry = _ENTRY.match(line)
        if entry:
            out["%s|%s" % (current, entry.group(2))] = entry.group(4)
    return out
