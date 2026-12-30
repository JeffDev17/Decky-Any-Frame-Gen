"""The preview's backend: the plugin's real main.py, working on a pretend Deck in a temporary folder.

Nothing outside that folder is read or changed. Downloads are small stand-ins that take a few
seconds, unless started with --real, which uses the real releases from GitHub.
"""
import asyncio
import hashlib
import io
import json
import logging
import os
import shutil
import sys
import threading
import time
import types
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAKO = ROOT / ".work/mako-release/Mako"
sys.path[:0] = [str(ROOT / "tests"), str(ROOT), str(ROOT / "py_modules"), str(MAKO / "py_modules"), str(MAKO)]
from support import UPSCALER, DeckCase, FakeGitHub, FakeHost  # noqa: E402

GAMES = [
    ("1091500", "Cyberpunk 2077", {"bin/x64/Cyberpunk2077.exe": "", "REDprelauncher.exe": "", "bin/x64/nvngx_dlss.dll": "",
                                   "bin/x64/nvngx_dlssg.dll": "", "bin/x64/" + UPSCALER: "", "bin/x64/libxess.dll": ""}),
    ("1817070", "Marvel's Spider-Man Remastered", {"Spider-Man.exe": "", "nvngx_dlss.dll": "", "libxess.dll": ""}),
    ("1203620", "Enshrouded", {"enshrouded.exe": "", "nvngx_dlss.dll": ""}),
    ("1551360", "Forza Horizon 5", {"ForzaHorizon5.exe": "", "nvngx_dlss.dll": "", "EasyAntiCheat/easyanticheat_x64.dll": ""}),
    ("367520", "Hollow Knight", {"hollow_knight.x86_64": ""}),
    ("1245620", "ELDEN RING", {"Game/eldenring.exe": "", "Game/start_protected_game.exe": ""}),
    ("870780", "Control Ultimate Edition", {"Control_DX12.exe": "", "nvngx_dlss.dll": ""}),
    ("1716740", "Starfield", {"Starfield.exe": "", "nvngx_dlss.dll": ""}),
    ("2124490", "SILENT HILL 2", {"SHProto-Win64-Shipping.exe": "", "nvngx_dlss.dll": ""}),
    ("3949040", "RV There Yet?", {"Ride/Binaries/Win64/Ride-Win64-Shipping.exe": "", "Engine/Plugins/DLSS/nvngx_dlss.dll": ""}),
    ("2863640", "The Midnight Walk", {"TheMidnightWalk/Binaries/Win64/TheMidnightWalk-Win64-Shipping.exe": "", "Engine/Plugins/DLSS/nvngx_dlss.dll": ""}),
    ("2050650", "Resident Evil 4", {"re4.exe": "", "nvngx_dlss.dll": "", "OptiScaler.ini": "", "dxgi.dll": ""}),
]
# Two games that Decky Framegen had set up before, laid out the way it leaves them.
FRAMEGEN = {"dxgi.dll": "OptiScaler", "OptiScaler.ini": "", "fakenvapi.ini": "", "amd_fidelityfx_dx12.dll": "", "FRAMEGEN_PATCH":
            json.dumps({"dll_name": "dxgi.dll", "original_launch_options": "-nointro"})}
FRAMEGEN_GAMES = ("1716740", "2124490")
PLUGIN = "JeffDev17/Decky-Any-Frame-Gen"
# Games from other launchers: id in Steam, name, program, launch options.
DOLPHIN = 'flatpak run org.DolphinEmu.dolphin-emu "${@}"\n'


