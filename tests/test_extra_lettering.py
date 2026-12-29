"""Text on a part, personalised series."""
import unittest
from unittest import mock

import numpy as np
from extra_window import WindowCase, extras, shapes

from slicer import job
from slicer.project import Item, Project

lt = extras.ALL["lettering"]


def area(contours):
    return sum(float((p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]).sum()) / 2 for p in contours)


class Letters(WindowCase):
    def project(self, tri=None):
        p = Project()
        p.plates[0].items.append(Item("Plate", p.add_mesh(shapes.box(80, 30, 5) if tri is None else tri), [[110, 110]]))
        return p, p.plates[0]

    def test_solid(self):
        for text in ("O", "Bé8&", "Marine"):
            c = lt.outlines(text, lt.Style(size=10))
            tri = lt._relief.solid(c, 2.0)
            full = 2 * area(c)
            self.assertTrue(0.96 * full < shapes.volume(tri) < 1.01 * full, f"{text}: {shapes.volume(tri)} for {full}")      # the outlines of a letter overlap in some fonts
        ring = [np.array([(0, 0), (10, 0), (10, 10), (0, 10)], float), np.array([(3, 3), (3, 7), (7, 7), (7, 3)], float)]
        self.assertAlmostEqual(shapes.volume(lt._relief.solid(ring, 3.0)), 3 * 84, places=3)
        two = [ring[0], ring[0] + 5]                    # overlapping outlines count once in the caps
        caps = lt._relief.solid(two, 1.0)
        flat = caps[(caps[:, :, 2] > 0.999).all(1)]
        self.assertAlmostEqual(float(np.linalg.norm(np.cross(flat[:, 1] - flat[:, 0], flat[:, 2] - flat[:, 0]), axis=1).sum() / 2), 175, places=2)

    def test_engraved(self):
        p, plate = self.project()
        p.config["process"].update(infill_density=100.0, skirt_loops=0)
        plain = sum(job.slice_plate(p, plate).volumes.values())
        self.assertTrue(lt.put(p, plate, plate.items[0], "AB", lt.Style(size=12, depth=1.0)))
        self.assertEqual([i.kind for i in plate.items], ["part", "negative"])
        r = job.slice_plate(p, plate)
        self.assertAlmostEqual(r.height, 5.0, places=3)
        c = lt.outlines("AB", lt.Style(size=12))
        for z, cut in ((4.8, True), (3.8, False)):      # five layers of 0.2 mm
            m = r.moves[(r.moves[:, 9] < 9) & (abs(r.moves[:, 5] - z) < 0.05)]
            walls = np.hypot(m[:, 3] - m[:, 0], m[:, 4] - m[:, 1])[m[:, 9] == 0].sum()
            self.assertEqual(walls > 300, cut, z)
        self.assertAlmostEqual(plain - sum(r.volumes.values()), area(c) * 1.0, delta=0.12 * area(c))

    def test_relief(self):
        p, plate = self.project()
        plate.items[0].overrides["wall_count"] = 2
        lt.put(p, plate, plate.items[0], "AB", lt.Style(size=12, depth=1.2, relief=True, slot=0, x=10))
        item = plate.items[0]
        self.assertEqual((len(plate.items), item.overrides, [b[0] for b in item.bodies]), (1, {"wall_count": 2}, ["Plate", "AB"]))
        self.assertEqual(sum(b[1] for b in item.bodies), len(p.meshes[item.mesh]))
        np.testing.assert_allclose(p.size(item), [80, 30, 6.2], atol=1e-3)
        self.assertEqual(item.copies, [[110, 110]])
        self.assertAlmostEqual(job.slice_plate(p, plate).height, 6.2, places=3)
        plate.items[0].faces = b"\x01" * len(p.meshes[item.mesh])
        with self.assertRaisesRegex(ValueError, "painted"):
            lt.put(p, plate, plate.items[0], "C", lt.Style(relief=True))

    def test_place(self):
        p, plate = self.project(shapes.sphere(10))
        with self.assertRaisesRegex(ValueError, "not flat"):
            lt.put(p, plate, plate.items[0], "C", lt.Style())
        p, plate = self.project()
        self.assertFalse(lt.put(p, plate, plate.items[0], "A very long text", lt.Style(size=15)))
        self.assertTrue(lt.put(p, plate, plate.items[0], "A very long text", lt.Style(size=15, widest=70)))
        self.assertTrue(lt.put(p, plate, plate.items[0], "I", lt.Style(size=15, angle=90)))
        with self.assertRaises(ValueError):
            lt.put(p, plate, plate.items[0], " ", lt.Style())

    def test_one_plate_per_name(self):
        from ui.dialogs import Dialog
        w = self.w
        item = self.add(shapes.box(80, 30, 5), "Badge")
        item.copies = [[60.0, 60.0]]
        w.ws.commit()

        def fill(dlg):
            dlg.result_key = "put"
            if not dlg.error.text():                    # nothing typed: the window stays
                return
            self.assertEqual(dlg.error.text(), "Type a text")
            dlg.text.setPlainText("Ana\n\nBruno\n Chloé \n")
            dlg.each.switch.setChecked(True)
            dlg.fields["size"].setText("9")
        with mock.patch.object(Dialog, "exec", fill):
            w.letter()
        plates = w.ws.project.plates
        self.assertEqual([p.name for p in plates], ["Badge - Ana", "Badge - Bruno", "Badge - Chloé"])
        self.assertEqual([[i.name for i in p.items] for p in plates], [["Badge", "Ana"], ["Badge", "Bruno"], ["Badge", "Chloé"]])
        self.assertEqual(len({i.id for p in plates for i in p.items}), 6)
        self.assertEqual(len({p.id for p in plates}), 3)
        w.ws.undo()
        self.assertEqual(len(w.ws.project.plates), 1)


if __name__ == "__main__":
    unittest.main()
