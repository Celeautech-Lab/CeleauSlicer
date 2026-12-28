"""Curved top surfaces: the last sheets follow the slope of the part, without steps (non-planar printing)."""

TITLE = "Curved top surfaces (non-planar)"
TIP = "On gentle slopes, the last sheets follow the shape of the part instead of being cut in steps. Needs a slender nozzle, whose clearance must be measured first: many print heads cannot do it. In the special modes."
ASKED = "Own need; non-planar layers, University of Hamburg, 2018"
ORDER = 25
GROUP = "quality"
PLUGIN = True

SETTINGS = (
    ("process", "Special", "Curved top surfaces", [
        ("curved_tops", "Follow the slope of the top surfaces", False, {"tip": "Not for every printer: enter the clearance of your nozzle in the printer settings first. The nozzle goes down between things already printed: stay beside the first prints."}),
        ("curved_sheets", "Curved sheets", 2, {"lo": 1, "hi": 8, "advanced": True, "tip": "How many sheets follow the surface. They count among the top layers; two flat ones at least hold them."}),
        ("curved_slope", "Steepest slope followed", 20.0, {"unit": "°", "lo": 1, "hi": 60, "advanced": True, "tip": "Never more than the angle of the nozzle. Above about 25°, the steps are already narrower than a line: little to gain, and the flat end of the nozzle scrapes the lines above it."}),
        ("curved_speed", "Speed on the slopes", 30.0, {"unit": "mm/s", "lo": 1, "hi": 500, "advanced": True, "tip": "Lowered further where Z would go faster than the vertical travel speed."})]),
    ("printer", "Printer", "Machine", [
        ("nozzle_angle", "Free angle around the nozzle", 0.0, {"unit": "°", "lo": 0, "hi": 80, "advanced": True,
         "tip": "Angle between the bed and a ruler that touches the tip of the nozzle and the first thing above it: heating block, silicone sock, fan duct. The smallest one, all around. 0 = not measured, curved surfaces stay in steps."}),
        ("nozzle_reach", "Free height around the nozzle", 0.0, {"unit": "mm", "lo": 0, "hi": 200, "advanced": True,
         "tip": "Height between the tip of the nozzle and the lowest wide part of the head: fan duct, bed probe, carriage. 0 = not measured."}),
        ("nozzle_flat", "Flat end of the nozzle", 1.0, {"unit": "mm", "lo": 0.1, "hi": 20, "advanced": True,
         "tip": "Diameter of the flat ring around the hole, to measure on your nozzle: it decides how close to a wall and how steep the curved sheets may go."}),
        ("z_acceleration", "Acceleration of Z", 100.0, {"unit": "mm/s²", "lo": 1, "hi": 50000, "advanced": True,
         "tip": "Limit of the vertical axis in the firmware: max_z_accel in Klipper, M201 Z in Marlin. Used on the curved surfaces, where Z moves with the line."})]))