def add_launchers(deck):
    """EmuDeck, RecompLauncher and Heroic, as they leave their games in Steam."""
    dolphin, pcsx2 = deck.add_script("dolphin-emu.sh", DOLPHIN), deck.add_script("pcsx2-qt.sh", "")
    added = [("3000000001", "Super Mario Sunshine", dolphin, 'vblank_mode=0 %command% -b -e "/roms/gc/Sunshine.iso"'),
             ("3000000002", "Metroid Prime", dolphin, 'vblank_mode=0 %command% -b -e "/roms/gc/Prime.iso"'),
             ("3000000003", "Shadow of the Colossus", pcsx2, '-batch -fullscreen "/roms/ps2/SotC.iso"'),
             ("3000000004", "Hades", '"/usr/bin/flatpak"', "run com.heroicgameslauncher.hgl heroic://launch/hades"),
             ("3000000005", "Celeste", '"/home/deck/Games/Celeste/Celeste"', "")]
    deck.add_shortcuts(*added)
    library = deck.add_recomps(zelda64="", sonic="--fullscreen")
    data = json.loads(library.read_text())
    for key, name in (("zelda64", "Zelda 64: Recompiled"), ("sonic", "Sonic Unleashed Recompiled")):
        data["installed"][key]["name"] = name
    library.write_text(json.dumps(data))
    return {a[0]: a[3] for a in added}


