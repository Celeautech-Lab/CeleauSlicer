"""Parts of several filaments, for the tests of the features."""
import numpy as np
from test_multi import Multi, box

from slicer import engine, job

PART = engine.ROLES.index("Support")
tools = Multi()                                  # its way to make parts, not its tests


def cut(*bodies, project=None, **process):
    p = project or tools.project(process=process)
    tools.part(p, *bodies)
    tools.assertTrue(p.arrange(p.plates[0]))
    tools.assertEqual(p.problems(p.plates[0]), [])
    m = job.slice_plate(p, p.plates[0]).moves
    m = m[m[:, 9] < PART]
    length = np.hypot(m[:, 3] - m[:, 0], m[:, 4] - m[:, 1])
    return m, length * m[:, 6] * m[:, 7]
