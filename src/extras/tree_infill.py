"""Infill that only grows under the ceilings, like trees: much less plastic in parts that carry no load."""

from __future__ import annotations

TITLE = "Infill only under the ceilings"
TIP = "Branches grow from the walls, only where a top face needs something under it; the rest stays hollow. For decorative parts and prototypes: it adds almost no strength. In the infill settings."
ASKED = "Lightning infill: standard in Cura, PrusaSlicer, Bambu Studio and OrcaSlicer (#6586)"
ORDER = 10
GROUP = "strength"

SETTINGS = (("process", "Strength", "Infill", [
    ("tree_infill", "Only under the ceilings", False, {"per_object": True, "tip": "The density then sets the distance between the branches under a top face. The part is almost hollow: do not use it for a part that carries a load."}),
    ("tree_infill_angle", "Slope of the branches", 40.0, {"per_object": True, "advanced": True, "unit": "°", "lo": 5, "hi": 60, "tip": "How far each layer may hang out over the one below. Higher saves more, lower is safer."}),
]),)

FRENCH = """
Infill only under the ceilings => Remplissage seulement sous les plafonds
Branches grow from the walls, only where a top face needs something under it; the rest stays hollow. For decorative parts and prototypes: it adds almost no strength. In the infill settings. => Des branches partent des parois, seulement là où une face supérieure a besoin d'appui ; le reste est creux. Pour des pièces décoratives et des prototypes : cela n'apporte presque aucune solidité. Dans les réglages de remplissage.
Only under the ceilings => Seulement sous les plafonds
The density then sets the distance between the branches under a top face. The part is almost hollow: do not use it for a part that carries a load. => La densité règle alors l'écart entre les branches sous une face supérieure. La pièce est presque creuse : à éviter si elle porte une charge.
Slope of the branches => Inclinaison des branches
How far each layer may hang out over the one below. Higher saves more, lower is safer. => De combien chaque couche peut dépasser de celle du dessous. Plus haut économise plus, plus bas est plus sûr.
"""
