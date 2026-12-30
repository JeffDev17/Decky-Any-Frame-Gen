"""What was done to each game, and what the person prefers there."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

from .infrastructure import files


class Store:
    def __init__(self, root: Path):
        self.root = root
        self.games_dir = root / "games"
        self.prefs_dir = root / "prefs"

    # The record of a changed game: its setup, every file we placed, and our part of the launch options.
    def record(self, appid: str) -> Optional[Dict[str, Any]]:
        return files.read_json(self.games_dir / (_id(appid) + ".json"), None)

    def save_record(self, appid: str, record: Dict[str, Any]) -> None:
        files.write_json(self.games_dir / (_id(appid) + ".json"), record)

    def drop_record(self, appid: str) -> None:
        path = self.games_dir / (_id(appid) + ".json")
        if path.exists():
            path.unlink()

    def records(self) -> Dict[str, Dict[str, Any]]:
        out = {}
        for path in sorted(self.games_dir.glob("*.json")) if self.games_dir.is_dir() else []:
            record = files.read_json(path, None)
            if record:
                out[path.stem] = record
        return out

    def notices(self) -> bool:
        """Whether a notice shows when a game starts."""
        return bool(files.read_json(self.root / "plugin.json", {}).get("notices", True))

    def set_notices(self, on: bool) -> None:
        files.write_json(self.root / "plugin.json", {"notices": bool(on)})

    def using(self, tool: str) -> List[str]:
        return [a for a, r in self.records().items() if tool in r.get("tools", [])]

    # Preferences outlive a restore, so putting a tool back keeps its settings.
    def prefs(self, appid: str) -> Dict[str, Any]:
        data = files.read_json(self.prefs_dir / (_id(appid) + ".json"), {})
        return {"values": data.get("values", {}), "ini": data.get("ini", {})}

    def save_prefs(self, appid: str, prefs: Dict[str, Any]) -> None:
        files.write_json(self.prefs_dir / (_id(appid) + ".json"), prefs)


def _id(appid: str) -> str:
    if not str(appid).isdigit():
        raise ValueError("not an app id")
    return str(appid)
