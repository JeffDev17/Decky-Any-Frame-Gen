"""Changes a game's folder and puts it back. The only code that writes into a game.

The record is saved before the first file is touched, so a crash or a flat battery in the middle can
be undone at the next start. Originals stay beside the game's files as `<name>.afg-original`.
"""
from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Any, Dict, List

from ..infrastructure import files, ini
from ..result import AfgError
from ..store import Store
from ..tools.base import Plan

KEPT = ".afg-original"


def _existing(root: Path, relative: str) -> str:
    """The same path spelled as on disk: Windows games mix upper and lower case, Linux cares."""
    current, spelled = root, []
    for part in Path(relative).parts:
        try:
            match = next((n for n in os.listdir(current) if n.lower() == part.lower()), part)
        except OSError:
            match = part
        spelled.append(match)
        current = current / match
    return "/".join(spelled)


def apply(store: Store, appid: str, folder: Path, plan: Plan, record: Dict[str, Any],
          carried: Dict[str, str]) -> None:
    """`carried` are ini values the person chose; `record` gets the files added and is saved."""
    needed = sum(f.source.stat().st_size for f in plan.files)
    if shutil.disk_usage(folder).free < needed + 50_000_000:
        raise AfgError("no_space", "Not enough free space on the game's drive (%d MB needed)." % (needed // 1000000 + 50))

    entries: List[Dict[str, Any]] = []
    for change in plan.files:
        target = _existing(folder, change.target)
        path = files.child(folder, target)
        if Path(str(path) + KEPT).exists():
            raise AfgError("leftover", "%s has a saved original from before. Verify the game's files in Steam first." % path.name)
        entries.append({"path": target, "original": path.exists(), "print": None,
                        "editable": change.target == plan.ini_file})
    folders = _missing_folders(folder, [e["path"] for e in entries])
    record.update(folder=str(folder), files=entries, folders=folders, state="applying",
                  leftovers=[p for p in plan.leftovers if not files.child(folder, p).exists()])
    store.save_record(appid, record)

    try:
        for change, entry in zip(plan.files, entries):
            path = files.child(folder, entry["path"])
            if entry["original"]:
                os.replace(path, str(path) + KEPT)
            source = change.source
            if entry["editable"]:
                text = files.read_text(source)
                for section, key, value in plan.ini:
                    text = ini.put(text, section, key, value)
                known = ini.entries(text)
                record["ini"] = {"path": entry["path"], "written": known}
                for name, value in carried.items():
                    if name in known:
                        text = ini.put(text, *name.split("|", 1), value)
                files.write_text(path, text)
            else:
                files.copy_file(source, path)
            entry["print"] = files.fingerprint(path)
        record["state"] = "applied"
        store.save_record(appid, record)
    except BaseException:
        restore(store, appid, record)
        raise


def _missing_folders(folder: Path, targets: List[str]) -> List[str]:
    out: List[str] = []
    for target in targets:
        for parent in Path(target).parents:
            name = parent.as_posix()
            if name != "." and name not in out and not (folder / name).exists():
                out.append(name)
    return sorted(out, key=len, reverse=True)       # deepest first, for removing


def restore(store: Store, appid: str, record: Dict[str, Any]) -> List[str]:
    """Puts the original files back. Returns files left alone because the game itself replaced them."""
    folder, left = Path(record["folder"]), []
    if not folder.is_dir() and not folder.parent.is_dir():
        raise AfgError("drive", "The drive with this game is not connected.")
    if folder.is_dir():
        unfinished = record.get("state") != "applied"
        for entry in reversed(record.get("files", [])):
            path = files.child(folder, entry["path"])
            kept = Path(str(path) + KEPT)
            tmp = Path(str(path) + ".afg-tmp")
            if tmp.exists():
                tmp.unlink()
            if entry["original"] and not kept.exists():
                continue                            # never reached, or already back
            ours = unfinished or entry["editable"] or not path.exists() or files.fingerprint(path) == entry["print"]
            if not ours:
                left.append(entry["path"])          # Steam brought a newer file: that one is the original now
                if kept.exists():
                    kept.unlink()
            elif kept.exists():
                os.replace(kept, path)
            elif path.exists():
                path.unlink()
        for name in record.get("leftovers", []):
            path = files.child(folder, name)
            if path.is_file():
                path.unlink()
        for name in record.get("folders", []):
            path = files.child(folder, name)
            if path.is_dir() and not os.listdir(path):
                path.rmdir()
    store.drop_record(appid)
    return left


def tuned(record: Dict[str, Any]) -> Dict[str, str]:
    """Ini values changed since we wrote the file, from our settings or the tool's in-game menu."""
    info = record.get("ini")
    if not info:
        return {}
    try:
        now = ini.entries(files.read_text(files.child(Path(record["folder"]), info["path"])))
    except OSError:
        return {}
    return {k: v for k, v in now.items() if k in info["written"] and info["written"][k] != v}


def damaged(record: Dict[str, Any]) -> bool:
    """True when a file we placed is gone or was replaced, usually by a game update."""
    folder = Path(record["folder"])
    return any(files.fingerprint(files.child(folder, e["path"])) != e["print"]
               if not e["editable"] else not files.child(folder, e["path"]).exists()
               for e in record.get("files", []))
