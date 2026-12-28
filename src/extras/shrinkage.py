"""Parts printed larger, by what the material loses when it cools down: ABS, ASA, PA…"""

from __future__ import annotations

TITLE = "Shrinkage of the material"
TIP = "Prints the part larger by what the material loses when it cools down. In the settings of the filament: print a bar of 100 mm, measure it, type what is missing."
ASKED = "PrusaSlicer #3078, Bambu Studio #2769, OrcaSlicer #10695"
ORDER = 16
GROUP = "quality"

_M = {"unit": "%", "lo": -5, "hi": 10}
SETTINGS = (("filament", "Filament", "Filament", [
    ("shrink_xy", "Shrinkage in X and Y", 0.0, {"tip": "What is missing on a bar of 100 mm, in mm. The bar must be long: a wall that is too thick or a hole that is too small is not shrinkage. 0 = not corrected.", **_M}),
    ("shrink_z", "Shrinkage in Z", 0.0, {"tip": "Often smaller than in X and Y: measure it as well.", **_M}),
]),)

FRENCH = """
Shrinkage of the material => Retrait de la matière
Prints the part larger by what the material loses when it cools down. In the settings of the filament: print a bar of 100 mm, measure it, type what is missing. => Imprime la pièce plus grande de ce que la matière perd en refroidissant. Dans les réglages du filament : imprimez une barre de 100 mm, mesurez-la, tapez ce qui manque.
Shrinkage in X and Y => Retrait en X et Y
Shrinkage in Z => Retrait en Z
What is missing on a bar of 100 mm, in mm. The bar must be long: a wall that is too thick or a hole that is too small is not shrinkage. 0 = not corrected. => Ce qui manque sur une barre de 100 mm, en mm. La barre doit être longue : une paroi trop épaisse ou un trou trop petit n'est pas du retrait. 0 = non corrigé.
Often smaller than in X and Y: measure it as well. => Souvent plus faible qu'en X et Y : mesurez-le aussi.
{0}: enlarged for the shrinkage, it leaves the bed => {0} : agrandi pour le retrait, il sort du plateau
{0}: enlarged for the shrinkage, it is higher than the printer => {0} : agrandi pour le retrait, il est plus haut que l'imprimante
Enlarged by {0} % in X and Y and by {1} % in Z for the shrinkage => Agrandi de {0} % en X et Y et de {1} % en Z pour le retrait
"""


def factors(config: dict) -> tuple[float, float]:
    """A bar of 100 mm that comes out at 99 must be drawn at 100 / 0.99."""
    return tuple(1 / (1 - config.get(k, 0.0) / 100) for k in ("shrink_xy", "shrink_z"))


def prepare(mesh) -> None:
    import numpy as np
    xy, z = factors(mesh.config)
    if xy == 1 and z == 1:
        return
    f = np.array([xy, xy, z], np.float32)
    mesh.triangles = np.asarray(mesh.triangles, np.float32) * f
    mesh.volumes = [(kind, np.asarray(t, np.float32) * f, *rest) for kind, t, *rest in mesh.volumes]
    mesh.bodies = [(s, np.asarray(t, np.float32) * f) for s, t in mesh.bodies]
    mesh.faces = [(s, np.asarray(t, np.float32) * f) for s, t in mesh.faces]
    for name in ("paint", "colors"):                    # kind, x, y, z, radius, …
        v = getattr(mesh, name)
        if v is not None and len(v):
            v = np.array(v, np.float64)
            v[:, 1:5] *= (xy, xy, z, xy)
            setattr(mesh, name, v)
    mesh.bands = [(s, a * z, b * z) for s, a, b in mesh.bands]
    mesh.ranges = [(a * z, b * z, c) for a, b, c in mesh.ranges]


def problems(project, plate) -> list[str]:
    cfg, out = project.plate_config(plate), []
    for item in plate.items:
        xy, z = factors(project.item_config(plate, item))
        if item.kind != "part" or (xy == 1 and z == 1):
            continue
        w, d, h = project.size(item) * (xy, xy, z)
        size, plain = (cfg["bed_x"], cfg["bed_y"]), project.size(item)

        def leaves(w, d):
            return any(abs(x - size[0] / 2) + w / 2 > size[0] / 2 + 1e-3 or abs(y - size[1] / 2) + d / 2 > size[1] / 2 + 1e-3 for x, y in item.copies)
        if leaves(w, d) and not leaves(plain[0], plain[1]):         # otherwise already said
            out.append(f"{item.name}: enlarged for the shrinkage, it leaves the bed")
        if plain[2] <= cfg["bed_z"] + 1e-3 < h:
            out.append(f"{item.name}: enlarged for the shrinkage, it is higher than the printer")
    return out


def facts(project, plate, _result) -> list[str]:
    done = {factors(project.item_config(plate, i)) for i in plate.items if i.kind == "part"} - {(1.0, 1.0)}
    return [f"Enlarged by {100 * (xy - 1):.2f} % in X and Y and by {100 * (z - 1):.2f} % in Z for the shrinkage" for xy, z in sorted(done)]
