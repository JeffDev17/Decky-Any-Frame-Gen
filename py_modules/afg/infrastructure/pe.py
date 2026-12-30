"""Reads which DLLs a Windows program asks for, to know which file name it will really load."""
from __future__ import annotations

import struct
from pathlib import Path
from typing import List

_MOST = 300         # no real program names more DLLs than this


def imports(path: Path) -> List[str]:
    """Lower-case DLL names from the normal and the delayed list. Empty when the file can't be read that way."""
    try:
        with open(path, "rb") as f:
            return _read(f)
    except (OSError, struct.error, ValueError, IndexError):
        return []


def _read(f) -> List[str]:
    def at(offset: int, size: int) -> bytes:
        f.seek(offset)
        data = f.read(size)
        if len(data) < size:
            raise ValueError("cut short")
        return data

    if at(0, 2) != b"MZ":
        return []
    head = struct.unpack("<I", at(0x3C, 4))[0]
    if at(head, 4) != b"PE\0\0":
        return []
    count, optional = struct.unpack("<H", at(head + 6, 2))[0], struct.unpack("<H", at(head + 20, 2))[0]
    wide = struct.unpack("<H", at(head + 24, 2))[0] == 0x20B
    tables = head + 24 + (112 if wide else 96)
    sections = []
    for i in range(min(count, 96)):
        size, start, raw_size, raw = struct.unpack("<IIII", at(head + 24 + optional + i * 40 + 8, 16))
        sections.append((start, max(size, raw_size), raw))

    def place(address: int) -> int:
        for start, size, raw in sections:
            if start <= address < start + size:
                return address - start + raw
        raise ValueError("outside the file")

    names: List[str] = []
    # (place in the directory, size of an entry, where the name is in it)
    for index, step, name_at in ((1, 20, 12), (13, 32, 4)):
        if tables + index * 8 + 8 > head + 24 + optional:
            continue
        address = struct.unpack("<I", at(tables + index * 8, 4))[0]
        for i in range(_MOST if address else 0):
            entry = at(place(address) + i * step, step)
            name = struct.unpack_from("<I", entry, name_at)[0]
            if not name:
                break
            f.seek(place(name))
            text = f.read(260).split(b"\0")[0].decode("ascii", "replace").lower()
            if text and text not in names:
                names.append(text)
    return names
