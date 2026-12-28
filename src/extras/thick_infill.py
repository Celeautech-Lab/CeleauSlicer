"""Infill printed once for several layers, in thicker lines: fewer passes, the same plastic."""

from __future__ import annotations

TITLE = "Infill every few layers"
TIP = "Thin layers for the walls, thick ones for the infill: it is printed once for two layers or more, with as much plastic. Saves time with fine layers or a large nozzle. In the infill settings."
ASKED = "Own need; “Combine infill every” in PrusaSlicer, “Infill combination” in OrcaSlicer and Bambu Studio"
ORDER = 11
GROUP = "strength"
PLUGIN = True

SETTINGS = (("process", "Strength", "Infill", [
    ("infill_every", "Printed every", 1, {"per_object": True, "unit": "layers", "lo": 1, "hi": 10, "tip": "2: the infill of two layers in one pass, twice as thick. Walls, tops and bottoms keep their layers."}),
    ("infill_thickest", "Thickest infill line", 80.0, {"per_object": True, "advanced": True, "unit": "% of the nozzle", "lo": 30, "hi": 100,
                                                      "tip": "Above 80 %, a line is hardly pressed on the one below and holds less. The number of layers is reduced to stay under it."}),
]),)

FRENCH = """
Infill every few layers => Remplissage toutes les deux couches ou plus
Thin layers for the walls, thick ones for the infill: it is printed once for two layers or more, with as much plastic. Saves time with fine layers or a large nozzle. In the infill settings. => Couches fines pour les parois, épaisses pour le remplissage : il est imprimé une fois pour deux couches ou plus, avec autant de plastique. Fait gagner du temps avec des couches fines ou une grosse buse. Dans les réglages de remplissage.
Printed every => Imprimé toutes les
layers => couches
2: the infill of two layers in one pass, twice as thick. Walls, tops and bottoms keep their layers. => 2 : le remplissage de deux couches en un passage, deux fois plus épais. Parois, dessus et dessous gardent leurs couches.
Thickest infill line => Ligne de remplissage la plus épaisse
% of the nozzle => % de la buse
Above 80 %, a line is hardly pressed on the one below and holds less. The number of layers is reduced to stay under it. => Au-dessus de 80 %, une ligne est à peine écrasée sur celle du dessous et tient moins bien. Le nombre de couches est réduit pour rester en dessous.
Infill every {0} layers: not combined, {1} mm would be thicker than {2} mm, {3} % of the nozzle. Use thinner layers, or a larger nozzle => Remplissage toutes les {0} couches : non combiné, {1} mm dépasserait {2} mm, {3} % de la buse. Prenez des couches plus fines, ou une buse plus grosse
Infill every {0} layers: only {1} at once, to stay under {2} mm => Remplissage toutes les {0} couches : seulement {1} à la fois, pour rester sous {2} mm
"""


def facts(project, plate, _result) -> list[str]:
    """What is really combined: the thickness decides."""
    out = []
    for item in plate.items:
        if item.kind != "part":
            continue
        c = project.item_config(plate, item)
        n, h, most = int(c["infill_every"]), c["layer_height"], c["infill_thickest"] / 100 * c["nozzle_diameter"]
        if n < 2 or not 0 < c["infill_density"] < 100 or c["adaptive_layers"] or c["spiral_vase"] or c.get("tree_infill"):
            continue
        fits = int(most / h + 1e-6)
        if fits < 2:
            out.append(f"Infill every {n} layers: not combined, {2 * h:g} mm would be thicker than {most:g} mm, {c['infill_thickest']:g} % of the nozzle. Use thinner layers, or a larger nozzle")
        elif fits < n:
            out.append(f"Infill every {n} layers: only {fits} at once, to stay under {most:g} mm")
    return list(dict.fromkeys(out))
