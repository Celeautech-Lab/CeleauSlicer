"""Stacked copies."""
import json
import unittest
from unittest import mock

import numpy as np
from extra_window import WindowCase, extras, shapes

from slicer import job
from slicer.project import Item, Project

st = extras.ALL["stack"]


def project(tri, first=0.2, layer=0.2, **settings):
    p = Project()
    p.config["process"].update({"skirt_loops": 0, "first_layer_height": first, "layer_height": layer, "infill_density": 20.0, **settings})
    p.plates[0].items.append(Item("Coaster", p.add_mesh(tri), [[110, 110]]))
    return p, p.plates[0]


def printed(r):
    """[(top of the layer, length printed)]"""
    return [(round(float(z), 3), float(np.hypot(m[:, 3] - m[:, 0], m[:, 4] - m[:, 1])[m[:, 9] < 13].sum())) for z, _h, _t, a, b in r.layers for m in [r.moves[int(a):int(b)]]]


class Stack(unittest.TestCase):
    def test_one_empty_layer_between_identical_copies(self):
        """Whatever the height of the part, and with a first layer of its own."""
        for height, first, layer in ((3.0, 0.2, 0.2), (3.07, 0.2, 0.2), (2.93, 0.28, 0.2), (2.0, 0.2, 0.28)):
            with self.subTest(height, first=first, layer=layer):
                p, plate = project(shapes.cylinder(20, height, 60), first, layer)
                one = job.slice_plate(p, plate)
                st.stack(p, plate, plate.items[0], 4)
                r = job.slice_plate(p, plate)
                rows = printed(r)
                empty = [k for k, (_z, n) in enumerate(rows) if n == 0]
                self.assertEqual(len(empty), 3)
                step = empty[1] - empty[0]
                self.assertEqual(empty[2] - empty[1], step)
                self.assertEqual(len(rows), empty[2] + step)
                self.assertAlmostEqual(empty[0], len(one.layers))
                got = sum(v for k, v in r.volumes.items())
                self.assertAlmostEqual(got, 4 * sum(one.volumes.values()), delta=0.09 * got)
                self.assertEqual([n for n in r.notes if n[0] in ("float", "hang", "hit")], [])
                self.assertEqual(p.problems(plate), [])

    def test_tops_and_bottoms_are_closed(self):
        p, plate = project(shapes.box(30, 30, 4))
        st.stack(p, plate, plate.items[0], 3, iron=True)
        r = job.slice_plate(p, plate)
        self.assertGreater(r.volumes["Ironing"], 0)
        gap = next(k for k, (_z, n) in enumerate(printed(r)) if n == 0)
        for k, roles in ((gap - 1, {4}), (gap + 1, {5})):          # top surface, then a layer laid like a bridge
            a, b = (int(v) for v in r.layers[k, 3:5])
            m = r.moves[a:b]
            inside = m[np.isin(m[:, 9], (3, 4, 5, 6))]
            self.assertTrue(roles <= set(inside[:, 9].astype(int)), (k, set(inside[:, 9])))
            self.assertNotIn(6, set(inside[:, 9].astype(int)))     # no open infill there

    def test_refused(self):
        p, plate = project(shapes.lathe([(0, 0), (20, 0), (5, 10), (0, 10)], 60))
        with self.assertRaisesRegex(ValueError, "9[34] % of its underside"):
            st.stack(p, plate, plate.items[0], 2)
        with self.assertRaisesRegex(ValueError, "does not lie flat"):
            q, other = project(shapes.sphere(10))
            st.stack(q, other, other.items[0], 2)
        p, plate = project(shapes.box(30, 30, 40))
        with self.assertRaisesRegex(ValueError, "At most 6 copies"):
            st.stack(p, plate, plate.items[0], 9)
        p.config["process"]["adaptive_layers"] = True
        with self.assertRaisesRegex(ValueError, "Adaptive"):
            st.stack(p, plate, plate.items[0], 2)

    def test_layer_height_changed_afterwards(self):
        p, plate = project(shapes.box(30, 30, 3))
        st.stack(p, plate, plate.items[0], 2)
        self.assertEqual(json.loads(plate.items[0].overrides["stacked"]), [0.2, 0.2, 2])
        self.assertEqual(p.problems(plate), [])
        p.config["process"]["layer_height"] = 0.16
        self.assertIn("stack them again", p.problems(plate)[0])

    def test_filaments_are_kept(self):
        base = shapes.box(20, 20, 3)
        p, plate = project(np.concatenate([base, shapes.box(20, 20, 1, at=(0, 0, 3))]))
        plate.items[0].bodies = [["low", len(base), 0], ["high", len(base), 1]]
        new, _at = st.stack(p, plate, plate.items[0], 3)
        self.assertEqual([b[2] for b in new.bodies], [0, 1] * 3)
        self.assertEqual(sum(b[1] for b in new.bodies), len(p.meshes[new.mesh]))


class Window(WindowCase):
    def test_dialog(self):
        from ui.dialogs import Dialog
        self.add(shapes.box(30, 30, 3))

        def use(dlg):
            if dlg.error.text() == "":
                dlg.fields[0].setText("1")
            else:
                dlg.fields[0].setText("5")
            dlg.result_key = "stack"
        with mock.patch.object(Dialog, "exec", use):
            self.w.stack_copies()
        item = self.w.ws.plate.items[0]
        self.assertEqual(item.name, "Part ×5")
        self.assertAlmostEqual(float(self.w.ws.project.size(item)[2]), 15.8, places=2)
        self.assertEqual(self.messages[-1], "5 copies stacked, 15.8 mm high")
        self.slice()
        self.w.ws.undo()
        self.assertEqual(self.w.ws.plate.items[0].name, "Part")


if __name__ == "__main__":
    unittest.main()