class SlowGitHub(FakeGitHub):
    fail = False

    def latest(self, repo, asset, early=False):
        release = super().latest(repo, asset, early)
        release.size = 1000
        if repo == PLUGIN:
            data = self.package()
            release.size, release.sha256 = len(data), hashlib.sha256(data).hexdigest()
        return release

    @staticmethod
    def package():
        """A small stand-in for this plugin's next version."""
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w") as z:
            for name, text in {"plugin.json": '{"name": "Any Frame Gen"}', "package.json": '{"type": "module"}', "main.py": "", "dist/index.js": ""}.items():
                z.writestr(zipfile.ZipInfo("any-frame-gen/" + name), text)
        return out.getvalue()

    def download(self, release, target, progress=None):
        size = 295_000_000 if "HelixSR" in release.url else 28_000_000 if PLUGIN in release.url else 55_000_000
        for i in range(1, 11):
            time.sleep(0.15)
            if progress:
                progress(size * i // 10, size)
        if PLUGIN in release.url and not self.offline:
            target.write_bytes(self.package())
        else:
            super().download(release, target)


class Deck(DeckCase):
    def runTest(self):
        pass


def serve(port, real):
    deck = Deck()
    deck.setUp()
    os.environ["HOME"] = str(deck.home)
    for appid, name, contents in GAMES:
        deck.add_game(appid, name, files=dict(contents, **(FRAMEGEN if appid in FRAMEGEN_GAMES else {})))
    events, launch = [], {"1817070": "-nosplash", "367520": "mangohud %command%"}
    launch.update(add_launchers(deck))
    launch.update({a: "WINEDLLOVERRIDES=dxgi=n,b SteamDeck=0 %command%" for a in FRAMEGEN_GAMES})

    async def emit(event, *args):
        events.append([event, *args])

    fake = types.ModuleType("decky")
    logging.basicConfig(level=logging.WARNING)
    fake.__dict__.update(
        DECKY_USER_HOME=str(deck.home), HOME=str(deck.home), DECKY_USER="deck", USER="deck", DECKY_PLUGIN_DIR=str(ROOT),
        DECKY_PLUGIN_SETTINGS_DIR=str(deck.home / "settings"), DECKY_PLUGIN_RUNTIME_DIR=str(deck.home / "data"),
        DECKY_PLUGIN_LOG_DIR=str(deck.home / "logs"), DECKY_PLUGIN_NAME="Any Frame Gen", DECKY_PLUGIN_VERSION="0.1.0",
        DECKY_HOME=str(deck.home / "homebrew"), DECKY_VERSION="preview", logger=logging.getLogger("preview"), emit=emit)
    for name in ("settings", "data", "logs"):
        (deck.home / name).mkdir(exist_ok=True)
    sys.modules["decky"] = fake
    import main
    plugin = main.Plugin()
    app = plugin.app
    flatpak, real_call = FakeHost(), plugin.mako.call            # this computer's own Flatpak apps are left alone
    flatpak.flatpaks = {"org.DolphinEmu.dolphin-emu": False}
    plugin.mako.call = lambda method, *a, **k: (flatpak.call if "flatpak" in method or method == "get_runtime_status" else real_call)(method, *a, **k)
    hub = app.github if real else SlowGitHub()
    app.github = hub
    for tool in app.tools.values():
        tool.github = hub
    app.processes = deck.processes
    app.buttons = types.SimpleNamespace(device=lambda: "pretend", watch=lambda button, pressed: True)
    app.paths.plugin = deck.home / "homebrew/plugins/any-frame-gen"
    framegen = app.paths.plugins / "Decky-Framegen/plugin.json"
    framegen.parent.mkdir(parents=True)
    framegen.write_text('{"name": "Decky-Framegen"}')
    loop = asyncio.new_event_loop()
    threading.Thread(target=loop.run_forever, daemon=True).start()
    wait = lambda coroutine: asyncio.run_coroutine_threadsafe(coroutine, loop).result(700)  # noqa: E731
    wait(plugin._main())

    own = deck.steam / "steamapps/compatdata/2863640/pfx/drive_c/users/steamuser/AppData/Local/TheMidnightWalk/Saved/Config/Windows/GameUserSettings.ini"
    own.parent.mkdir(parents=True)
    own.write_text("quality=3")

    def play(how):
        """The games with OptiScaler were played for ten minutes, and it went like this."""
        made, gone = "[10:00:00.1] [I] Creating new xess upscaler\n", "[%s.1] [I] releasing feature with id 1\n"
        text = {"works": made, "off": made + gone % "10:00:05" + "[10:10:00.1] [I] bye\n"}.get(how)
        for appid, record in app.store.records().items():
            if "optiscaler" not in record["tools"]:
                continue
            if how == "works" and "mako" in record["tools"]:
                flatpak.contexts = [{"role": "frame-generation", "phase": "active", "frame_generation_active": True, "applied": {"multiplier": 2}}]
            record["applied_at"] -= 1000
            app.store.save_record(appid, record)
            deck.add_game(appid, record["name"], played=int(time.time()) - 500)
            log = Path(record["folder"]) / record["prefs"]["exe_dir"] / "OptiScaler.log"
            log.unlink(missing_ok=True)
            if text:
                log.write_text(text)

    def lab(what, value):
        """The preview's own buttons."""
        if what == "open":
            deck.processes.open = {value} if value else set()
        elif what == "updates" and not real:
            hub.versions.update({"optiscaler/OptiScaler": "0.9.5", "lonewolf0622/HelixSR": "3.5.0", PLUGIN: "0.2.0"})
        elif what == "played":
            play(value)
        elif what == "offline" and not real:
            hub.offline = value
        elif what == "uninstall" and value == "Decky-Framegen":
            shutil.rmtree(framegen.parent, ignore_errors=True)
        elif what == "game_update":
            for path in deck.steam.rglob("dxgi.dll"):
                path.unlink()
        return {}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def answer(self, body, kind="application/json", code=200):
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/events":
                out, events[:] = list(events), []
                return self.answer(json.dumps(out).encode())
            files = {"/": "preview/index.html", "/shell.js": "out/preview/shell.js", "/index.js": "dist/index.js",
                     "/index.js.map": "dist/index.js.map"}
            name = files.get(self.path.split("?")[0])
            if not name or not (ROOT / name).is_file():
                return self.answer(b"not found", "text/plain", 404)
            kind = "text/html; charset=utf-8" if name.endswith("html") else "text/javascript; charset=utf-8"
            self.answer((ROOT / name).read_bytes(), kind)

        def do_POST(self):
            # Only this page may call: another site open in the browser cannot send this header.
            if self.headers.get("X-Preview") != "1":
                return self.answer(b"{}", code=403)
            args = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"[]")
            name = self.path.rsplit("/", 1)[1]
            try:
                if self.path.startswith("/lab/"):
                    data = lab(name, *args)
                elif self.path == "/launch/get":
                    data = launch.get(args[0], "")
                elif self.path == "/launch/set":
                    data = launch[args[0]] = args[1]
                elif name.startswith("_"):
                    raise AttributeError(name)
                else:
                    data = wait(getattr(plugin, name)(*args))
                self.answer(json.dumps({"ok": data}).encode())
            except Exception as error:
                logging.exception("%s", self.path)
                self.answer(json.dumps({"error": str(error)}).encode())

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print("Preview: http://localhost:%d   (Ctrl+C to stop)" % port, flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        deck.doCleanups()


if __name__ == "__main__":
    serve(int(os.environ.get("PORT", "8088")), "--real" in sys.argv)
