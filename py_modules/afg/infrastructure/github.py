"""Releases and downloads from GitHub. curl is used because Decky's Python has no certificates of its own."""
from __future__ import annotations

import json
import re
import subprocess
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from ..result import AfgError
from . import files, process

Progress = Callable[[int, int], None]


@dataclass
class Release:
    version: str
    url: str
    size: int = 0
    sha256: str = ""
    notes_url: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def version_key(version: str) -> List[int]:
    return [int(n) for n in re.findall(r"\d+", version.split("-")[0])]


def _version(tag: Optional[str]) -> str:
    found = re.search(r"\d+(?:\.\d+)+\S*", tag or "")
    return found.group(0) if found else str(tag or "")


def is_newer(candidate: str, current: str) -> bool:
    return version_key(candidate) > version_key(current)


def precedence(version: str) -> Tuple[List[int], bool, List[int]]:
    """Order of this plugin's own versions, where 1.0.0-beta.2 comes before 1.0.0."""
    main, _, early = version.partition("-")
    return version_key(main), not early, [int(n) for n in re.findall(r"\d+", early)]


class GitHub:
    API = "https://api.github.com/repos/%s/releases?per_page=15"

    def fetch_json(self, url: str) -> Any:
        done = process.run(["curl", "-sSL", "--fail", "--max-time", "20", "-A", "any-frame-gen",
                            "-H", "Accept: application/vnd.github+json", url], timeout=30)
        if done.returncode == 22:
            raise AfgError("github", "GitHub refused the request. It may be limiting requests, try again later.")
        if done.returncode:
            raise AfgError("offline", "Could not reach GitHub. Check the internet connection.")
        try:
            return json.loads(done.stdout.decode("utf-8"))
        except ValueError:
            raise AfgError("github", "GitHub gave an answer that could not be read.")

    def latest(self, repo: str, asset: str, early: bool = False) -> Release:
        """Newest stable release that has a file named like the pattern `asset`. `early` counts test versions too."""
        found = self._releases(repo, asset, early)
        if not found:
            raise AfgError("no_release", "No usable release was found on GitHub.")
        return max(found, key=lambda r: precedence(r.version)) if early else found[0]

    def _releases(self, repo: str, asset: str, early: bool) -> List[Release]:
        out = []
        for item in self.fetch_json(self.API % repo):
            if item.get("draft") or (item.get("prerelease") and not early):
                continue
            for a in item.get("assets", []):
                if re.fullmatch(asset, a.get("name", ""), re.I):
                    digest = a.get("digest") or ""
                    out.append(Release(_version(item.get("tag_name")), a["browser_download_url"],
                                       int(a.get("size") or 0),
                                       digest[7:].lower() if digest.startswith("sha256:") else "",
                                       item.get("html_url", "")))
                    break
        return out

    def download(self, release: Release, target: Path, progress: Optional[Progress] = None) -> None:
        if not release.url.startswith("https://github.com/"):
            raise AfgError("bad_package", "The download address is not on GitHub.")
        target.parent.mkdir(parents=True, exist_ok=True)
        part = target.with_name(target.name + ".part")
        child = subprocess.Popen(
            ["curl", "-sSL", "--fail", "--retry", "3", "--connect-timeout", "20", "--speed-limit", "1000",
             "--speed-time", "60", "-A", "any-frame-gen", "-o", str(part), release.url],
            env=process.clean_env(), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            while child.poll() is None:
                if progress and part.exists():
                    progress(part.stat().st_size, release.size)
                time.sleep(0.3)
            if child.returncode:
                raise AfgError("offline", "The download failed. Check the internet connection and free space.")
            if release.size and part.stat().st_size != release.size:
                raise AfgError("bad_package", "The download is incomplete. Try again.")
            if release.sha256 and files.sha256(part) != release.sha256:
                raise AfgError("bad_package", "The download does not match GitHub's checksum, so it was not used.")
            part.replace(target)
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()
            if part.exists():
                part.unlink()
