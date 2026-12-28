"""A thin wall around the plate that keeps the warm air in: ABS and ASA without an enclosure."""

from __future__ import annotations

TITLE = "Draft shield"
TIP = "The skirt goes up with the parts and keeps the warm air around them: less warping and fewer cracks with ABS or ASA on an open printer. Support tab."
ASKED = "OrcaSlicer #1533, #1630, #3718, PrusaSlicer #8347"
ORDER = 18
GROUP = "strength"
PLUGIN = True

SETTINGS = (("process", "Support", "Adhesion", [
    ("draft_shield", "Draft shield", False, {"tip": "One line, at the distance of the skirt. With one filament, and not with objects printed one after the other."}),
    ("draft_shield_height", "Height of the shield", 0.0, {"unit": "mm", "lo": 0, "hi": 5000, "advanced": True, "tip": "0 = as high as the parts."}),
]),)

FRENCH = """
Draft shield => Paravent
The skirt goes up with the parts and keeps the warm air around them: less warping and fewer cracks with ABS or ASA on an open printer. Support tab. => La jupe monte avec les pièces et garde l'air chaud autour : moins de décollement et de fissures en ABS ou en ASA sur une imprimante ouverte. Onglet Support.
One line, at the distance of the skirt. With one filament, and not with objects printed one after the other. => Une ligne, à la distance de la jupe. Avec un seul filament, et pas avec des objets imprimés l'un après l'autre.
Height of the shield => Hauteur du paravent
0 = as high as the parts. => 0 = aussi haut que les pièces.
Draft shield: not printed with several filaments => Paravent : pas imprimé avec plusieurs filaments
Draft shield: not printed with objects printed one after the other => Paravent : pas imprimé avec des objets imprimés l'un après l'autre
Draft shield: it must be ejected with the part as well, check that your ejection takes it away => Paravent : il doit être éjecté avec la pièce, vérifiez que votre éjection l'emporte
Draft shield: no room for it on the bed, it is not printed => Paravent : pas de place sur le plateau, il n'est pas imprimé
The material of this plate warps easily => La matière de ce plateau se déforme facilement
"""


def suits(seen: dict) -> str | None:
    return "The material of this plate warps easily" if seen["config"]["filament_type"].upper().startswith(("ABS", "ASA", "PC", "PA")) else None


def _off(project, plate, c) -> str:
    if len(project.used_slots(plate)) > 1 or len(project.filaments) > 1:
        return "Draft shield: not printed with several filaments"
    if c.get("one_by_one") and sum(len(i.copies) for i in plate.items if i.kind == "part") > 1:
        return "Draft shield: not printed with objects printed one after the other"
    return ""


def problems(project, plate) -> list[str]:
    c = project.plate_config(plate)
    if not c["draft_shield"]:
        return []
    out = [t] if (t := _off(project, plate, c)) else []
    if c["eject_enable"] and not out:
        out.append("Draft shield: it must be ejected with the part as well, check that your ejection takes it away")
    return out


def facts(project, plate, result) -> list[str]:
    c = project.plate_config(plate)
    if result is None or not c["draft_shield"] or _off(project, plate, c) or len(result.layers) < 2:
        return []
    from slicer.engine import ROLES
    m = result.moves[result.moves[:, 9] == ROLES.index("Skirt / brim")]
    return [] if len(m) and m[:, 5].max() > result.layers[0][0] + 0.01 else ["Draft shield: no room for it on the bed, it is not printed"]
