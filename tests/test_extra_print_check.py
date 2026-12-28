"""Check before printing."""
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from test_engine import shapes  # first: it sets the import path

from extras import print_check
from slicer import job, mesh_io
from slicer.project import Item, Project


def check(tri, **settings):
    p = Project()
    p.config["process"].update(settings)
    p.plates[0].items.append(Item("Part", p.add_mesh(tri), [[110, 110]]))
    return print_check.findings(p, p.plates[0], job.slice_plate(p, p.plates[0]))


HOOK = shapes.join(shapes.box(10, 10, 30), shapes.box(30, 10, 5, (0, 0, 25)), shapes.box(5, 10, 15, (25, 0, 10)))


class Check(unittest.TestCase):
    def test_sound_parts(self):
        for tri in (shapes.box(20, 20, 20), shapes.lathe([(0, 0), (20, 0), (10, 20), (0, 20)]), shapes.join(shapes.box(5, 20, 10), shapes.box(5, 20, 10, (17, 0, 0)), shapes.box(22, 20, 3, (0, 0, 10)))):
            self.assertEqual(check(tri), [])

    def test_island_in_the_air(self):
        found = check(HOOK)
        self.assertEqual(found[0][0].split(" in the air")[0], "1 island(s) start")
        self.assertAlmostEqual(found[0][1], 10.2, places=2)
        self.assertEqual(check(HOOK, support_enable=True), [])
        self.assertEqual(check(HOOK, support_enable=True, support_type="grid"), [])
        self.assertEqual(check(HOOK, print_check=False), [])

    def test_overhang(self):
        shelf = shapes.join(shapes.box(10, 20, 20), shapes.box(30, 20, 4, (0, 0, 16)))
        found = check(shelf)
        self.assertEqual(len(found), 1)
        self.assertRegex(found[0][0], r"^3\d\d mm² without support at Z 16.2 mm$")
        self.assertEqual(check(shelf, support_enable=True), [])

    def test_nozzle_in_the_part(self):
        """Never seen: tests/test_collisions.py. Said first if a mistake of the application brings it one day."""
        p = Project()
        p.plates[0].items.append(Item("Part", p.add_mesh(shapes.box(5, 5, 50)), [[110, 110]]))
        r = job.slice_plate(p, p.plates[0])
        self.assertEqual([n for n in r.notes if n[0] == "hit"], [])
        r.notes.append(("hit", "Part", 3.0, 0.15))
        text, z = print_check.findings(p, p.plates[0], r)[0]
        self.assertTrue(text.startswith("The nozzle would go 0.15 mm into what is already printed at Z 3 mm"))
        self.assertEqual(z, 3.0)

    def test_tall(self):
        self.assertIn("10.0 times higher", check(shapes.box(5, 5, 50))[0][0])
        self.assertEqual(check(shapes.box(5, 5, 50), brim_width=5.0), [])

    def test_preview(self):
        try:
            from gui import create_app
        except ImportError:
            raise unittest.SkipTest("PySide6 not installed") from None
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {k: tmp for k in ("XDG_CONFIG_HOME", "APPDATA", "HOME")}):
            from slicer import profiles
            profiles.save("printer", "P", profiles.printer("klipper", "direct", bed_x=220, bed_y=220, bed_z=250, nozzle_diameter=0.4))
            app, w = create_app(["test"])
            w.show()
            mesh_io.write_stl(Path(tmp) / "hook.stl", HOOK)
            w.prepare_page.add_files([Path(tmp) / "hook.stl"])
            w.ws.set_preset("printer", "P")
            w.slice_current()
            end = time.time() + 20
            while (w.ws.busy or w.stack.currentIndex() != 1) and time.time() < end:
                app.processEvents()
            page = w.preview_page
            texts = [page.more.itemAt(k).widget() for k in range(page.more.count())]
            link = next(t for t in texts if "in the air" in t.text() or "dans le vide" in t.text())
            link.linkActivated.emit("10.2")
            self.assertAlmostEqual(float(page.view.layers[page.slider.hi][0]), 10.2, places=2)
            w.ws._saved = w.ws._state()[0]
            w.close()


if __name__ == "__main__":
    unittest.main()
