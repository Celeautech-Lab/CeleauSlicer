"""An example that makes a part: a wedge, for a table that is not level. MIT License."""

import numpy as np

from celeau_plugin import number

ID = "wedge"
TITLE = "Made-to-measure wedge"
TIP = "Makes a wedge from its length, its width and its two heights. Menu More."
VERSION = "1.0"
AUTHOR = "CeleauTech"
LICENSE = "MIT"
API = 1

FRENCH = """
Made-to-measure wedge => Cale sur mesure
Makes a wedge from its length, its width and its two heights. Menu More. => Fait une cale à partir de sa longueur, de sa largeur et de ses deux hauteurs. Menu Plus.
Wedge… => Cale…
Wedge => Cale
Low end => Côté bas
High end => Côté haut
Add it => L'ajouter
"""

FIELDS = [number("length", "Length", 60, 5, 1000, "mm"), number("width", "Width", 30, 5, 1000, "mm"),
          number("low", "Low end", 1, 0.4, 500, "mm"), number("high", "High end", 10, 0.4, 500, "mm")]


def wedge(length, width, low, high):
    """12 triangles: the 8 corners of a box whose top is sloped."""
    c = np.array([[x, y, z] for x, top in ((0, low), (length, high)) for y in (0, width) for z in (0, top)], float)
    faces = ((0, 2, 6, 4), (1, 5, 7, 3), (0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6))
    return np.array([c[[a, b, d]] for a, b, d, e in faces] + [c[[a, d, e]] for a, b, d, e in faces])


def start(app):
    def make():
        kept = app.load()                                           # the last sizes, kept on this computer
        fields = [number(f.key, f.label, kept.get(f.key, f.default), f.low, f.high, f.unit) for f in FIELDS]
        size = app.form("Wedge", fields, "Add it")
        if size is not None:
            app.save(size)
            app.add_part(app.tr("Wedge"), wedge(**size))
    app.add_tool("Wedge…", make)
