"""Simple mode: one question for each part, what is it for? The rest is decided here, and explained.

``look`` measures a part once (what hangs in the air, how it stands). ``decide`` turns a use, the shape of the part, the
material and the nozzle into settings of this part. The settings of the series and of the plate are never touched, so that
going back to the complete mode loses nothing.

A use is one of USES, or an object profile of the user (its name after "profile:").

Starting values: no part was printed with them yet.
"""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass, field

import numpy as np

from slicer import engine, profiles, schema
from slicer.profiles import NEEDS

# Heights are shares of the nozzle diameter, thicknesses are in mm, speeds multiply those of the process profile.
# marks: quality, strength, speed, out of 5, between the uses of this list only.
USES: dict[str, dict] = {
    "display": {"title": "Decoration, figurine", "text": "Statue, ornament, gift. Looks come first.", "marks": (5, 2, 1),
                "layer": 0.3, "walls": 1.2, "shell": 0.8, "infill": 10.0, "outer": 0.7, "inner": 0.9},
    "draft": {"title": "Quick prototype", "text": "To check a shape or a size. Time comes first.", "marks": (1, 2, 5),
              "layer": 0.7, "walls": 0.85, "shell": 0.8, "infill": 10.0, "outer": 1.4, "inner": 1.5},
    "daily": {"title": "Everyday object", "text": "Box, storage, light holder. A bit of everything.", "marks": (3, 3, 3),
              "layer": 0.5, "walls": 1.3, "shell": 1.0, "infill": 15.0, "outer": 1.0, "inner": 1.0},
    "strong": {"title": "Strong part", "text": "Hook, bracket, tool. It has to hold.", "marks": (3, 5, 2),
               "layer": 0.5, "walls": 2.2, "shell": 1.4, "infill": 40.0, "outer": 0.9, "inner": 0.9},
    "fit": {"title": "Part that fits", "text": "Shaft, clip, gear. Sizes come first.", "marks": (4, 4, 1),
            "layer": 0.4, "walls": 1.7, "shell": 1.0, "infill": 25.0, "outer": 0.6, "inner": 0.8},
    "container": {"title": "Container", "text": "Pot, tray, flower pot cover. Walls without holes.", "marks": (4, 4, 1),
                  "layer": 0.375, "walls": 1.8, "shell": 1.2, "infill": 30.0, "outer": 0.7, "inner": 0.8},
    "full": {"title": "Solid block", "text": "Wedge, weight, part to drill or tap. Full of plastic.", "marks": (3, 5, 1),
             "layer": 0.5, "walls": 1.3, "shell": 1.0, "infill": 100.0, "outer": 0.9, "inner": 0.9},
}
LIFTS = ("ABS", "ASA", "HIPS", "PC", "PA", "PP")          # corners that lift from the bed while cooling
SOFT = ("TPU", "TPE")
PROFILE = "profile:"
STEEP = 38.0                                             # degrees from the horizontal under which a slope sags
SPAN = 5.0                                               # mm: narrower than this, a slope or the top of a hole holds by itself


@dataclass
class Shape:
    """What a part looks like, once laid down."""
    size: tuple[float, float, float]
    contact: float                                       # mm² on the bed
    base: float                                          # smallest width of what touches the bed, mm
    islands: int = 0                                     # pieces that start in the air
    hanging: float = 0.0                                 # mm² that nothing holds, not even a bridge
    sloping: float = 0.0                                 # mm² of undersides too flat and too wide to hold
    gentle: float = 0.0                                  # share of the top that is a gentle slope, 0 to 1

    inside: float = 1.0                                  # share of its shadow that lies low inside: a bowl has one, a full block none
    single: bool = False                                 # one outline without a hole on every layer

    @property
    def needs_support(self) -> bool:
        return self.islands > 0 or self.hanging > 12 or self.sloping > 0


