"""Settings zone: a volume that gives other settings to what it crosses."""
import unittest

import numpy as np
from extra_window import WindowCase, extras, shapes

from slicer import job, schema
from slicer.project import Item, Project

zone = extras.ALL["settings_zone"]


def project(own=None, size=14.0, at=(110, 110), z=0.0, tri=None, **settings):
    p = Project()
    p.config["process"].update({"skirt_loops": 0, **settings})
    p.plates[0].items.append(Item("a", p.add_mesh(shapes.box(30, 30, 12) if tri is None else tri), [[110, 110]]))
    if own is not None:
        v = Item("Z", p.add_mesh(shapes.box(size, size, size)), [list(at)], kind="settings", z=z)
        v.overrides.update(own)
        p.plates[0].items.append(v)
    return p


def sliced(*args, **kw):
    p = project(*args, **kw)
    return job.slice_plate(p, p.plates[0])


def lengths(r, role, z0=0.0, z1=99.0):
    """Length printed inside and outside of the 14 mm square in the middle."""
    m = r.moves[(r.moves[:, 9] == role) & (r.moves[:, 5] > z0) & (r.moves[:, 5] < z1)]
    x, y = (m[:, 0] + m[:, 3]) / 2 - 110, (m[:, 1] + m[:, 4]) / 2 - 110
    inside = (abs(x) < 7) & (abs(y) < 7)
    n = np.hypot(m[:, 3] - m[:, 0], m[:, 4] - m[:, 1])
    return float(n[inside].sum()), float(n[~inside].sum())


class Zone(unittest.TestCase):
    def test_only_inside(self):
        a, b = sliced(infill_density=10.0), sliced({"infill_density": 60.0, "infill_speed": 33.0}, size=14.0, infill_density=10.0)
        ain, aout = lengths(a, 6)
        bin_, bout = lengths(b, 6)
        self.assertGreater(bin_, 3 * ain)
        self.assertTrue(0.8 * aout < bout < aout)               # the walls around the zone take some room
        m = b.moves[b.moves[:, 9] == 6]
        x, y = (m[:, 0] + m[:, 3]) / 2 - 110, (m[:, 1] + m[:, 4]) / 2 - 110
        inside = (abs(x) < 6) & (abs(y) < 6)
        self.assertAlmostEqual(float(m[inside, 8].max()), 33.0, places=3)
        self.assertGreater(float(m[~inside, 8].min()), 33.5)

    def test_height_of_the_zone(self):
        a, b = sliced(infill_density=10.0), sliced({"wall_count": 6}, size=5.0, z=4.0, infill_density=10.0)
        self.assertAlmostEqual(lengths(a, 1, 0, 3.9)[0], lengths(b, 1, 0, 3.9)[0], delta=0.1)
        self.assertAlmostEqual(lengths(a, 1, 9.3)[0], lengths(b, 1, 9.3)[0], delta=0.1)
        self.assertGreater(lengths(b, 1, 5, 8)[0], 100)

    def test_nothing_lost_nothing_twice(self):
        """Full infill: the same plastic with or without a zone, wherever it crosses the part."""
        solid = {"infill_density": 100.0}
        plain = sliced(**solid).filament_mm
        for at, z in (((110, 110), 0.0), ((125, 118), 3.0), ((96, 96), -5.0)):
            for own in ({"wall_count": 5}, {"wall_count": 1}):
                self.assertAlmostEqual(sliced(own, at=at, z=z, **solid).filament_mm, plain, delta=0.012 * plain)

    def test_a_zone_over_the_whole_part_is_the_setting_of_the_part(self):
        part = shapes.lathe([(6, 0), (14, 12)])
        for own in ({"wall_count": 5}, {"infill_pattern": "grid"}, {"top_layers": 9}, {"overhang_speed": 9.0}, {"scarf_seam": True}, {"outer_wall_width": 0.6}):
            a, b = sliced(tri=part, **own), sliced(own, size=40.0, tri=part)
            self.assertAlmostEqual(a.filament_mm, b.filament_mm, delta=0.002 * a.filament_mm, msg=str(own))
            self.assertAlmostEqual(a.time_s, b.time_s, delta=0.002 * a.time_s, msg=str(own))
            self.assertNotAlmostEqual(sliced(tri=part).time_s, b.time_s, places=1, msg=str(own))

    def test_nothing_to_change_changes_nothing(self):
        self.assertEqual(sliced().body, sliced({}).body)
        self.assertEqual(sliced().body, sliced({"wall_count": schema.defaults()["wall_count"]}).body)
        self.assertEqual(sliced().body, sliced({"support_enable": True, "spiral_vase": True}).body)

    def test_problems(self):
        def said(p):
            return zone.problems(p, p.plates[0])
        self.assertEqual(said(project({"wall_count": 5})), [])
        self.assertIn("changes nothing", said(project({}))[0])
        self.assertIn("crosses no part", said(project({"wall_count": 5}, at=(30, 30)))[0])
        self.assertIn("spiral vase", said(project({"wall_count": 5}, spiral_vase=True))[0])
        self.assertEqual(said(project()), [])

    def test_file(self):
        import json
        import tempfile
        import zipfile
        from pathlib import Path
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        file = Path(folder.name) / "a.celeau"
        project({"wall_count": 5}).save(file)
        again = Project.load(file)
        self.assertEqual([(i.kind, i.overrides) for i in again.plates[0].items], [("part", {}), ("settings", {"wall_count": 5})])
        # An older application says that the file is too recent instead of printing the zone as a part.
        from slicer.project import FORMAT_VERSION
        with zipfile.ZipFile(file) as z:
            name = next(n for n in z.namelist() if n.endswith(".json"))
            self.assertGreater(json.loads(z.read(name))["version"], FORMAT_VERSION)


class Window(WindowCase):
    def test_add_and_change(self):
        self.add(shapes.box(30, 30, 12))
        page, ws = self.w.prepare_page, self.w.ws
        item = ws.add_volume("cube", "settings")
        panel = page.editors["object"]
        ws.set_value("object", "wall_count", 6)
        self.app.processEvents()
        self.assertEqual(item.overrides, {"wall_count": 6})

        def seen(key):
            panel.search.setText(key.replace("_", " "))
            return not panel.rows[key][1].isHidden()
        self.assertTrue(seen("wall_count"))
        self.assertFalse(seen("support_enable"))
        self.assertFalse(seen("spiral_vase"))
        ws.selection = {(ws.plate.items[0].id, 0)}
        ws.selection_changed.emit()
        self.app.processEvents()
        self.assertTrue(seen("support_enable"))
        self.slice()


if __name__ == "__main__":
    unittest.main()
