"""A logo on a part."""
import math
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
from extra_window import WindowCase, extras, shapes

from slicer import job
from slicer.project import Item, Project

logo = extras.ALL["logo"]
SVG = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 100"><style>.a{{fill:{ink}}} .b{{fill:none;stroke:{ink};stroke-width:10}}</style>
<rect x="0" y="0" width="200" height="100" fill="{paper}"/><g transform="translate(10,10) scale(2)"><path class="a" fill-rule="evenodd" d="M0 0h40v40h-40z M10 10h20v20h-20z"/></g>
<circle class="b" cx="145" cy="50" r="40"/></svg>'''


def area(contours):
    return sum(float((p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]).sum()) / 2 for p in contours)


class Trace(unittest.TestCase):
    def test_disc_and_ring(self):
        y, x = np.mgrid[0:200, 0:200]
        d = np.hypot(x - 100, y - 100)
        rings = logo.trace(np.clip(60.5 - d, 0, 1) * np.clip(d - 30 + 0.5, 0, 1))
        self.assertEqual(len(rings), 2)
        big, small = sorted(rings, key=len, reverse=True)
        self.assertLess(area([big]) * area([small]), 0)                          # a hole turns the other way
        self.assertAlmostEqual(abs(area([big])), math.pi * 3600, delta=40)
        self.assertAlmostEqual(abs(area([small])), math.pi * 900, delta=20)
        less = logo.simpler(big, 0.4)
        self.assertLess(len(less), len(big) / 4)
        self.assertAlmostEqual(area([less]), area([big]), delta=60)

    def test_any_picture_gives_closed_lines(self):
        rng = np.random.default_rng(1)
        for k in range(20):
            f = rng.random((17, 23)) if k % 2 else (rng.random((17, 23)) > 0.5) * 1.0
            rings = logo.trace(f)
            self.assertTrue(all(len(r) > 3 for r in rings))
            steps = np.concatenate([np.abs(r - np.roll(r, -1, 0)).max(1) for r in rings])
            self.assertLessEqual(float(steps.max()), 1.0 + 1e-9)                  # never jumps from one line to another
        self.assertEqual(logo.trace(np.zeros((9, 9))), [])
        self.assertAlmostEqual(abs(area(logo.trace(np.ones((9, 9))))), 81, delta=1.01 * 17)


class Logo(WindowCase):
    def file(self, ink="#000", paper="none", name="mark.svg"):
        f = self.dir / name
        f.write_text(SVG.format(ink=ink, paper=paper))
        return f

    def test_svg(self):
        """Classes, transforms, holes and strokes of the file are the business of Qt: only the result is checked."""
        c = logo.contours(self.file(), logo.Style(width=90.0))                   # 180 units wide: 0.5 mm each
        self.assertEqual(len(c), 4)
        self.assertAlmostEqual(area(c), 0.25 * (80 * 80 - 40 * 40 + math.pi * (45 ** 2 - 35 ** 2)), delta=8)
        every = np.concatenate(c)
        self.assertAlmostEqual(float(every[:, 0].max() - every[:, 0].min()), 90, delta=0.05)
        np.testing.assert_allclose(every.max(0) + every.min(0), 0, atol=0.05)

    def test_what_is_kept(self):
        def got(path, keep):
            return area(logo.contours(path, logo.Style(width=60, keep=keep)))
        plain = got(self.file(), "dark")
        self.assertAlmostEqual(got(self.file("#fff", "#000"), "light"), plain, delta=0.02 * plain)
        self.assertAlmostEqual(got(self.file("#fff"), "dark"), plain, delta=0.02 * plain)          # white on nothing
        self.assertAlmostEqual(got(self.file("#ffee00"), "all"), plain, delta=0.02 * plain)
        with self.assertRaisesRegex(ValueError, "nothing to draw"):
            got(self.file("#fff", "#fff"), "dark")

    def test_png(self):
        from PySide6.QtGui import QImage
        f = logo.ink(self.file())
        g = np.ascontiguousarray((255 - 255 * f).astype(np.uint8))
        QImage(g.data, g.shape[1], g.shape[0], g.shape[1], QImage.Format.Format_Grayscale8).save(str(self.dir / "a.png"))
        a, b = (area(logo.contours(p, logo.Style(width=60))) for p in (self.dir / "a.png", self.file()))
        self.assertAlmostEqual(a, b, delta=0.01 * b)
        (self.dir / "bad.png").write_bytes(b"no")
        with self.assertRaisesRegex(ValueError, "cannot be read"):
            logo.contours(self.dir / "bad.png", logo.Style())

    def test_thin(self):
        f = self.file()                                                         # its thinnest line is 10 units of 180
        self.assertLess(logo.thin(f, logo.Style(width=60), 0.4), 0.03)
        self.assertGreater(logo.thin(f, logo.Style(width=5), 0.4), 0.3)

    def test_engraved_and_printed(self):
        p = Project()
        plate = p.plates[0]
        plate.items.append(Item("Coaster", p.add_mesh(shapes.box(90, 60, 4)), [[110, 110]]))
        p.config["process"].update(infill_density=100.0, skirt_loops=0)
        plain = sum(job.slice_plate(p, plate).volumes.values())
        style = logo.Style(width=60, depth=1.0)
        self.assertTrue(logo.put(p, plate, plate.items[0], self.file(), style))
        got = sum(job.slice_plate(p, plate).volumes.values())
        self.assertAlmostEqual(plain - got, area(logo.contours(self.file(), style)), delta=0.1 * (plain - got))
        self.assertFalse(logo.put(p, plate, plate.items[0], self.file(), logo.Style(width=200)))

    def test_dialog(self):
        from ui.dialogs import Dialog
        item = self.add(shapes.box(80, 50, 4))

        def use(dlg):
            if not hasattr(dlg, "again"):
                dlg.again = True
                dlg.result_key = "put"
                return
            self.assertEqual(dlg.error.text(), "Choose a file first")
            dlg.path = Path(self.file())
            dlg.fields["width"].setText("40")
            dlg.mode._buttons["relief"].setChecked(True)
            dlg.show_()
            self.assertFalse(dlg.view.isHidden())
            self.assertEqual(dlg.error.text(), "")
            dlg.result_key = "put"
        with mock.patch.object(Dialog, "exec", use):
            self.w.put_logo()
        now = self.w.ws.plate.items[0]
        self.assertEqual([b[0] for b in now.bodies], ["Part", "mark"])
        self.assertAlmostEqual(float(self.w.ws.project.size(now)[2]), 4.8, places=3)
        self.assertEqual(extras.load("logo")["width"], 40)
        self.w.ws.undo()
        self.assertEqual(self.w.ws.plate.items[0].mesh, item.mesh)


if __name__ == "__main__":
    unittest.main()