@dataclass
class Decision:
    values: dict = field(default_factory=dict)           # settings of the object
    why: list[tuple[str, str]] = field(default_factory=list)          # (what, reason), in the order to show them
    about: list[str] = field(default_factory=list)       # the setting that each of them is about
    advice: list[str] = field(default_factory=list)
    turn: bool = False                                   # it would need no support once turned

    def say(self, key: str, what: str, reason: str) -> None:
        self.about.append(key)
        self.why.append((what, reason))


def key_of(project, item) -> str:
    """Changes with the shape and the way it is laid down, not with its place."""
    m = np.round(np.asarray(item.matrix(), float), 4) + 0.0
    return hashlib.sha1(item.mesh.encode() + m.tobytes()).hexdigest()


def _wide(tri: np.ndarray) -> float:
    """Area, seen from above, of the places where a square of SPAN mm fits in these triangles."""
    if not len(tri):
        return 0.0
    cell = max(0.5, float(np.ptp(tri.reshape(-1, 3)[:, :2], axis=0).max()) / 600)
    on = engine.shadow(tri, cell, whole=False)[0]
    k = max(2, round(SPAN / cell))
    if min(on.shape) < k:
        return 0.0
    s = np.zeros((on.shape[0] + 1, on.shape[1] + 1), np.int32)
    s[1:, 1:] = on.cumsum(0).cumsum(1)
    full = s[k:, k:] - s[:-k, k:] - s[k:, :-k] + s[:-k, :-k] >= 0.97 * k * k
    return float(full.sum()) * cell * cell


def look(tri: np.ndarray, area: float, base: float, stop=None) -> Shape:
    """``tri``: triangles lying on z = 0. Sliced coarsely, to see what each layer lies on."""
    t = np.asarray(tri, float)
    size = np.ptp(t.reshape(-1, 3), axis=0)
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    a = np.linalg.norm(n, axis=1)
    z = n[:, 2] / np.maximum(a, 1e-12)
    a = a / 2
    high = t[:, :, 2].min(1) > 0.3
    sloping = _wide(np.asarray(tri, np.float32)[high & (z < -math.cos(math.radians(STEEP))) & (z > -math.cos(math.radians(4)))])
    up = z > math.cos(math.radians(45))
    gentle = float(a[up & (z < math.cos(math.radians(2)))].sum() / max(a[z > 0.05].sum(), 1e-9))
    low = (z > 0.7) & (t[:, :, 2].mean(1) < 0.5 * size[2]) & (t[:, :, 2].min(1) > 0.2)
    inside = float((a * z)[low].sum() / max((a * z)[z > 0].sum(), 1e-9))
    out = Shape(tuple(float(v) for v in size), area, base, sloping=sloping, gentle=gentle, inside=inside)
    if "print_check" not in schema.BY_KEY:               # the engine then only sees flat undersides as slopes
        flat = float(a[high & (z <= -math.cos(math.radians(4)))].sum())
        out.hanging = flat if flat > 100 else 0.0
        return out
    bed = float(max(size[:2])) + 60
    step = max(0.2, float(size[2]) / 400)
    cfg = schema.resolve({"layer_height": step, "first_layer_height": step, "nozzle_diameter": max(0.4, step * 1.4), "wall_count": 1, "top_layers": 0, "bottom_layers": 0,
                          "infill_density": 0.0, "skirt_loops": 0, "support_enable": False, "print_check": True, "gap_fill": False, "adaptive_walls": False,
                          "avoid_crossing_walls": False, "detect_overhangs": False, "bed_x": bed, "bed_y": bed, "bed_z": float(size[2]) + 10})
    try:
        seen = engine.run(cfg, [engine.MeshInput(np.asarray(tri, np.float32), cfg, [(bed / 2, bed / 2)])], stop)
    except engine.EngineError:                           # nothing printable: the real slicing will say why
        return out
    walls = (seen.moves[:, 9] == engine.ROLES.index("Outer wall")) | (seen.moves[:, 9] == engine.ROLES.index("Overhang"))
    starts = np.flatnonzero(walls & ~np.r_[False, walls[:-1]])
    out.single = bool((np.histogram(starts, np.r_[seen.layers[:, 3], seen.layers[-1, 4]])[0] == 1).all())
    out.islands = sum(1 for n_ in seen.notes if n_[0] == "float" and n_[3] > 0.05)
    out.hanging = float(sum(n_[3] for n_ in seen.notes if n_[0] == "hang"))
    return out


