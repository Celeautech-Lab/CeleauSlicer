"""Height of the part respected to the hundredth, instead of being rounded to a whole number of layers."""

TITLE = "Exact height"
TIP = "A 10.1 mm part comes out at 10.1 mm, not 10.0 or 10.2: the last four layers share the difference. For the tallest object of the plate. In the layer settings."
ASKED = "PrusaSlicer: guaranteed height of a part, whatever the layers"
ORDER = 22
GROUP = "quality"
PLUGIN = True

SETTINGS = (("process", "Quality", "Layers", [
    ("exact_height", "Exact height of the part", False, {"tip": "The last four layers become a little thinner or thicker, 12 % at most. When all the objects have the same layers, the tallest one decides. With one filament.", "per_object": True}),
]),)

FRENCH = """
Exact height => Hauteur exacte
A 10.1 mm part comes out at 10.1 mm, not 10.0 or 10.2: the last four layers share the difference. For the tallest object of the plate. In the layer settings. => Une pièce de 10,1 mm sort à 10,1 mm, pas 10,0 ni 10,2 : les quatre dernières couches se partagent l'écart. Pour l'objet le plus haut du plateau. Dans les réglages des couches.
Exact height of the part => Hauteur exacte de la pièce
The last four layers become a little thinner or thicker, 12 % at most. When all the objects have the same layers, the tallest one decides. With one filament. => Les quatre dernières couches deviennent un peu plus fines ou plus épaisses, 12 % au plus. Quand tous les objets ont les mêmes couches, c'est le plus haut qui décide. Avec un seul filament.
Exact height: not with several filaments => Hauteur exacte : pas avec plusieurs filaments
"""


def problems(project, plate) -> list[str]:
    on = len(project.filaments) > 1 and project.plate_config(plate)["exact_height"]
    return ["Exact height: not with several filaments"] if on else []
