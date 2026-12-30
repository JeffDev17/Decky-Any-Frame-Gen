"""The Deck's back buttons, read from the controller itself.

Steam keeps L4, L5, R4 and R5 to itself, so nothing above it reports them. The controller's raw reports do, whatever the
game's layout says. They are only read: Steam and the game get the same presses as before.
"""
from __future__ import annotations

import os
import select
import threading
import time
from pathlib import Path
from typing import Callable, Optional

CONTROLLER, INTERFACE = ":28DE:1205.", ":1.2/"      # the Deck's own controller, and its part that reports the buttons
STATE, BUTTONS = 0x09, slice(8, 16)                 # in a report: its kind, and 64 bits of buttons
BITS = {"L4": 41, "R4": 42, "L5": 15, "R5": 16}


class BackButtons:
    def __init__(self, sys: Path = Path("/sys/class/hidraw"), dev: Path = Path("/dev")):
        self.sys, self.dev = sys, dev
        self._stop: Optional[threading.Event] = None

    def device(self) -> Optional[Path]:
        for entry in sorted(self.sys.glob("hidraw*")):
            place = os.path.realpath(entry)
            if CONTROLLER in place.upper() and INTERFACE in place:
                return self.dev / entry.name
        return None

    def watch(self, button: str, pressed: Callable[[], None]) -> bool:
        """Calls `pressed` each time `button` goes down, until the next call; "" only stops. False when it can't be read."""
        if self._stop:
            self._stop.set()
            self._stop = None
        if button not in BITS:
            return True
        handle = self._open()
        if handle is None:
            return False
        self._stop = threading.Event()
        threading.Thread(target=self._follow, args=(handle, BITS[button], pressed, self._stop), daemon=True).start()
        return True

    def _open(self) -> Optional[int]:
        device = self.device()
        try:
            return os.open(device, os.O_RDONLY | os.O_NONBLOCK) if device else None
        except OSError:
            return None

    def _follow(self, handle: Optional[int], bit: int, pressed: Callable[[], None], stop: threading.Event) -> None:
        held = True                                 # a button already down when this starts is no press
        while not stop.is_set():
            if handle is None:                      # gone, as after sleep: look again now and then
                stop.wait(2)
                handle, held = self._open(), True
                continue
            try:
                if not select.select([handle], [], [], 0.5)[0]:
                    continue
                down = self._latest(handle, bit)
            except OSError:
                os.close(handle)
                handle = None
                continue
            if down is not None:
                if down and not held and not stop.is_set():
                    pressed()
                held = down
            time.sleep(0.02)                        # it reports 250 times a second; this is plenty
        if handle is not None:
            os.close(handle)

    @staticmethod
    def _latest(handle: int, bit: int) -> Optional[bool]:
        """Whether the button is down in the newest waiting report."""
        down = None
        for _ in range(64):
            try:
                report = os.read(handle, 64)
            except BlockingIOError:
                break
            if not report:
                raise OSError("the controller is gone")
            if len(report) >= 16 and report[2] == STATE:
                down = bool(int.from_bytes(report[BUTTONS], "little") >> bit & 1)
        return down