def material(cfg: dict) -> str:
    """PLA, PETG, PA… without the fibres: PA-CF counts as PA."""
    return cfg["filament_type"].upper().replace("_", "-").split("-")[0].split(" ")[0]


def turned(project, item):
    """A copy of the part laid on the face that leaves the least in the air."""
    import copy
    other = copy.deepcopy(item)
    project.auto_orient(other)
    return other


def title(use: str) -> str:
    return use[len(PROFILE):] if use.startswith(PROFILE) else USES[use]["title"] if use in USES else ""


def known(use: str) -> bool:
    return use in USES or use.startswith(PROFILE) and use[len(PROFILE):] in profiles.names(profiles.OBJECT)


def decide(project, plate, item, use: str, shape: Shape, better: Shape | None = None) -> Decision:
    """``better``: the shape of the same part once turned, when it needs supports as it is."""
    machine = project.slot_config(plate, item.slot)
    d = _mine(use[len(PROFILE):]) if use.startswith(PROFILE) else _values(project, plate, item, use, shape, machine)
    _holding(d, item, shape, better, machine)
    _advice(d, item, use, shape, machine)
    return d


def _mine(name: str) -> Decision:
    values = profiles.get(profiles.OBJECT, name)
    return Decision(dict(values), [("Your own profile", f"{len(values)} settings, as you saved them")])


def _values(project, plate, item, use: str, s: Shape, machine: dict) -> Decision:
    u, d = USES[use], Decision()
    nozzle, line = float(machine["nozzle_diameter"]), float(machine["nozzle_diameter"]) * 1.1
    kind = material(machine)
    fibres = "CF" in machine["filament_type"].upper() or "GF" in machine["filament_type"].upper()
    height = round(min(max(u["layer"] * nozzle, 0.06), 0.75 * nozzle), 2)
    if fibres:
        height = max(height, round(0.45 * nozzle, 2))    # fibres clog under thin layers
    walls = max(2, round(u["walls"] / line))
    shell = max(3, math.ceil(u["shell"] / height - 0.01))
    v = d.values
    v.update(layer_height=height, adaptive_layers=False, wall_count=walls, top_layers=shell, bottom_layers=max(3, shell - 1), top_thickness=round(u["shell"], 2),
             infill_density=u["infill"], infill_pattern="rectilinear" if use == "full" else "gyroid", spiral_vase=False, fuzzy_skin=False, ironing=False,
             wall_order="outer_first" if use == "fit" else "inner_first")
    calm = 0.6 if kind in SOFT else 1.0
    for keys, factor in ((("outer_wall_speed", "top_surface_speed", "gap_fill_speed"), u["outer"]), (("inner_wall_speed", "infill_speed", "solid_infill_speed"), u["inner"])):
        for k in keys:
            v[k] = round(float(machine[k]) * factor * calm, 1)
    if use == "container":
        v["infill_overlap"] = 30.0

    d.say("layer_height", f"Layers of {height:g} mm", {"display": "thin, so that the steps hardly show", "draft": "thick, to have fewer of them", "daily": "the usual height for this nozzle",
                                               "strong": "neither thin nor thick: the layers weld well", "fit": "rather thin, for exact sizes",
                                               "container": "rather thin, for tight walls", "full": "neither thin nor thick: the layers weld well"}[use])
    if use == "container" and s.inside < 0.05:
        alone = sum(len(i.copies) for i in plate.items if i.kind == "part") == 1
        if alone and s.single and not s.needs_support:
            v.update(spiral_vase=True, outer_wall_width=round(1.5 * nozzle, 2), bottom_layers=max(5, v["bottom_layers"]))
            d.say("spiral_vase", "Printed as a vase", "this model is a full block: one thick wall goes up around it, without a seam")
            return d
        d.advice.append("This model is a full block, it cannot hold anything" if not s.single or s.needs_support else "This model is a full block: alone on its plate, it could be printed as a vase")
    d.say("wall_count", f"{walls} walls, {walls * line:.1f} mm", {"strong": "strength comes from the walls more than from the infill", "container": "several lines side by side leave fewer leaks",
                                                          "fit": "stiff walls keep their shape", "draft": "just enough to hold"}.get(use, "enough for a part that is handled"))
    d.say("infill_density", f"Infill of {u['infill']:g} %", {"strong": "holds the walls together", "draft": "only there to hold the top", "display": "only there to hold the top",
                                                 "full": "no hollow left inside"}.get(use, "holds the top and the walls"))
    if use == "display" and not project.extra and s.gentle > 0.15:
        v.update(adaptive_layers=True, adaptive_min_height=round(max(0.06, 0.2 * nozzle), 2), adaptive_max_height=round(min(0.75 * nozzle, height * 1.35), 2))
        d.say("adaptive_layers", "Layers that adapt", "thinner on the gentle slopes of this part")
    if use == "fit":
        d.say("wall_order", "Outer wall first", "its place does not depend on the lines before it")
    if kind in SOFT:
        d.say("outer_wall_speed", "Slower", "a flexible filament is pushed slowly")
    return d


