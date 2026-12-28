"""Raft: a few layers printed under the object, that it is taken off from."""

from __future__ import annotations

TITLE = "Raft"
TIP = "Prints a few wide layers under the parts and their supports, that come off afterwards: for a bed that is not flat, a small foot, or a material that lifts. Costs time and material, and the underside is less smooth. In the adhesion settings."
ASKED = "Standard in PrusaSlicer, OrcaSlicer and Cura"
ORDER = 45                               # after the shrinkage, that scales from the bed
GROUP = "strength"

SETTINGS = (("process", "Support", "Adhesion", [
    ("raft_layers", "Raft layers", 0, {"unit": "", "lo": 0, "hi": 20, "tip": "0 = no raft. The last one is closed, the others are open. 3 suits most cases."}),
    ("raft_expansion", "Raft around the part", 3.0, {"unit": "mm", "lo": 0, "hi": 50}),
    ("raft_gap", "Gap above the raft", 0.2, {"unit": "mm", "lo": 0, "hi": 5, "tip": "Empty space left between the raft and the part. Larger: comes off more easily, with a rougher underside."}),
]),)

FRENCH = """
Raft => Raft
Prints a few wide layers under the parts and their supports, that come off afterwards: for a bed that is not flat, a small foot, or a material that lifts. Costs time and material, and the underside is less smooth. In the adhesion settings. => Imprime quelques couches larges sous les pièces et leurs supports, à décoller ensuite : pour un plateau pas plan, un petit pied ou une matière qui se soulève. Coûte du temps et de la matière, et le dessous est moins lisse. Dans les réglages d'adhérence.
Raft layers => Couches de raft
0 = no raft. The last one is closed, the others are open. 3 suits most cases. => 0 = pas de raft. La dernière est pleine, les autres sont ajourées. 3 convient dans la plupart des cas.
Raft around the part => Raft autour de la pièce
Gap above the raft => Jeu au-dessus du raft
Empty space left between the raft and the part. Larger: comes off more easily, with a rougher underside. => Vide laissé entre le raft et la pièce. Plus grand : se décolle mieux, avec un dessous plus rugueux.
{0}: {1} mm high with its raft, the printer stops at {2} mm => {0} : {1} mm de haut avec son raft, l'imprimante s'arrête à {2} mm
A raft is not printed under a spiral vase => Aucun raft n'est imprimé sous un vase spirale
"""


def lift(config: dict) -> float:
    n = int(config.get("raft_layers", 0))
    if n < 1 or config.get("spiral_vase"):
        return 0.0
    return config["first_layer_height"] + (n - 1) * config["layer_height"] + config["raft_gap"]


def prepare(mesh) -> None:
    import numpy as np
    up = lift(mesh.config)
    if not up:
        return
    d = np.array([0, 0, up], np.float32)
    mesh.triangles = np.asarray(mesh.triangles, np.float32) + d
    mesh.volumes = [(kind, np.asarray(t, np.float32) + d, *rest) for kind, t, *rest in mesh.volumes]
    mesh.bodies = [(s, np.asarray(t, np.float32) + d) for s, t in mesh.bodies]
    mesh.faces = [(s, np.asarray(t, np.float32) + d) for s, t in mesh.faces]
    for name in ("paint", "colors"):                    # kind, x, y, z, radius, …
        v = getattr(mesh, name)
        if v is not None and len(v):
            v = np.array(v, np.float64)
            v[:, 3] += up
            setattr(mesh, name, v)
    mesh.bands = [(s, a + up if a > 0 else a, b + up) for s, a, b in mesh.bands]
    mesh.ranges = [(a + up if a > 0 else a, b + up, c) for a, b, c in mesh.ranges]


def problems(project, plate) -> list[str]:
    cfg, out = project.plate_config(plate), []
    if cfg["raft_layers"] and any(project.item_config(plate, i)["spiral_vase"] for i in plate.items if i.kind == "part"):
        out.append("A raft is not printed under a spiral vase")
    for i in plate.items:
        up = lift(project.item_config(plate, i))
        h = float(project.size(i)[2])
        if i.kind == "part" and up and h <= cfg["bed_z"] < h + up:
            out.append(f"{i.name}: {h + up:.1f} mm high with its raft, the printer stops at {cfg['bed_z']:g} mm")
    return out
