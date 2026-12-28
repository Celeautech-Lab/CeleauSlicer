"""Bars of one material crossed with bars of the other, around the border between two filaments."""

TITLE = "Interlocking of two materials"
TIP = "Two materials that do not stick to each other hold by their shape: around their border, bars of one cross bars of the other, inside the part. In the settings of the filaments, with several filaments."
ASKED = "Interlocking beams of Cura and OrcaSlicer, PrusaSlicer interlocking perimeters; TPU on PLA is the usual request"
ORDER = 40
GROUP = "strength"
PLUGIN = True

SETTINGS = (("process", "Multi", "Between two materials", [
    ("interlock", "Interlock the materials", False, {"per_object": True, "tip": "For two filaments that do not weld together, TPU and PLA for example. Nothing is visible: the walls, the top and the bottom stay as they are, so a part thinner than its walls gets none. Every layer near the border then needs both filaments."}),
    ("interlock_width", "Width of the bars", 0.8, {"unit": "mm", "lo": 0.2, "hi": 50, "per_object": True, "advanced": True, "tip": "Their height as well. Two lines at least."}),
    ("interlock_depth", "Depth on each side of the border", 1.6, {"unit": "mm", "lo": 0.2, "hi": 100, "per_object": True, "advanced": True, "tip": "Twice the width at least, so that the bars cross."}),
]),)

FRENCH = """
Interlocking of two materials => Imbrication de deux matières
Two materials that do not stick to each other hold by their shape: around their border, bars of one cross bars of the other, inside the part. In the settings of the filaments, with several filaments. => Deux matières qui ne collent pas ensemble tiennent par leur forme : autour de leur frontière, des barres de l'une croisent des barres de l'autre, dans la pièce. Dans les réglages des filaments, avec plusieurs filaments.
Between two materials => Entre deux matières
Interlock the materials => Imbriquer les matières
For two filaments that do not weld together, TPU and PLA for example. Nothing is visible: the walls, the top and the bottom stay as they are, so a part thinner than its walls gets none. Every layer near the border then needs both filaments. => Pour deux filaments qui ne se soudent pas, TPU et PLA par exemple. Rien n'est visible : les parois, le dessus et le dessous restent tels quels, donc une pièce plus fine que ses parois n'en a pas. Chaque couche proche de la frontière demande alors les deux filaments.
Width of the bars => Largeur des barres
Their height as well. Two lines at least. => Leur hauteur aussi. Deux lignes au moins.
Depth on each side of the border => Profondeur de chaque côté de la frontière
Twice the width at least, so that the bars cross. => Deux fois la largeur au moins, pour que les barres se croisent.
The open series has several filaments => La série ouverte a plusieurs filaments
"""


def suits(seen: dict) -> str | None:
    return "The open series has several filaments" if seen["filaments"] > 1 else None