def _holding(d: Decision, item, s: Shape, better: Shape | None, machine: dict) -> None:
    """Supports and brim: they depend on the part more than on its use."""
    v = d.values
    if "support_enable" not in v:
        v["support_enable"] = s.needs_support
        if s.needs_support:
            v["support_type"] = "grid" if s.hanging > 400 and not s.islands else "tree"
            d.say("support_enable", "Supports", "some of it starts in the air" if s.islands else "it has a wide ceiling" if s.hanging > 400 else "some of it would sag")
            d.turn = better is not None and not better.needs_support
        else:
            d.say("support_enable", "No support", "nothing hangs in the air")
    if "brim_width" not in v:
        lifts = material(machine) in LIFTS and max(s.size[:2]) > 30
        shaky = s.size[2] > 15 and (s.base <= 0 or s.size[2] / max(s.base, 1e-6) > 4 or s.contact < 60)
        v["brim_width"] = 6.0 if lifts else 5.0 if shaky else 0.0
        if lifts or shaky:
            d.say("brim_width", "Brim", "this material tends to lift from the bed" if lifts else "high for its foot, it could come off")


def _advice(d: Decision, item, use: str, s: Shape, machine: dict) -> None:
    kind = material(machine)
    d.advice += NEEDS.get(machine["filament_type"].upper(), NEEDS.get(kind, ()))
    if use in ("strong", "full"):
        if s.size[2] > 1.5 * max(s.size[:2]):
            d.advice.append("It stands up: it breaks more easily between two layers. Lay it down if it is pulled or bent")
        if kind == "PLA":
            d.advice.append("PLA goes soft from about 60 °C: not for a car in the sun. PETG or ASA hold better")
        d.advice.append("The strength is not calculated: never trust the safety of someone to it")
    if use == "full" and max(s.size[:2]) > 80:
        d.advice.append("Long and full: the corners may lift while cooling, watch the first layers")
    if use == "fit":
        d.advice.append("The play depends on your printer: print a small test of the fit first")
    if use == "container":
        d.advice.append("Tight is not certain: fill it with water over a sink first. Not made for food")


# ------------------------------------------------------------ on the object
def apply(item, d: Decision, use: str) -> None:
    """Writes the decision in the settings of the object. What was written before is taken back first; the rest is kept."""
    clear(item)
    item.use, item.auto = use, dict(d.values)
    item.overrides.update(d.values)


def clear(item) -> None:
    for k, v in item.auto.items():
        if item.overrides.get(k) == v:
            del item.overrides[k]
    item.use, item.auto = "", {}


def changed(item) -> bool:
    """A setting written by the simple mode was changed by hand since."""
    return any(item.overrides.get(k) != v for k, v in item.auto.items())
