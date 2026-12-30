"""Unpacks release archives, keeping only the files a tool asks for."""
from __future__ import annotations

import os
import shutil
import tempfile
import zipfile
from pathlib import Path
from typing import Callable, Optional

from ..result import AfgError
from . import process

# Maps a path inside the archive to a path in the target folder, or None to skip it.
Pick = Callable[[str], Optional[str]]


def extract(archive: Path, target: Path, pick: Pick) -> int:
    target.mkdir(parents=True, exist_ok=True)
    count = (_zip if zipfile.is_zipfile(archive) else _seven_zip)(archive, target, pick)
    if not count:
        raise AfgError("bad_package", "The download does not have the expected files.")
    return count


def _inside(target: Path, relative: str) -> Path:
    full = os.path.normpath(os.path.join(str(target), relative))
    if not full.startswith(str(target) + os.sep):
        raise AfgError("bad_package", "The download has a file with an unsafe path.")
    return Path(full)


def _zip(archive: Path, target: Path, pick: Pick) -> int:
    count = 0
    with zipfile.ZipFile(archive) as z:
        for item in z.infolist():
            to = None if item.is_dir() else pick(item.filename)
            if not to:
                continue
            path = _inside(target, to)
            path.parent.mkdir(parents=True, exist_ok=True)
            with z.open(item) as src, open(path, "wb") as dst:
                shutil.copyfileobj(src, dst, 1024 * 1024)
            count += 1
    return count


def _seven_zip(archive: Path, target: Path, pick: Pick) -> int:
    program = next((p for p in ("7z", "7zz", "7za", "bsdtar") if shutil.which(p)), None)
    if not program:
        raise AfgError("no_extractor", "This system has no program to open 7z files (7z or bsdtar).")
    with tempfile.TemporaryDirectory(dir=str(target.parent), prefix=".unpack-") as tmp:
        args = [program, "-xf", str(archive), "-C", tmp] if program == "bsdtar" \
            else [program, "x", "-y", "-o" + tmp, str(archive)]
        done = process.run(args, timeout=300)
        if done.returncode:
            raise AfgError("bad_package", "The download could not be opened. Try again.")
        count = 0
        for folder, _, names in os.walk(tmp):
            for name in names:
                src = Path(folder) / name
                to = None if src.is_symlink() else pick(src.relative_to(tmp).as_posix())
                if to:
                    path = _inside(target, to)
                    path.parent.mkdir(parents=True, exist_ok=True)
                    os.replace(src, path)
                    count += 1
        return count
