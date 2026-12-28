"""Layers of an object that alternate between two filaments."""

TITLE = "Layers of two colors in turn"
TIP = "Alternates the layers of two filaments in an object: from a distance, the eye sees a color between both. In the settings of the filaments."
ASKED = "Mixed colors by alternating layers, new in the recent multi-material slicers"
ORDER = 41
GROUP = "quality"
PLUGIN = True
SLOTS = ("mix_filament",)

SETTINGS = (("process", "Multi", "Layers in turn", [
    ("mix_filament", "Alternate with", 0, {"lo": 0, "hi": 16, "per_object": True, "tip": "Number of the filament that takes turns with the one of the object. 0 = none. One filament change per turn: purge and duration grow a lot, look at them before printing."}),
    ("mix_own_layers", "Layers of the object's filament", 1, {"lo": 1, "hi": 100, "per_object": True}),
    ("mix_other_layers", "Layers of the other one", 1, {"lo": 1, "hi": 100, "per_object": True}),
]),)

FRENCH = """
Layers of two colors in turn => Couches de deux couleurs en alternance
Alternates the layers of two filaments in an object: from a distance, the eye sees a color between both. In the settings of the filaments. => Alterne les couches de deux filaments dans un objet : de loin, l'œil voit une couleur entre les deux. Dans les réglages des filaments.
Layers in turn => Couches en alternance
Alternate with => Alterner avec
Number of the filament that takes turns with the one of the object. 0 = none. One filament change per turn: purge and duration grow a lot, look at them before printing. => Numéro du filament qui alterne avec celui de l'objet. 0 = aucun. Un changement de filament par tour : la purge et la durée augmentent beaucoup, regardez-les avant d'imprimer.
Layers of the object's filament => Couches du filament de l'objet
Layers of the other one => Couches de l'autre
The open series has several filaments => La série ouverte a plusieurs filaments
"""


def suits(seen: dict) -> str | None:
    return "The open series has several filaments" if seen["filaments"] > 1 else None
