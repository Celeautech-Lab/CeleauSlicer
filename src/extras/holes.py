"""Holes at their size: printed holes come out too small, their correction is not the one of the outside."""

TITLE = "Size of the holes"
TIP = "Widens the holes alone, without touching the outside of the part, and only up to a diameter you choose. Print a plate with holes, measure them, enter what is missing. In the precision settings."
ASKED = "Standard in Bambu Studio and OrcaSlicer (X-Y hole compensation)"
ORDER = 21
GROUP = "quality"

_P = {"per_object": True}
SETTINGS = (("process", "Quality", "Precision", [
    ("hole_compensation", "Widen the holes by", 0.0, {"unit": "mm", "lo": -1, "hi": 1, "tip": "On the diameter. Vertical holes only: what is missing between the model and the calliper.", **_P}),
    ("hole_max", "Holes up to", 0.0, {"unit": "mm", "lo": 0, "hi": 1000, "tip": "Diameter of the largest hole that is widened. 0 = all of them.", **_P}),
]),)

FRENCH = """
Size of the holes => Trous à la cote
Widens the holes alone, without touching the outside of the part, and only up to a diameter you choose. Print a plate with holes, measure them, enter what is missing. In the precision settings. => Agrandit les trous seuls, sans toucher l'extérieur de la pièce, et seulement jusqu'au diamètre choisi. Imprimez une plaque percée, mesurez, entrez ce qui manque. Dans les réglages de précision.
Widen the holes by => Agrandir les trous de
On the diameter. Vertical holes only: what is missing between the model and the calliper. => Sur le diamètre. Trous verticaux seulement : ce qui manque entre le modèle et le pied à coulisse.
Holes up to => Trous jusqu'à
Diameter of the largest hole that is widened. 0 = all of them. => Diamètre du plus grand trou agrandi. 0 = tous.
"""
