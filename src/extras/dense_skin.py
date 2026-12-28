"""Infill denser where it works most: along the walls and under the top surfaces."""

TITLE = "Denser infill near the surfaces"
TIP = "A light infill in the middle, a denser one along the walls or under the top surfaces: a part that bends works mostly near its skin, and a roof needs support close under it. In the infill settings."
ASKED = "PrusaSlicer #3513, Cura #6954"
ORDER = 10
GROUP = "strength"
PLUGIN = True

_P = {"per_object": True}
SETTINGS = (("process", "Strength", "Denser infill near the surfaces", [
    ("dense_walls", "Along the walls, over", 0.0, {"unit": "mm", "lo": 0, "hi": 500, "tip": "Width of the denser band. 0 = none.", **_P}),
    ("dense_top", "Under the top surfaces, over", 0.0, {"unit": "mm", "lo": 0, "hi": 500, "tip": "Height of the denser zone. 0 = none.", **_P}),
    ("dense_density", "Density there", 30.0, {"unit": "%", "lo": 1, "hi": 100, "tip": "Twice or three times the normal density keeps the lines aligned, except with the gyroid.", **_P}),
]),)

FRENCH = """
Denser infill near the surfaces => Remplissage plus dense près des surfaces
A light infill in the middle, a denser one along the walls or under the top surfaces: a part that bends works mostly near its skin, and a roof needs support close under it. In the infill settings. => Un remplissage léger au milieu, plus dense le long des parois ou sous les faces supérieures : une pièce fléchie travaille surtout près de sa peau, et un toit a besoin d'appuis juste dessous. Dans les réglages de remplissage.
Along the walls, over => Le long des parois, sur
Width of the denser band. 0 = none. => Largeur de la bande plus dense. 0 = aucune.
Under the top surfaces, over => Sous les faces supérieures, sur
Height of the denser zone. 0 = none. => Hauteur de la zone plus dense. 0 = aucune.
Density there => Densité à cet endroit
Twice or three times the normal density keeps the lines aligned, except with the gyroid. => Le double ou le triple de la densité normale garde les lignes alignées, sauf avec le gyroïde.
"""
