"""Curves written as arcs (G2, G3) instead of many short lines."""

TITLE = "Arcs in the G-code (G2, G3)"
TIP = "Writes the curves as arcs: a much smaller file, that a slow connection or an old board follows without stopping. Useless with Klipper, which cuts them again. In the G-code settings of the printer."
ASKED = "PrusaSlicer #4352; standard in PrusaSlicer, OrcaSlicer and Bambu Studio"
ORDER = 60
GROUP = "comfort"

SETTINGS = (("printer", "Printer", "G-code", [
    ("arc_fitting", "Write arcs (G2, G3)", False, {"tip": "Your firmware must know them: ARC_SUPPORT for Marlin, a [gcode_arcs] section for Klipper. Klipper cuts them into pieces of 1 mm when “resolution” is not written there: rougher than without arcs. Not used on a spiral vase."}),
    ("arc_tolerance", "Distance to the real path", 0.02, {"unit": "mm", "lo": 0.002, "hi": 0.5, "advanced": True, "tip": "Largest distance between an arc and the lines that it replaces."}),
]),)

FRENCH = """
Arcs in the G-code (G2, G3) => Arcs dans le G-code (G2, G3)
Writes the curves as arcs: a much smaller file, that a slow connection or an old board follows without stopping. Useless with Klipper, which cuts them again. In the G-code settings of the printer. => Écrit les courbes sous forme d'arcs : un fichier bien plus petit, qu'une liaison lente ou une vieille carte suit sans s'arrêter. Inutile avec Klipper, qui les redécoupe. Dans les réglages de G-code de l'imprimante.
Write arcs (G2, G3) => Écrire des arcs (G2, G3)
Your firmware must know them: ARC_SUPPORT for Marlin, a [gcode_arcs] section for Klipper. Klipper cuts them into pieces of 1 mm when “resolution” is not written there: rougher than without arcs. Not used on a spiral vase. => Votre firmware doit les connaître : ARC_SUPPORT pour Marlin, une section [gcode_arcs] pour Klipper. Klipper les découpe en morceaux de 1 mm quand « resolution » n'y est pas écrit : plus grossier que sans arcs. Pas utilisé en vase spirale.
Distance to the real path => Écart au tracé réel
Largest distance between an arc and the lines that it replaces. => Plus grand écart entre un arc et les lignes qu'il remplace.
"""
