"""Slows a tall part down as it grows: the higher, the more a part (or the bed that carries it) shakes."""

TITLE = "Slower as the part gets taller"
TIP = "Above a height you choose, speeds and accelerations go down little by little. For towers and thin parts on a bed that moves. In the speed settings."
ASKED = "OrcaSlicer #7213"
ORDER = 40
GROUP = "quality"
PLUGIN = True

SETTINGS = (("process", "Speed", "Tall parts", [
    ("tall_from", "Slow down from", 0.0, {"unit": "mm", "lo": 0, "hi": 5000, "tip": "0 = never. Speeds and accelerations go down from this height."}),
    ("tall_full", "Slowest at", 250.0, {"unit": "mm", "lo": 0, "hi": 5000, "tip": "Height where the lowest speed is reached."}),
    ("tall_percent", "Lowest speed", 50.0, {"unit": "%", "lo": 5, "hi": 100, "tip": "Share of the normal speeds and accelerations kept at that height."}),
]),)

FRENCH = """
Slower as the part gets taller => Ralentir quand la pièce monte
Above a height you choose, speeds and accelerations go down little by little. For towers and thin parts on a bed that moves. In the speed settings. => Au-dessus d'une hauteur choisie, vitesses et accélérations baissent peu à peu. Pour les tours et les pièces fines sur un plateau mobile. Dans les réglages de vitesse.
Tall parts => Pièces hautes
Slow down from => Ralentir à partir de
0 = never. Speeds and accelerations go down from this height. => 0 = jamais. Vitesses et accélérations baissent à partir de cette hauteur.
Slowest at => Au plus lent à
Height where the lowest speed is reached. => Hauteur où la vitesse la plus basse est atteinte.
Lowest speed => Vitesse la plus basse
Share of the normal speeds and accelerations kept at that height. => Part des vitesses et accélérations normales gardée à cette hauteur.
"""
