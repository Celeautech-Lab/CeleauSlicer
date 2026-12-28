"""Prints the objects of a plate one after the other instead of all together, layer by layer."""

import math

TITLE = "Objects one after the other"
TIP = "Finishes each object of the plate before the next one: a failure only loses the object under way, and no strings between the parts. The clearance of your print head must be measured first. In the special modes."
ASKED = "Standard in every reference slicer; PrusaSlicer issues on sequential printing"
ORDER = 12
GROUP = "series"

SETTINGS = (
    ("process", "Special", "Special modes", [
        ("one_by_one", "Print the objects one after the other", False, {"tip": "The lowest ones first. Not with several filaments."}),
        ("first_layers_first", "First layers of all the objects first", False, {"tip": "You watch every first layer at the start, then each object is finished in turn."})]),
    ("printer", "Printer", "Machine", [
        ("head_radius", "Clearance around the nozzle", 0.0, {"unit": "mm", "lo": 0, "hi": 1000, "advanced": True,
         "tip": "Largest distance between the nozzle and the edge of the print head, fans included: to measure on your machine. Used to print objects one after the other."}),
        ("head_height", "Clearance under the gantry", 0.0, {"unit": "mm", "lo": 0, "hi": 5000, "advanced": True,
         "tip": "Height between the tip of the nozzle and the lowest part of the axis that carries the head: to measure on your machine."})]))

FRENCH = """
Objects one after the other => Objets l'un après l'autre
Finishes each object of the plate before the next one: a failure only loses the object under way, and no strings between the parts. The clearance of your print head must be measured first. In the special modes. => Termine chaque objet du plateau avant le suivant : un raté ne perd que l'objet en cours, et pas de fils entre les pièces. Le dégagement de votre tête d'impression doit d'abord être mesuré. Dans les modes spéciaux.
Print the objects one after the other => Imprimer les objets l'un après l'autre
The lowest ones first. Not with several filaments. => Les plus bas d'abord. Pas avec plusieurs filaments.
First layers of all the objects first => Premières couches de tous les objets d'abord
You watch every first layer at the start, then each object is finished in turn. => Vous surveillez toutes les premières couches au début, puis chaque objet est terminé à son tour.
Clearance around the nozzle => Dégagement autour de la buse
Largest distance between the nozzle and the edge of the print head, fans included: to measure on your machine. Used to print objects one after the other. => Plus grande distance entre la buse et le bord de la tête, ventilateurs compris : à mesurer sur votre machine. Sert à imprimer les objets l'un après l'autre.
Clearance under the gantry => Dégagement sous le portique
Height between the tip of the nozzle and the lowest part of the axis that carries the head: to measure on your machine. => Hauteur entre la pointe de la buse et le point le plus bas de l'axe qui porte la tête : à mesurer sur votre machine.
Arrange to print one by one => Ranger pour imprimer un par un
One after the other: enter the clearance of the print head in the printer settings first => L'un après l'autre : entrez d'abord le dégagement de la tête dans les réglages de l'imprimante
One after the other: not made with several filaments, this plate is printed layer by layer => L'un après l'autre : impossible avec plusieurs filaments, ce plateau est imprimé couche par couche
One after the other: {0} and {1} are {2} mm apart, the head needs {3} mm => L'un après l'autre : {0} et {1} sont à {2} mm, il faut {3} mm à la tête
One after the other: {0} is {1} mm high, only the last object may be above {2} mm => L'un après l'autre : {0} fait {1} mm de haut, seul le dernier objet peut dépasser {2} mm
the objects are too close to be printed one after the other: the head needs {0} mm between them, supports and brim included => les objets sont trop proches pour être imprimés l'un après l'autre : il faut {0} mm entre eux à la tête, supports et bordure compris
an object is too high to be printed before another one: the gantry would hit it => un objet est trop haut pour être imprimé avant un autre : le portique le toucherait
the clearance of the print head is not known: enter it in the printer settings to print objects one after the other => le dégagement de la tête n'est pas connu : entrez-le dans les réglages de l'imprimante pour imprimer les objets l'un après l'autre
"""


def gap(a, b) -> float:
    """Distance between two boxes (x, y, width, depth) given by their centre."""
    return math.hypot(max(0.0, abs(a[0] - b[0]) - (a[2] + b[2]) / 2), max(0.0, abs(a[1] - b[1]) - (a[3] + b[3]) / 2))


def problems(project, plate) -> list[str]:
    cfg = project.plate_config(plate)
    parts = [(i.name, x, y, *map(float, project.size(i)), project.item_config(plate, i)["brim_width"]) for i in plate.items if i.kind == "part" for x, y in i.copies]
    if not cfg["one_by_one"] or len(parts) < 2:
        return []
    if len(project.used_slots(plate)) > 1:
        return ["One after the other: not made with several filaments, this plate is printed layer by layer"]
    if not cfg["head_radius"] or not cfg["head_height"]:
        return ["One after the other: enter the clearance of the print head in the printer settings first"]
    out = []
    parts.sort(key=lambda p: p[5])
    for name, _x, _y, _w, _d, h, _b in parts[:-1]:
        if h > cfg["head_height"]:
            out.append(f"One after the other: {name} is {h:.1f} mm high, only the last object may be above {cfg['head_height']:g} mm")
    boxes = [(p[0], (p[1], p[2], p[3] + 2 * p[6], p[4] + 2 * p[6])) for p in parts]
    for k, (a, box) in enumerate(boxes):
        for b, other in boxes[k + 1:]:
            if (g := gap(box, other)) < cfg["head_radius"]:
                out.append(f"One after the other: {a} and {b} are {g:.1f} mm apart, the head needs {cfg['head_radius']:g} mm")
    return out


def window(win):
    ws = win.ws

    def arrange() -> None:
        c = ws.project.plate_config(ws.plate)
        ws.project.arrange(ws.plate, max(5.0, c["head_radius"] + 0.5))
        ws.commit()
    win.prepare_page.add_tool("Arrange to print one by one", arrange, TIP, group="plate")
