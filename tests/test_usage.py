"""Simple mode: from what a part is for to its settings; settings given from one object to another."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]
import shapes  # noqa: E402
from slicer import eject, job, profiles, schema, usage  # noqa: E402
from slicer.project import Item, Project  # noqa: E402


def plate_of(*parts, filament="Generic PLA", nozzle=0.4):
    p = Project({"printer": profiles.printer("klipper", "direct", bed_x=220, bed_y=220, bed_z=250, nozzle_diameter=nozzle), "filament": profiles.get("filament", filament)})
    plate = p.plates[0]
    for n, tri in enumerate(parts):
        plate.items.append(Item(f"P{n}", p.add_mesh(tri), [[0.0, 0.0]]))
    p.arrange(plate)
    return p, plate


def shape_of(p, item):
    return usage.look(p.geometry(item), *eject.footprint(p, item))


def table():
    """A top on one leg: most of it hangs in the air; upside down, nothing does."""
    return np.concatenate([shapes.box(8, 8, 15), shapes.box(40, 40, 4) + [0, 0, 15]])


def bowl():
    """Square pot, open at the top."""
    a, t, h = 40.0, 3.0, 30.0
    walls = [shapes.box(a, t, h) + [0, (a - t) / 2, 0], shapes.box(a, t, h) - [0, (a - t) / 2, 0],
             shapes.box(t, a, h) + [(a - t) / 2, 0, 0], shapes.box(t, a, h) - [(a - t) / 2, 0, 0]]
    return np.concatenate([shapes.box(a, a, t), *walls])


class Uses(unittest.TestCase):
    def decide(self, use, tri, **kw):
        p, plate = plate_of(tri, **kw)
        item = plate.items[0]
        return p, plate, item, usage.decide(p, plate, item, use, shape_of(p, item))

    def test_every_use_gives_settings_that_exist_and_print(self):
        for use in usage.USES:
            for nozzle in (0.25, 0.4, 0.8):
                p, plate, item, d = self.decide(use, shapes.box(20, 20, 8), nozzle=nozzle)
                for k, v in d.values.items():
                    self.assertTrue(schema.BY_KEY[k].per_object, k)
                    self.assertEqual(schema.coerce(k, v), v, (use, nozzle, k))
                self.assertLessEqual(d.values["layer_height"], 0.75 * nozzle + 1e-9)
                self.assertGreaterEqual(d.values["wall_count"], 2)
                self.assertTrue(all(what and why for what, why in d.why))
                usage.apply(item, d, use)
                self.assertGreater(job.slice_plate(p, plate).time_s, 0)

    def test_the_uses_differ_the_way_they_say(self):
        out = {}
        for use in usage.USES:
            p, plate, item, d = self.decide(use, shapes.box(40, 30, 20))
            usage.apply(item, d, use)
            r = job.slice_plate(p, plate)
            out[use] = (r.time_s, float(np.sum(r.filament_mm)))
        self.assertEqual(min(out, key=lambda u: out[u][0]), "draft")
        self.assertEqual(max(out, key=lambda u: out[u][1]), "full")
        self.assertGreater(out["strong"][1], 1.3 * out["daily"][1])
        self.assertGreater(out["display"][0], out["draft"][0])
        solid = 40 * 30 * 20 / (np.pi / 4 * 1.75 ** 2)                           # a full block is full
        self.assertAlmostEqual(out["full"][1] / solid, 1, delta=0.05)

    def test_supports_come_from_the_shape(self):
        for use in ("display", "strong"):
            self.assertFalse(self.decide(use, shapes.box(20, 20, 20))[3].values["support_enable"])
            self.assertTrue(self.decide(use, table())[3].values["support_enable"])
        p, plate = plate_of(table())
        item = plate.items[0]
        other = usage.turned(p, item)
        d = usage.decide(p, plate, item, "daily", shape_of(p, item), shape_of(p, other))
        self.assertTrue(d.turn)                                                  # upside down, it needs none
        self.assertNotEqual(usage.key_of(p, item), usage.key_of(p, other))
        moved = Item("again", item.mesh, [[30.0, 10.0]])
        self.assertEqual(usage.key_of(p, item), usage.key_of(p, moved))          # its place does not matter

    def test_brim_comes_from_the_material_and_the_foot(self):
        self.assertEqual(self.decide("daily", shapes.box(60, 40, 10))[3].values["brim_width"], 0)
        self.assertGreater(self.decide("daily", shapes.box(60, 40, 10), filament="Generic ABS")[3].values["brim_width"], 0)
        self.assertGreater(self.decide("daily", shapes.box(5, 5, 60))[3].values["brim_width"], 0)

    def test_material(self):
        slow, usual = (self.decide("daily", shapes.box(20, 20, 8), filament=f)[3].values["outer_wall_speed"] for f in ("Generic TPU", "Generic PLA"))
        self.assertLess(slow, usual)
        self.assertEqual([usage.material({"filament_type": t}) for t in ("PA-CF", "petg", "PLA Silk", "ABS_GF")], ["PA", "PETG", "PLA", "ABS"])

    def test_a_container_is_a_vase_only_when_it_is_modelled_full(self):
        block = self.decide("container", shapes.cylinder(20, 40))[3]
        self.assertTrue(block.values["spiral_vase"])
        real = self.decide("container", bowl())[3]
        self.assertFalse(real.values["spiral_vase"])
        self.assertGreaterEqual(real.values["wall_count"], 4)
        p, plate = plate_of(shapes.cylinder(20, 40), shapes.box(20, 20, 8))      # a vase is alone on its plate
        two = usage.decide(p, plate, plate.items[0], "container", shape_of(p, plate.items[0]))
        self.assertFalse(two.values["spiral_vase"])
        self.assertTrue(any("vase" in a for a in two.advice))

    def test_what_was_written_can_be_taken_back(self):
        p, plate, item, d = self.decide("strong", shapes.box(20, 20, 8))
        item.overrides = {"seam_position": "rear"}
        usage.apply(item, d, "strong")
        self.assertFalse(usage.changed(item))
        again = usage.decide(p, plate, item, "draft", shape_of(p, item))
        usage.apply(item, again, "draft")
        self.assertEqual(item.overrides, {"seam_position": "rear", **again.values})
        item.overrides["wall_count"] = 9
        self.assertTrue(usage.changed(item))
        usage.clear(item)
        self.assertEqual((item.use, item.auto, item.overrides), ("", {}, {"seam_position": "rear", "wall_count": 9}))   # what was set by hand stays

    def test_a_part_follows_its_use_in_the_file(self):
        p, plate, item, d = self.decide("strong", shapes.box(20, 20, 8))
        usage.apply(item, d, "strong")
        with tempfile.TemporaryDirectory() as tmp:
            p.save(Path(tmp) / "a.celeau")
            back = Project.load(Path(tmp) / "a.celeau").plates[0].items[0]
        self.assertEqual((back.use, back.auto, back.overrides), ("strong", item.auto, item.overrides))

    def test_an_own_profile_is_a_use(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict("os.environ", {k: tmp for k in ("XDG_CONFIG_HOME", "APPDATA", "HOME")}):
            profiles.save(profiles.OBJECT, "Crochets", {"wall_count": 7, "infill_density": 55.0, "bed_x": 3, "nonsense": 1})
            self.assertEqual(profiles.get(profiles.OBJECT, "Crochets"), {"wall_count": 7, "infill_density": 55.0})
            use = usage.PROFILE + "Crochets"
            self.assertTrue(usage.known(use))
            d = self.decide(use, table())[3]
            self.assertEqual(d.values["wall_count"], 7)
            self.assertTrue(d.values["support_enable"])                          # not in the profile: the shape says
            profiles.save(profiles.OBJECT, "Crochets", {"wall_count": 7, "support_enable": False})
            self.assertFalse(self.decide(use, table())[3].values["support_enable"])
            profiles.delete(profiles.OBJECT, "Crochets")
            self.assertFalse(usage.known(use))


class Giving(unittest.TestCase):
    """Copy of the settings from one object to another."""

    def test_the_other_prints_the_same_way(self):
        p, plate = plate_of(shapes.box(20, 20, 8), shapes.box(20, 20, 8))
        a, b = plate.items
        plate.overrides = {"wall_count": 5, "infill_pattern": "grid"}
        a.overrides = {"wall_count": 2, "layer_height": 0.12, "stacked": True}
        b.overrides = {"infill_density": 80.0}
        p.give_settings(p.own_settings(plate, a), plate, b)
        self.assertEqual(p.item_config(plate, a) | {"stacked": 0}, p.item_config(plate, b) | {"stacked": 0})
        self.assertNotIn("stacked", b.overrides)
        self.assertNotIn("infill_density", b.overrides)

    def test_on_another_plate_the_settings_of_that_plate_do_not_mix_in(self):
        p, plate = plate_of(shapes.box(20, 20, 8))
        a = plate.items[0]
        a.overrides = {"wall_count": 2}
        other = p.add_plate("B") if hasattr(p, "add_plate") else type(plate)("B")
        if other not in p.plates:
            p.plates.append(other)
        other.items.append(b := Item("b", a.mesh, [[50.0, 50.0]]))
        other.overrides = {"infill_density": 90.0, "wall_count": 6}
        p.give_settings(p.own_settings(plate, a), other, b)
        self.assertEqual(p.item_config(plate, a), p.item_config(other, b))

    def test_what_comes_from_the_clipboard_is_checked(self):
        p, plate = plate_of(shapes.box(20, 20, 8))
        a = plate.items[0]
        a.use, a.auto = "strong", {"wall_count": 3}
        p.give_settings({"wall_count": "x", "infill_density": 30, "bed_x": 5, "rubbish": 1, "infill_filament": 4}, plate, a)
        self.assertEqual(a.overrides, {"infill_density": 30.0})                  # only one filament here
        self.assertEqual((a.use, a.auto), ("", {}))


if __name__ == "__main__":
    unittest.main()
