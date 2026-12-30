"""The Deck's back buttons, with a pretend controller: a pipe that gives the same reports."""
import os
import tempfile
import threading
import unittest
from pathlib import Path

import support  # noqa: F401
from afg.infrastructure.buttons import BITS, BackButtons


def report(*buttons, kind=0x09):
    bits = sum(1 << BITS[b] for b in buttons)
    return bytes([1, 0, kind, 60]) + bytes(4) + bits.to_bytes(8, "little") + bytes(48)


class Buttons(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.sys, self.dev = root / "class", root / "dev"
        self.sys.mkdir()
        self.dev.mkdir()
        for name, part, device in (("hidraw0", 0, "28DE:1205"), ("hidraw1", 2, "046D:C52B"), ("hidraw2", 1, "28DE:1205"), ("hidraw3", 2, "28DE:1205")):
            real = root / ("devices/usb3/3-3/3-3:1.%d/0003:%s.000%s/hidraw/%s" % (part, device, name[-1], name))
            real.mkdir(parents=True)
            (self.sys / name).symlink_to(real)
        self.pipe = self.dev / "hidraw3"
        os.mkfifo(self.pipe)
        self.reader = BackButtons(self.sys, self.dev)
        self.hits, self.hit = [], threading.Event()
        self.controller = os.open(self.pipe, os.O_RDWR)

    def tearDown(self):
        self.reader.watch("", lambda: None)
        os.close(self.controller)
        self.temp.cleanup()

    def pressed(self):
        self.hits.append(1)
        self.hit.set()

    def send(self, *reports, wait=0.12):
        for one in reports:
            os.write(self.controller, one)
            threading.Event().wait(wait)

    def test_counts_each_press_of_the_chosen_button_only(self):
        self.assertEqual(self.pipe, self.reader.device())
        self.assertTrue(self.reader.watch("R4", self.pressed))
        self.send(report("R4"))                                         # already down: not a press
        self.send(report(), report("L4"), report("L5", "R5"), report("R4", kind=4))
        self.assertEqual(0, len(self.hits))
        self.send(report("R4"), report("R4"), report("R4", "L4"), report())
        self.assertEqual(1, len(self.hits))
        self.send(report("R4"), report())
        self.assertEqual(2, len(self.hits))
        self.reader.watch("L5", self.pressed)
        self.send(report(), report("R4"), report(), report("L5"))
        self.assertEqual(3, len(self.hits))
        self.reader.watch("", self.pressed)
        self.send(report(), report("L5"))
        self.assertEqual(3, len(self.hits))

    def test_other_computers_and_locked_devices(self):
        (self.sys / "hidraw3").unlink()
        self.assertIsNone(self.reader.device())
        self.assertFalse(self.reader.watch("R4", self.pressed))
        self.assertTrue(self.reader.watch("", self.pressed))


if __name__ == "__main__":
    unittest.main()
