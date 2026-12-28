"""The nozzle never goes through what is already printed, whatever the features that are on."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]
import shapes  # noqa: E402

from slicer import engine, job, schema  # noqa: E402
from slicer.project import Item, Project  # noqa: E402

class Collisions(unittest.TestCase):
    PARTS = {"cup": lambda: shapes.lathe([(0, 0), (8, 0), (11, 7), (9.4, 7), (7, 1.4), (0, 1.4)], 48),
             "steps": lambda: shapes.join(shapes.box(18, 14, 3), shapes.box(8, 14, 3, at=(-5, 0, 3)))}
    WAYS = {"plain": {}, "supports": {"support_enable": True}, "bricks": {"brick_layers": True, "wall_count": 4}, "bevelled seam": {"scarf_seam": True, "scarf_length": 8.0},
            "trees": {"tree_infill": True}, "thick infill": {"infill_every": 3, "layer_height": 0.1}, "one by one": {"one_by_one": True}, "exact": {"exact_height": True, "adaptive_layers": True},
            "all": {"brick_layers": True, "scarf_seam": True, "tree_infill": True, "exact_height": True, "overhang_gradual": True, "draft_shield": True, "brim_ears": True, "brim_width": 3.0},
            "rough": {"fuzzy_skin": True, "scarf_seam": True}}

    def test_nothing_is_hit(self):
        for way, settings in self.WAYS.items():
            for hop in ("straight", "slope"):
                known = {k: v for k, v in settings.items() if k in schema.BY_KEY}
                if len(known) < len(settings) and way != "all":
                    continue                            # a feature of src/extras that was removed
                with self.subTest(way, hop=hop):
                    p = Project()
                    p.config["printer"].update({k: v for k, v in {"z_hop_type": hop, "head_radius": 10.0, "head_height": 100.0}.items() if k in schema.BY_KEY})
                    p.config["process"].update(known)
                    for n, make in self.PARTS.items():
                        p.plates[0].items.append(Item(n, p.add_mesh(make()), [[0, 0]]))
                    self.assertTrue(p.arrange(p.plates[0], 24))
                    r = job.slice_plate(p, p.plates[0])
                    self.assertEqual(engine.hits(r.moves, 220, 220)[0], 0)
                    self.assertFalse([n for n in r.notes if n[0] == "hit"])

    def test_the_check_sees_a_collision(self):
        line = [50, 50, 1, 60, 50, 1, 0.42, 0.2, 50, 0, 0, 1, 1]
        lower = [[60, 50, 1, 55, 40, 0.5, 0, 0, 100, 13, 0, 1, 0], [55, 40, 0.5, 55, 60, 0.5, 0, 0, 100, 13, 0, 1, 0]]
        above = [[60, 50, 1, 55, 40, 1.2, 0, 0, 100, 13, 0, 1, 0], [55, 40, 1.2, 55, 60, 1.2, 0, 0, 100, 13, 0, 1, 0]]
        n, depth, k = engine.hits(np.array([line, *lower], np.float32), 220, 220)
        self.assertEqual((n, round(depth, 3), k), (1, 0.5, 2))
        self.assertEqual(engine.hits(np.array([line, *above], np.float32), 220, 220)[0], 0)
        self.assertEqual(engine.hits(np.zeros((0, 13), np.float32), 220, 220)[0], 0)


if __name__ == "__main__":
    unittest.main()
