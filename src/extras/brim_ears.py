"""Brim only at the sharp corners, where a part lifts: quicker to clean and to eject than a whole brim."""

from __future__ import annotations

TITLE = "Brim at the corners only"
TIP = "A part lifts by its corners: a disc on each of them holds almost as well as a whole brim, and is quicker to clean. Set a brim width, then turn it on (Support tab)."
ASKED = "Bambu Studio #1393, PrusaSlicer #2954, OrcaSlicer #402"
ORDER = 17
GROUP = "strength"

SETTINGS = (("process", "Support", "Adhesion", [
    ("brim_ears", "Brim at the corners only", False, {"per_object": True, "tip": "The brim width is the radius of the discs. A round part has no corner, so no brim."}),
    ("brim_ears_angle", "Corners sharper than", 125.0, {"per_object": True, "advanced": True, "unit": "°", "lo": 20, "hi": 175}),
]),)

FRENCH = """
Brim at the corners only => Bordure aux coins seulement
A part lifts by its corners: a disc on each of them holds almost as well as a whole brim, and is quicker to clean. Set a brim width, then turn it on (Support tab). => Une pièce se décolle par ses coins : un disque sur chacun tient presque aussi bien qu'une bordure entière, et se nettoie plus vite. Donnez une largeur de bordure, puis activez-le (onglet Support).
The brim width is the radius of the discs. A round part has no corner, so no brim. => La largeur de bordure est le rayon des disques. Une pièce ronde n'a pas de coin, donc pas de bordure.
Corners sharper than => Coins plus fermés que
{0}: brim at the corners, but the brim width is 0 => {0} : bordure aux coins, mais la largeur de bordure est de 0
No sharp corner on this plate: it is printed without a brim => Aucun coin vif sur ce plateau : il est imprimé sans bordure
"""


def problems(project, plate) -> list[str]:
    own = [(i, project.item_config(plate, i)) for i in plate.items if i.kind == "part"]
    return [f"{i.name}: brim at the corners, but the brim width is 0" for i, c in own if c["brim_ears"] and not c["brim_width"]]


def facts(project, plate, result) -> list[str]:
    own = [project.item_config(plate, i) for i in plate.items if i.kind == "part"]
    if result is None or project.plate_config(plate)["skirt_loops"] or not any(c["brim_ears"] and c["brim_width"] for c in own):
        return []
    from slicer.engine import ROLES
    return [] if (result.moves[:, 9] == ROLES.index("Skirt / brim")).any() else ["No sharp corner on this plate: it is printed without a brim"]