FRENCH = """
Curved top surfaces (non-planar) => Surfaces supérieures courbes (non planaire)
On gentle slopes, the last sheets follow the shape of the part instead of being cut in steps. Needs a slender nozzle, whose clearance must be measured first: many print heads cannot do it. In the special modes. => Sur les pentes douces, les dernières passes suivent la forme de la pièce au lieu d'être en escalier. Demande une buse bien dégagée, à mesurer d'abord : beaucoup de têtes ne le permettent pas. Dans les modes spéciaux.
Curved top surfaces => Surfaces supérieures courbes
Follow the slope of the top surfaces => Suivre la pente des surfaces supérieures
Not for every printer: enter the clearance of your nozzle in the printer settings first. The nozzle goes down between things already printed: stay beside the first prints. => Pas pour toutes les imprimantes : entrez d'abord le dégagement de votre buse dans les réglages de l'imprimante. La buse redescend entre des choses déjà imprimées : restez à côté pour les premières impressions.
Curved sheets => Passes courbes
How many sheets follow the surface. They count among the top layers; two flat ones at least hold them. => Nombre de passes qui suivent la surface. Elles comptent parmi les couches du dessus ; deux couches plates au moins les portent.
Steepest slope followed => Pente maximale suivie
Never more than the angle of the nozzle. Above about 25°, the steps are already narrower than a line: little to gain, and the flat end of the nozzle scrapes the lines above it. => Jamais plus que l'angle de la buse. Au-dessus de 25° environ, les marches sont déjà plus étroites qu'une ligne : peu à gagner, et le dessous plat de la buse racle les lignes situées plus haut.
Speed on the slopes => Vitesse sur les pentes
Lowered further where Z would go faster than the vertical travel speed. => Encore réduite là où Z dépasserait la vitesse de déplacement vertical.
Free angle around the nozzle => Angle libre autour de la buse
Angle between the bed and a ruler that touches the tip of the nozzle and the first thing above it: heating block, silicone sock, fan duct. The smallest one, all around. 0 = not measured, curved surfaces stay in steps. => Angle entre le plateau et une règle qui touche la pointe de la buse et la première chose au-dessus : bloc de chauffe, chaussette en silicone, conduit d'air. Le plus petit, tout autour. 0 = pas mesuré, les surfaces courbes restent en escalier.
Free height around the nozzle => Hauteur libre autour de la buse
Height between the tip of the nozzle and the lowest wide part of the head: fan duct, bed probe, carriage. 0 = not measured. => Hauteur entre la pointe de la buse et la partie large la plus basse de la tête : conduit d'air, capteur de plateau, chariot. 0 = pas mesurée.
Flat end of the nozzle => Dessous plat de la buse
Diameter of the flat ring around the hole, to measure on your nozzle: it decides how close to a wall and how steep the curved sheets may go. => Diamètre de l'anneau plat autour du trou, à mesurer sur votre buse : il décide jusqu'où les passes courbes peuvent s'approcher d'un mur et de la pente possible.
Acceleration of Z => Accélération de Z
Limit of the vertical axis in the firmware: max_z_accel in Klipper, M201 Z in Marlin. Used on the curved surfaces, where Z moves with the line. => Limite de l'axe vertical dans le firmware : max_z_accel dans Klipper, M201 Z dans Marlin. Sert sur les surfaces courbes, où Z bouge avec la ligne.
Curved surfaces: enter the free angle and the free height of the nozzle in the printer settings first, they stay in steps until then => Surfaces courbes : entrez d'abord l'angle et la hauteur libres de la buse dans les réglages de l'imprimante, elles restent en escalier d'ici là
Curved surfaces: not made with several filaments, they stay in steps => Surfaces courbes : impossibles avec plusieurs filaments, elles restent en escalier
Curved surfaces: not made in spiral vase mode => Surfaces courbes : impossibles en mode vase
Curved surfaces: the head would hit something else on this plate, everything stays in steps. Move the parts apart, remove the draft shield, or print them alone => Surfaces courbes : la tête toucherait autre chose sur ce plateau, tout reste en escalier. Écartez les pièces, enlevez le paravent ou imprimez-les seules
Curved surfaces: {0}, {1} cm² follow the slope => Surfaces courbes : {0}, {1} cm² suivent la pente
Curved surfaces: {0}, {1} cm² follow the slope, {2} cm² stay in steps for lack of room for the nozzle => Surfaces courbes : {0}, {1} cm² suivent la pente, {2} cm² restent en escalier faute de place pour la buse
Curved surfaces: {0}, none, the nozzle has no room => Surfaces courbes : {0}, aucune, la buse n'a pas la place
"""


def _wanted(project, plate) -> list[tuple[str, dict]]:
    return [(i.name, c) for i in plate.items if i.kind == "part" for c in [project.item_config(plate, i)] if c["curved_tops"]]


def problems(project, plate) -> list[str]:
    parts = _wanted(project, plate)
    if not parts:
        return []
    cfg = parts[0][1]
    if not cfg["nozzle_angle"] or not cfg["nozzle_reach"]:
        return ["Curved surfaces: enter the free angle and the free height of the nozzle in the printer settings first, they stay in steps until then"]
    if len(project.used_slots(plate)) > 1:
        return ["Curved surfaces: not made with several filaments, they stay in steps"]
    return ["Curved surfaces: not made in spiral vase mode"] if any(c["spiral_vase"] for _n, c in parts) else []


def facts(project, plate, result) -> list[str]:
    out, notes = [], result.notes if result else []
    if any(kind == "curved_hit" for kind, *_ in notes):
        return ["Curved surfaces: the head would hit something else on this plate, everything stays in steps. Move the parts apart, remove the draft shield, or print them alone"]
    for kind, name, *n in notes:
        if kind != "curved":
            continue
        done, left = n[0] / 100, n[1] / 100
        if done < 0.05:
            out.append(f"Curved surfaces: {name}, none, the nozzle has no room")
        elif left < 0.1:
            out.append(f"Curved surfaces: {name}, {done:.1f} cm² follow the slope")
        else:
            out.append(f"Curved surfaces: {name}, {done:.1f} cm² follow the slope, {left:.1f} cm² stay in steps for lack of room for the nozzle")
    return out
