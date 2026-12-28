"""Slows the head near a change of speed, so that the flow follows (pressure equalizer)."""

TITLE = "Gradual changes of flow"
TIP = "Between a fast line and a slow one drawn without a stop, the fast one slows down little by little: no blob nor hollow where they meet. For printers without pressure advance, mostly with a long tube. In the speed settings."
ASKED = "Pressure equalizer: standard in PrusaSlicer and OrcaSlicer"
ORDER = 33
GROUP = "quality"
PLUGIN = True

SETTINGS = (("process", "Speed", "Flow", [
    ("flow_change", "Largest change of flow", 0.0, {"unit": "mm³/s²", "lo": 0, "hi": 10000, "tip": "0 = no limit. The lower, the longer the slow-down: start high and lower it until the blob after the corners disappears. With the pressure advance, leave it at 0."}),
]),)

FRENCH = """
Gradual changes of flow => Changements de débit progressifs
Between a fast line and a slow one drawn without a stop, the fast one slows down little by little: no blob nor hollow where they meet. For printers without pressure advance, mostly with a long tube. In the speed settings. => Entre une ligne rapide et une lente tracées sans arrêt, la rapide ralentit peu à peu : ni bourrelet ni creux à leur jonction. Pour les imprimantes sans pressure advance, surtout avec un long tube. Dans les réglages de vitesse.
Flow => Débit
Largest change of flow => Changement de débit maximal
0 = no limit. The lower, the longer the slow-down: start high and lower it until the blob after the corners disappears. With the pressure advance, leave it at 0. => 0 = aucune limite. Plus la valeur est basse, plus le ralentissement est long : partez haut et baissez jusqu'à ce que le bourrelet après les angles disparaisse. Avec la pressure advance, laissez 0.
"""
