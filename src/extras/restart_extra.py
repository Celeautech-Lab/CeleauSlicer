"""Filament added after a retraction: what leaked out of the nozzle during the travel, mostly with a large one."""

from __future__ import annotations

TITLE = "Extra length after a retraction"
TIP = "Pushes a little more filament than was pulled back, to refill what leaked during the travel: lines that start with a hole, mostly with a large nozzle. It can be less after a short travel. In the retraction settings of the printer, with its test bench."
ASKED = "Own need; “Extra length on restart” in PrusaSlicer, Bambu Studio and OrcaSlicer"
ORDER = 31
GROUP = "quality"
PLUGIN = True

SETTINGS = (("printer", "Printer", "Retraction", [
    ("restart_extra", "Extra length on restart", 0.0, {"unit": "mm", "lo": -50, "hi": 50,
     "tip": "Filament added at the end of a travel with a retraction. Raise it when the lines start with a hole, lower it (even under 0) when they start with a blob. Set the temperature, the retraction and the pressure advance first."}),
    ("restart_extra_from", "Whole from a travel of", 0.0, {"unit": "mm", "lo": 0, "hi": 500, "advanced": True,
     "tip": "A shorter travel gets its share only: half the distance, half the extra length. 0 = always whole."}),
]),)

FRENCH = """
Extra length after a retraction => Longueur ajoutée après une rétraction
Pushes a little more filament than was pulled back, to refill what leaked during the travel: lines that start with a hole, mostly with a large nozzle. It can be less after a short travel. In the retraction settings of the printer, with its test bench. => Pousse un peu plus de filament qu'il n'en a été retiré, pour remplacer ce qui a coulé pendant le déplacement : lignes qui commencent par un trou, surtout avec une grosse buse. Peut être réduite après un court déplacement. Dans les réglages de rétraction de l'imprimante, avec son banc d'essai.
Extra length on restart => Longueur ajoutée à la reprise
Filament added at the end of a travel with a retraction. Raise it when the lines start with a hole, lower it (even under 0) when they start with a blob. Set the temperature, the retraction and the pressure advance first. => Filament ajouté à la fin d'un déplacement avec rétraction. Augmentez-la quand les lignes commencent par un trou, baissez-la (même sous 0) quand elles commencent par une goutte. Réglez d'abord la température, la rétraction et la pressure advance.
Whole from a travel of => Entière à partir d'un déplacement de
A shorter travel gets its share only: half the distance, half the extra length. 0 = always whole. => Un déplacement plus court n'en reçoit que sa part : moitié de la distance, moitié de la longueur. 0 = toujours entière.
Restart after a travel => Reprise après déplacement
Look at the back of the tubes, where each layer starts: a hole asks for more, a blob for less. Keep the best floor of the lone tube, reached after a long travel. If the middle one of the three close tubes has a blob there, set “Whole from a travel of” to the distance between the far tubes. Set the temperature, the retraction and the pressure advance first. => Regardez l'arrière des tubes, là où chaque couche commence : un trou demande plus, une goutte demande moins. Gardez le meilleur étage du tube isolé, atteint après un long déplacement. Si celui du milieu des trois tubes rapprochés y a une goutte, mettez « Entière à partir d'un déplacement de » à la distance entre les tubes éloignés. Réglez d'abord la température, la rétraction et la pressure advance.
For a large nozzle or a pellet head => Pour une grosse buse ou une tête à granulés
"""


def suits(seen: dict) -> str | None:
    return "For a large nozzle or a pellet head" if seen["config"]["nozzle_diameter"] >= 0.8 or seen["config"].get("feed") == "pellets" else None
