"""Rebuilds py_modules/afg/known_games.json, the base of games the plugin knows something about.

  git clone --depth 1 https://github.com/optiscaler/OptiScaler.wiki.git /tmp/wiki
  git clone --depth 1 https://github.com/optiscaler/OptiPatcher.git /tmp/patcher
  python3 scripts/known-games.py /tmp/wiki /tmp/patcher

Only facts are kept (name, upscalers, file name, launch argument), not the lists' own texts.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "py_modules"))
from afg.known import key  # noqa: E402

WIKI = "https://github.com/optiscaler/OptiScaler/wiki/"
UPSCALERS = (("DLSS", r"DLSS"), ("FSR", r"FSR"), ("XeSS", r"XeSS"))


def rows(text):
    text = text[text.index("| Game | Compatibility |"):text.index("\n## Upscaler mods support")]
    for line in text.splitlines()[2:]:
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.startswith("|") and len(cells) >= 5:
            yield cells


def load_as(notes):
    """Another file name than usual, unless the note is about the Xbox version or another build."""
    found = re.findall(r"`(winmm|version)\.dll`", notes)
    return found[0] if found and not re.search(r"xbox|signed|`dxgi", notes, re.I) else ""


def argument(notes):
    found = re.search(r"(?<![\w-])-(?:force-d3d12|dx12|d3d12)\b", notes)
    unsure = r"also works|works fine|if dlss input|randomly crash|crashes on|can be forced|d3d12\.dll|default DX11 version"
    return found.group(0) if found and not re.search(unsure, notes, re.I) else ""


# Found by us, on a real Deck. In RV There Yet?'s WG_OptionMenu the choices are [On, Off], and the script that applies
# them takes the second one as on.
OURS = {"rvthereyet": {"reversed": True}}


def games(wiki):
    out = {}
    for name, works, inputs, _, notes, *_ in rows((wiki / "Compatibility-List.md").read_text("utf-8")):
        link = re.match(r"\[(.+?)\]\((.+)\)$", name)
        shown = link.group(1) if link else name
        entry = {"name": shown, "works": works.startswith("✅"), "inputs": [n for n, p in UPSCALERS if re.search(p, inputs)]}
        if works.startswith("❌"):
            entry["fails"] = True
        if link and not link.group(2).startswith("http"):
            entry["page"] = WIKI + link.group(2)
        entry.update({k: v for k, v in (("load_as", load_as(notes)), ("args", argument(notes))) if v})
        out[key(shown)] = entry
    for name, facts in OURS.items():
        out[name].update(facts)
    return out


def patched(source):
    """The programs OptiPatcher acts on, from the checks in its own code."""
    names = {n.lower() for n in re.findall(r'exeName == "([^"]+\.exe)"', source)}
    names |= {"%s-%s-shipping.exe" % (n.lower(), p) for n in re.findall(r"CHECK_UE\((\w+)\)", source) if n != "name"
              for p in ("win64", "wingdk")}
    return sorted(names)


def commit(folder):
    return subprocess.run(["git", "-C", str(folder), "log", "-1", "--format=%cs %h"], capture_output=True, text=True).stdout.strip()


if __name__ == "__main__":
    wiki, patcher = map(Path, sys.argv[1:3])
    base = {"sources": {"OptiScaler wiki": commit(wiki), "OptiPatcher": commit(patcher)}, "games": games(wiki),
            "patched": patched((patcher / "OptiPatcher/dllmain.cpp").read_text("utf-8", "replace"))}
    assert len(base["games"]) > 500 and len(base["patched"]) > 200, "the lists are written differently than expected"
    target = ROOT / "py_modules/afg/known_games.json"
    lines = ",\n".join("  %s: %s" % (json.dumps(k), json.dumps(v, ensure_ascii=False)) for k, v in sorted(base["games"].items()))
    target.write_text('{"sources": %s,\n "patched": %s,\n "games": {\n%s\n }}\n' % (
        json.dumps(base["sources"]), json.dumps(base["patched"]), lines), "utf-8")
    print(len(base["games"]), "games,", len(base["patched"]), "programs for OptiPatcher")
