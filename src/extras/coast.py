"""Stops pushing before the end of a line: the pressure left in the nozzle finishes it."""

from __future__ import annotations

TITLE = "Early stop at the end of the lines"
TIP = "Stops the extruder a little before the end of a line when the head then leaves: the pressure left in the nozzle finishes the line instead of leaking during the travel. For pellet heads, which cannot really retract, and large nozzles. In the retraction settings of the printer, with its test bench."
ASKED = "Goes with the pellet heads (own need); “coasting” in Cura"
ORDER = 32
GROUP = "quality"
PLUGIN = True

SETTINGS = (("printer", "Printer", "Retraction", [
    ("coast_volume", "Stop pushing before the end", 0.0, {"unit": "mm³", "lo": 0, "hi": 5000,
     "tip": "Volume left to the pressure at the end of a line, before a travel out of the part. Never more than a quarter of the line. Too much leaves a hole at the end of the lines. 0 = none. Often not needed with the pressure advance."}),
]),)

FRENCH = """
Early stop at the end of the lines => Arrêt anticipé en fin de ligne
Stops the extruder a little before the end of a line when the head then leaves: the pressure left in the nozzle finishes the line instead of leaking during the travel. For pellet heads, which cannot really retract, and large nozzles. In the retraction settings of the printer, with its test bench. => Arrête l'extrudeur un peu avant la fin d'une ligne quand la tête part ensuite ailleurs : la pression restée dans la buse finit la ligne au lieu de couler pendant le déplacement. Pour les têtes à granulés, qui ne peuvent pas vraiment rétracter, et les grosses buses. Dans les réglages de rétraction de l'imprimante, avec son banc d'essai.
Stop pushing before the end => Arrêter de pousser avant la fin
Volume left to the pressure at the end of a line, before a travel out of the part. Never more than a quarter of the line. Too much leaves a hole at the end of the lines. 0 = none. Often not needed with the pressure advance. => Volume laissé à la pression à la fin d'une ligne, avant un déplacement hors de la pièce. Jamais plus d'un quart de la ligne. Trop laisse un trou en fin de ligne. 0 = aucun. Souvent inutile avec la pressure advance.
Early stop => Arrêt anticipé
Look at the back of the tubes, where each layer ends, and between them. Keep the lowest floor without strings nor blobs: a hole at the end of the layers asks for less. Set the temperature and the flow first. => Regardez l'arrière des tubes, là où chaque couche finit, et entre eux. Gardez l'étage le plus bas sans fils ni gouttes : un trou en fin de couche demande moins. Réglez d'abord la température et le débit.
For a large nozzle or a pellet head => Pour une grosse buse ou une tête à granulés
"""


def suits(seen: dict) -> str | None:
    return "For a large nozzle or a pellet head" if seen["config"]["nozzle_diameter"] >= 0.8 or seen["config"].get("feed") == "pellets" else None
