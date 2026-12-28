"""A volume that gives other settings to what it crosses: stronger around a screw, faster in the middle…"""

from __future__ import annotations

TITLE = "Settings zone"
TIP = "A cube, cylinder or sphere that gives other settings to the part it crosses: more walls around a screw, a slower corner. The zone gets walls of its own all around it. Menu Volume, then its settings."
ASKED = "Modifier volumes of PrusaSlicer, Bambu Studio and OrcaSlicer (Orca discussion #9950)"
ORDER = 7
GROUP = "strength"

VOLUME = ("settings", "Settings zone")

FRENCH = """
Settings zone => Zone de réglages
settings zone => zone de réglages
Add a settings zone => Ajouter une zone de réglages
A cube, cylinder or sphere that gives other settings to the part it crosses: more walls around a screw, a slower corner. The zone gets walls of its own all around it. Menu Volume, then its settings. => Un cube, un cylindre ou une sphère qui donne d'autres réglages à la pièce qu'il traverse : plus de parois autour d'une vis, un coin plus lent. La zone a ses propres parois tout autour. Menu Volume, puis ses réglages.
The settings zone "{0}" changes nothing: select it and change a setting => La zone de réglages « {0} » ne change rien : sélectionnez-la et changez un réglage
The settings zone "{0}" crosses no part => La zone de réglages « {0} » ne traverse aucune pièce
Settings zones do nothing with the spiral vase => Les zones de réglages ne font rien avec le vase en spirale
"""

# What the engine reads once for the whole object, or for the whole height of a wall.
WHOLE = {"layer_height", "adaptive_layers", "adaptive_quality", "adaptive_min_height", "adaptive_max_height", "exact_height", "layer_profile",
         "spiral_vase", "xy_compensation", "hole_compensation", "hole_max", "elephant_foot", "paint_depth", "brick_layers",
         "exact_height", "print_check", "height_settings", "fuzzy_skin_thickness", "fuzzy_skin_distance", "avoid_crossing_walls",
         "support_width", "support_speed", "support_interface_speed"}


def carries(s) -> bool:
    return s.scope == "process" and s.per_object and s.key not in WHOLE and s.page not in ("Support", "Multi")


def problems(project, plate) -> list[str]:
    from slicer import schema
    out = []
    parts = [i for i in plate.items if i.kind == "part"]
    zones = [i for i in plate.items if i.kind == VOLUME[0]]
    for v in zones:
        vw, vd, vh = project.size(v)
        if not any(carries(schema.BY_KEY[k]) for k in v.overrides):
            out.append(f'The settings zone "{v.name}" changes nothing: select it and change a setting')
        elif not any(abs(vx - x) < (vw + w) / 2 and abs(vy - y) < (vd + d) / 2 and v.z < h and v.z + vh > 0
                     for i in parts for w, d, h in [project.size(i)] for x, y in i.copies for vx, vy in v.copies):
            out.append(f'The settings zone "{v.name}" crosses no part')
    if zones and any(project.item_config(plate, i)["spiral_vase"] for i in parts):
        out.append("Settings zones do nothing with the spiral vase")
    return out
