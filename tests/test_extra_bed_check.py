"""The bed seen by the camera between two parts."""
import unittest
from unittest import mock

import numpy as np
from extra_window import WindowCase, extras

import jobs

x = extras.ALL["bed_check"]
W, H = x.SIZE


def bed(seed=1, light=1.0, offset=0.0, slope=0.0, base=70.0):
    """Dark textured plate, with the noise of a cheap camera."""
    grain = np.random.default_rng(7).normal(0, 9, (H // 3 + 1, W // 3 + 1)).repeat(3, 0).repeat(3, 1)[:H, :W]
    y, xs = np.mgrid[0:H, 0:W]
    lines = 14 * ((xs % 40 < 2) | (y % 40 < 2))
    a = (base + grain + lines) * light + offset + slope * xs / W
    return np.clip(a + np.random.default_rng(seed).normal(0, 2.5, a.shape), 0, 255).astype(np.uint8)


def part(picture, at, size, level):
    out = picture.copy()
    (i, j), (w, h) = at, size
    out[j:j + h, i:i + w] = np.clip(np.random.default_rng(3).normal(level, 3, (h, w)), 0, 255)
    return out


class Compare(unittest.TestCase):
    def share(self, now, refs=None, zone=(0, 0, 1, 1)):
        return x.compare(refs or [bed()], now, zone)[0]

    def test_empty_bed(self):
        for name, now in (("same", bed(2)), ("brighter", bed(3, 1.4, 10)), ("darker", bed(4, 0.6)), ("light from a side", bed(5, 1.0, 0, 10))):
            with self.subTest(name=name):
                self.assertEqual(self.share(now), 0)

    def test_parts(self):
        for name, args in (("white", ((60, 50), (40, 30), 220)), ("small", ((150, 100), (18, 18), 150)), ("dark on dark", ((100, 80), (40, 40), 30)), ("nearly the whole bed", ((10, 10), (200, 150), 200))):
            with self.subTest(name=name):
                now = part(bed(2, 1.2, 5), *args)
                self.assertGreater(self.share(now), 0.002)
                w, h = args[1]
                if w * h > 0.5 * W * H:                              # the light is then taken from the part: the bed around is what changed
                    continue
                self.assertAlmostEqual(self.share(now), w * h / (W * H), delta=0.35 * w * h / (W * H) + 0.004)

    def test_zone(self):
        now = part(bed(2), (10, 10), (30, 30), 220)
        self.assertGreater(self.share(now), 0)
        self.assertEqual(self.share(now, zone=(0.3, 0.3, 1, 1)), 0)

    def test_another_light_is_learnt(self):
        shadow = bed(2).astype(float)
        shadow[:, 150:] *= 0.45
        shadow = shadow.astype(np.uint8)
        self.assertGreater(self.share(shadow), 0)                    # doubt: it stays paused
        self.assertEqual(self.share(shadow, [bed(), shadow]), 0)
        self.assertGreater(self.share(part(shadow, (60, 50), (30, 30), 220), [bed(), shadow]), 0)

    def test_kept_as_text(self):
        self.assertTrue(np.array_equal(x.from_text(x.to_text(bed())), bed()))

    def test_place_in_the_file(self):
        job = jobs.Job("a.gcode", 9000, "a", 3, [4, 5, 6], [3000, 6000, 9000])
        self.assertEqual([x.between(job, p) for p in (2960, 3000, 5980, 1000, 4000, 9000, None)], [4, 4, 5, None, None, None, None])
        self.assertIsNone(x.between(None, 3000))


class Series(WindowCase):
    def setUp(self):
        super().setUp()
        from PySide6.QtGui import QImage
        self.now = bed(2)
        self.resumed = []
        jobs.add([jobs.Job("s.gcode", 9000, "s", 3, [1, 2, 3], [3000, 6000, 9000])])
        self.w.bed_check_wait = 1

        def picture(_camera):
            from PySide6.QtCore import QBuffer
            big = self.now.repeat(2, 0).repeat(2, 1).copy()
            image = QImage(big.data, 2 * W, 2 * H, 2 * W, QImage.Format.Format_Grayscale8)
            b = QBuffer()
            b.open(QBuffer.OpenModeFlag.WriteOnly)
            image.save(b, "PNG")
            return bytes(b.data())
        self.s = self.printer(state="printing", file="s.gcode", size=9000, position=100)
        self.s.driver.picture = picture
        self.s.driver.cameras = lambda: [{"name": "cam"}]
        self.s.driver.resume = lambda: self.resumed.append(1)
        self.s.cameras = [{"name": "cam"}]

    def turn_on(self, **over):
        extras.save("bed_check", {})
        self.w.printer_page.select(self.s.link.id)

        def use(d):
            self.wait(lambda: d.bed.image is not None)
            self.assertFalse(d.switch.switch.isEnabled())
            self.now = bed()
            d.learn.click()
            self.wait(lambda: d.said.text() == "Learned.")
            self.now = bed(3)
            d.attempt.click()
            self.wait(lambda: "not seen" in d.said.text())
            self.assertFalse(d.switch.switch.isEnabled())
            self.now = part(bed(3), (60, 60), (24, 24), 200)
            d.attempt.click()
            self.wait(lambda: "is seen" in d.said.text())
            d.switch.switch.setChecked(True)
        with mock.patch("ui.dialogs.Dialog.exec", use):
            self.w.edit_bed_check()
        self.assertEqual(self.w.ws.project.pause_every, 1)

    def pause(self, position):
        import printers
        self.s.state = printers.State(state="printing", file="s.gcode", size=9000, position=position - 50)
        self.s.changed.emit()
        self.s.state = printers.State(state="paused", file="s.gcode", size=9000, position=position)
        self.s.changed.emit()
        self.s.changed.emit()                                       # asked again every two seconds

    def test_whole_way(self):
        self.turn_on()
        self.assertEqual(self.w.ws.project.pause_every, 1)
        self.now = bed(9, 1.2)
        self.pause(2990)
        self.wait(lambda: self.resumed)
        self.wait(lambda: any("bed empty after part 1" in m for m in self.messages))
        self.now = part(bed(9), (100, 60), (30, 30), 200)
        self.pause(5990)
        self.wait(lambda: any("something is on the bed after part 2" in m for m in self.messages))
        self.assertEqual(len(self.resumed), 1)

        def broken(_camera):
            raise ValueError("no picture")
        self.s.driver.picture = broken
        self.pause(2990)
        self.wait(lambda: any("not checked after part 1" in m for m in self.messages))
        self.assertEqual(len(self.resumed), 1)

    def test_scale_and_camera(self):
        """CeleauGuard waits for its scale: the camera says what it saw, and does not resume. The pause that follows at once is another one."""
        import printers
        self.turn_on()
        self.now = bed(9)
        told = []
        self.s.driver.bed_seen = lambda part: told.append(part) or False
        self.pause(2960)
        self.wait(lambda: any("the scale decides" in m for m in self.messages))
        self.assertEqual((told, self.resumed), ([1], []))
        self.s.driver.bed_seen = lambda part: self.resumed.append(part) or True
        self.s.state = printers.State(state="paused", file="s.gcode", size=9000, position=2995)
        self.s.changed.emit()
        self.wait(lambda: self.resumed)
        self.assertEqual(self.resumed, [1])

    def test_other_pauses_are_left_alone(self):
        self.turn_on()
        self.now = bed(9)
        self.pause(1500)                                            # in the middle of a part: filament, or the user
        import time
        end = time.time() + 0.6
        while time.time() < end:
            self.app.processEvents()
        self.assertEqual(self.resumed, [])


if __name__ == "__main__":
    unittest.main()
