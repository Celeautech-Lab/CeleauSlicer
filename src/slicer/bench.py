"""Test benches: pieces that show a setting at several values, like the material tests of laser cutters.

A bench has one or two axes. The first one goes up the height of a tower, from tile to tile, or is
drawn in the piece itself (angle, length, gap); the second one gives a row of tiles, a tower each,
or a plate each when it changes the whole machine. The value is printed in relief on every step.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

import extras
from slicer import schema
from slicer.solids import box
from slicer.project import Item, Plate, Project

# What the engine can change for the whole plate at a given height.
BY_HEIGHT = {"nozzle_temperature", "bed_temperature", "fan_min", "fan_max", "fan_bridge", "fan_layer_time", "slow_layer_time", "min_print_speed",
             "flow_ratio", "pressure_advance", "max_volumetric_speed", "retraction_length", "retraction_speed", "deretraction_speed",
             "retraction_min_travel", "restart_extra", "restart_extra_from", "coast_volume", "z_hop", "wipe_distance", "travel_speed", "travel_speed_z", "default_acceleration", "outer_wall_acceleration",
             "top_surface_acceleration", "bridge_acceleration", "travel_acceleration"}
# What it reads once for a whole object.
WHOLE = {"layer_height", "adaptive_layers", "adaptive_quality", "adaptive_min_height", "adaptive_max_height", "exact_height", "layer_profile", "spiral_vase",
         "xy_compensation", "elephant_foot", "paint_depth", "brick_layers", "fuzzy_skin_thickness", "fuzzy_skin_distance", "tree_infill",
         "tree_infill_angle", "infill_every", "infill_thickest", "scarf_seam", "hole_compensation", "hole_max", "brim_width", "brim_gap"}
CLEAN = {"adaptive_layers": False, "layer_profile": "", "spiral_vase": False, "support_enable": False, "exact_height": False, "curved_tops": False, "one_by_one": False,
         "part_numbers": False, "fuzzy_skin": False, "tall_from": 0.0, "draft_shield": False}
GAP = 4.0
MOST = {"height": 16, "tile": 60, "plate": 6, "drawn": 16}


# ---------------------------------------------------------------- pieces
#       0
#     5   1
#       6
#     4   2
#       3
_SEGMENTS = {"0": "012345", "1": "12", "2": "01643", "3": "01623", "4": "5612", "5": "05623", "6": "054326", "7": "012", "8": "0123456", "9": "650123", "-": "6"}


def _strokes(text: str, k: float) -> tuple[list[tuple[float, float, float, float]], float]:
    """Rectangles of a number in relief, 5 mm high and 0.8 mm thick times ``k``, and its width."""
    w, h, t = 2.9 * k, 5.0 * k, 0.8 * k
    at = {"0": (0, h - t, w, h), "1": (w - t, h / 2 - t / 2, w, h), "2": (w - t, 0, w, h / 2 + t / 2), "3": (0, 0, w, t),
          "4": (0, 0, t, h / 2 + t / 2), "5": (0, h / 2 - t / 2, t, h), "6": (0, h / 2 - t / 2, w, h / 2 + t / 2)}
    out, x = [], 0.0
    for ch in text:
        if ch == ".":
            out.append((x, 0, x + t, t))
            x += 2 * t
            continue
        out += [(x + a, b, x + c, d) for a, b, c, d in (at[s] for s in _SEGMENTS.get(ch, ""))]
        x += w + 1.3 * t
    return out, max(0.0, x - 1.3 * t)


def _width(text: str, k: float) -> float:
    return _strokes(text, k)[1]


def _front(text: str, x: float, y: float, z: float, k: float) -> list[np.ndarray]:
    """Number on a face turned to the front, centred on x, z."""
    boxes, w = _strokes(text, k)
    return [box(c - a, 0.8, d - b, (x - w / 2 + a, y - 0.6, z - 2.5 * k + b)) for a, b, c, d in boxes]


def _flat(text: str, x: float, y: float, z: float, k: float) -> list[np.ndarray]:
    """Number lying on a face turned up, centred on x, y."""
    boxes, w = _strokes(text, k)
    return [box(c - a, d - b, 0.8, (x - w / 2 + a, y - 2.5 * k + b, z - 0.2)) for a, b, c, d in boxes]


def _solid(outline: list[tuple[float, float]], x0: float, x1: float) -> np.ndarray:
    """Convex outline in (y, z), counter-clockwise seen from +X, extruded along X."""
    p = np.array(outline, float)
    lo, hi = np.c_[np.full(len(p), x0), p], np.c_[np.full(len(p), x1), p]
    out = []
    for i in range(1, len(p) - 1):
        out += [np.stack([hi[0], hi[i], hi[i + 1]]), np.stack([lo[0], lo[i + 1], lo[i]])]
    for i in range(len(p)):
        j = (i + 1) % len(p)
        out += [np.stack([lo[i], lo[j], hi[j]]), np.stack([lo[i], hi[j], hi[i]])]
    return np.array(out, np.float32)


def _turned(profile: list[tuple[float, float]], x: float, y: float, n: int = 48) -> np.ndarray:
    """Solid of revolution: (radius, z) from the bottom to the top, starting and ending on the axis."""
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    ring = [np.c_[x + r * np.cos(a), y + r * np.sin(a), np.full(n, z)] for r, z in profile]
    out = []
    for (r0, _z0), (r1, _z1), lo, hi in zip(profile, profile[1:], ring, ring[1:]):
        ln, hn = np.roll(lo, -1, 0), np.roll(hi, -1, 0)
        if r0:
            out.append(np.stack([lo, ln, hn], 1))
        if r1:
            out.append(np.stack([lo, hn, hi], 1))
    return np.concatenate(out).astype(np.float32)


def _pierced(x: float, y: float, side: float, hole: list[tuple[float, float]], n: int = 64) -> np.ndarray:
    """Square block centred on x, y, with a round hole through it: (radius, z) from the bottom to the top."""
    a = np.linspace(0, 2 * np.pi, n, endpoint=False) + np.pi / 4
    c = np.c_[np.cos(a), np.sin(a)]
    sq = c / np.abs(c).max(1)[:, None] * side / 2

    def at(xy, z):
        return np.c_[xy + [x, y], np.full(n, z)]
    out = []

    def band(p, q):                                       # p, q: rings; the outside is on the right when going round
        pn, qn = np.roll(p, -1, 0), np.roll(q, -1, 0)
        out.extend((np.stack([p, pn, qn], 1), np.stack([p, qn, q], 1)))
    low, high = hole[0], hole[-1]
    band(at(sq, low[1]), at(sq, high[1]))                 # sides
    band(at(sq, high[1]), at(c * high[0], high[1]))       # top
    band(at(c * low[0], low[1]), at(sq, low[1]))          # bottom
    for (r0, z0), (r1, z1) in zip(hole, hole[1:]):
        band(at(c * r1, z1), at(c * r0, z0))              # hole
    return np.concatenate(out).astype(np.float32)


def _tag(text: str, x: float, y: float, k: float, thick: float = 1.0) -> list[np.ndarray]:
    """Small plate on the bed that carries a number, centred on x; ``y``: its back edge."""
    if not text:
        return []
    w = _width(text, k) + 2
    return [box(w, 5 * k + 2.2, thick, (x - w / 2, y - 5 * k - 2, 0)), *_flat(text, x, y - 2.5 * k - 1, thick, k)]


def _tower(labels: list[str], tag: str, k: float) -> tuple[np.ndarray, list[float]]:
    """Bridge, two overhangs and a small cone on every floor."""
    step, leg = max(10.0, 5 * k + 3), max(12.0, max(_width(t, k) for t in labels) + 1.2)
    right = leg + 22
    parts, zs = [box(right + leg + 4, 14, 1, (-2, -2, 0)), *_tag(tag, (right + leg) / 2, -1.8, k)], []
    for n, text in enumerate(labels):
        z = 1 + n * step
        zs.append(z)
        parts += [box(leg, 10, step, (0, 0, z)), box(leg, 10, step, (right, 0, z)), box(right + leg, 10, 2, (0, 0, z + step - 2)),
                  _turned([(0, z - 0.2), (2.5, z - 0.2), (0.9, z + step - 4), (0, z + step - 4)], leg + 11, 5, 32), *_front(text, leg / 2, 0, z + step / 2, k)]
        for side, angle in ((-1, 45), (1, 30)):           # from the horizontal
            y = _solid([(0, z + step - 3 - 5 * math.tan(math.radians(angle))), (5, z + step - 3), (5, z + step - 2), (0, z + step - 2)], 0, 10)
            x = y[..., 1] * side + (0 if side < 0 else right + leg)
            wing = np.stack([x, y[..., 0], y[..., 2]], -1)
            parts.append(wing if side < 0 else wing[:, ::-1])
    return np.concatenate(parts).astype(np.float32), zs


def _corner(labels: list[str], tag: str, k: float) -> tuple[np.ndarray, list[float]]:
    """Square printed as walls only: corners, long straight lines."""
    step, side = max(6.0, 5 * k + 1.4), 50.0
    parts = [box(side, side, step * len(labels)), *_tag(tag, side / 2, 0.2, k, 0.8)]
    for n, text in enumerate(labels):
        parts += _front(text, side / 2, 0, n * step + step / 2 + (0.4 if not n else 0), k)
    return np.concatenate(parts).astype(np.float32), [n * step for n in range(len(labels))]


def _strings(labels: list[str], tag: str, k: float) -> tuple[np.ndarray, list[float]]:
    """A post with the values and two thin ones: strings show between them."""
    step, post = max(7.0, 5 * k + 1.6), max(10.0, max(_width(t, k) for t in labels) + 1.2)
    parts, zs = [box(post + 44, 13, 1, (-2, -2, 0)), *_tag(tag, post / 2 + 20, -1.8, k)], []
    for n, text in enumerate(labels):
        z = 1 + n * step
        zs.append(z)
        parts += [box(post, 9, step, (0, 0, z)), *_front(text, post / 2, 0, z + step / 2, k)]
    top = 1 + len(labels) * step
    parts += [_turned([(0, 0.8), (3, 0.8), (3, top), (0, top)], post + 20, 4.5, 40), _turned([(0, 0.8), (2.5, 0.8), (2.5, top), (0, top)], post + 38, 4.5, 40)]
    return np.concatenate(parts).astype(np.float32), zs


def _tubes(labels: list[str], tag: str, k: float, far: float = 30.0) -> tuple[np.ndarray, list[float]]:
    """A post with the values, a tube always reached after a long travel, and three close ones: the middle one after a short travel.
    One wall each: every layer starts right after a travel, at the back."""
    step, post, near, d = max(7.0, 5 * k + 1.6), max(11.0, max(_width(t, k) for t in labels) + 1.4), 5.0, 12.0
    at = [post + far + d / 2, post + 2 * far + 1.5 * d, post + 2 * far + 2.5 * d + near, post + 2 * far + 3.5 * d + 2 * near]
    parts, zs, top = [box(at[-1] + d / 2 + 4, d + 4, 1, (-2, -2, 0)), *_tag(tag, at[0], -1.8, k)], [], 1 + len(labels) * step
    for n, text in enumerate(labels):
        zs.append(1 + n * step)
        parts += _front(text, post / 2, 0, zs[-1] + step / 2, k)
    parts.append(box(post, d, top - 0.8, (0, 0, 0.8)))
    parts += [_turned([(0, 0.8), (d / 2, 0.8), (d / 2, top), (0, top)], x, d / 2, 64) for x in at]
    return np.concatenate(parts).astype(np.float32), zs


def _wall(labels: list[str], tag: str, k: float, length: float = 140.0) -> tuple[np.ndarray, list[float]]:
    """Long ring of one wall, with a post for the values: the flow is reached on the straight lines."""
    step, r, post = max(6.0, 5 * k + 1.4), 9.0, max(_width(t, k) for t in labels) + 2
    a = np.linspace(np.pi / 2, 3 * np.pi / 2, 25)
    left, right = np.c_[r * np.cos(a), r + r * np.sin(a)], np.c_[length - 2 * r - r * np.cos(a), r - r * np.sin(a)]
    ring, top = np.concatenate([left, right]), step * len(labels)
    n, mid = len(ring), ring.mean(0)
    lo, hi = np.c_[ring, np.zeros(n)], np.c_[ring, np.full(n, top)]
    ln, hn = np.roll(lo, -1, 0), np.roll(hi, -1, 0)
    c0, c1 = np.tile([*mid, 0.0], (n, 1)), np.tile([*mid, top], (n, 1))
    out = [np.concatenate([np.stack([lo, ln, hn], 1), np.stack([lo, hn, hi], 1), np.stack([c0, ln, lo], 1), np.stack([c1, hi, hn], 1)])]
    x = length / 2 - r
    out += [box(post, 6, top, (x - post / 2, -14, 0)), *_tag(tag, x, -13.8, k, 0.8)]
    for q, text in enumerate(labels):
        out += _front(text, x, -14, q * step + step / 2 + (0.4 if not q else 0), k)
    return np.concatenate(out).astype(np.float32), [q * step for q in range(len(labels))]


def _tile(a: str, b: str, k: float) -> np.ndarray:
    """Square with a large top face, and its values on a small plate in front of it."""
    lines, side = [t for t in (a, b) if t], 22.0
    wide, deep = max([side] + [_width(t, k) + 2 for t in lines]), len(lines) * (5 * k + 1.4) + 1
    parts = [box(side, side, 3.0, ((wide - side) / 2, 0, 0)), box(wide, deep + 0.2, 1.2, (0, -deep, 0))]
    for n, text in enumerate(lines):
        parts += _flat(text, wide / 2, -1 - 2.5 * k - n * (5 * k + 1.4), 1.2, k)
    return np.concatenate(parts).astype(np.float32)


def _cube(a: str, b: str, k: float) -> np.ndarray:
    """Cube with its values on the front face."""
    lines = [t for t in (a, b) if t]
    side = max([20.0] + [_width(t, k) + 3 for t in lines])
    high = max(12.0, len(lines) * (5 * k + 1.6) + 2)
    parts = [box(side, side, high)]
    for n, text in enumerate(lines):
        parts += _front(text, side / 2, 0, high - 1.5 - 2.5 * k - n * (5 * k + 1.6), k)
    return np.concatenate(parts).astype(np.float32)


def _overhangs(values: list[float], labels: list[str], tag: str, k: float) -> np.ndarray:
    """Slopes side by side, from the steepest to the flattest; angles from the horizontal, like the setting of the supports."""
    wide, reach = max(10.0, max(_width(t, k) for t in labels) + 2.4), 16.0
    parts, deep = [], 5 * k + 3
    for n, (angle, text) in enumerate(zip(values, labels)):
        a, x = math.radians(angle), n * wide
        tip, top = -reach * math.cos(a), 2 + reach * math.sin(a) + 1.2
        parts += [box(wide + 0.1, deep, top, (x, 0, 0)), _solid([(0.1, 2), (0.1, top), (tip, top), (tip, top - 1.2)], x + 0.4, x + wide - 0.4),
                  *_flat(text, x + wide / 2, deep / 2, top, k)]
    if tag:                                               # behind, where nothing hangs over it
        w = _width(tag, k) + 2
        x = len(values) * wide / 2
        parts += [box(w, 5 * k + 2.2, 1.0, (x - w / 2, deep - 0.2, 0)), *_flat(tag, x, deep + 1 + 2.5 * k, 1.0, k)]
    return np.concatenate(parts).astype(np.float32)


def _bridges(values: list[float], labels: list[str], tag: str, k: float) -> np.ndarray:
    """Bridges side by side, from the shortest to the longest."""
    pitch, block = max(9.0, 5 * k + 2.5), max(_width(t, k) for t in labels) + 2.4
    parts = [box(block, pitch * len(values), 8.0)]
    for n, (length, text) in enumerate(zip(values, labels)):
        y = n * pitch + (pitch - 6) / 2
        parts += [box(block + length + 6, 6, 0.8, (0, y, 0)), box(6, 6, 8, (block + length, y, 0)), box(length + 1, 6, 1.4, (block - 0.5, y, 6.6)),
                  *_flat(text, block / 2, n * pitch + pitch / 2, 8.0, k)]
    return np.concatenate([*parts, *_tag(tag, block / 2 + 4, 0.2, k)]).astype(np.float32)


def _fits(values: list[float], labels: list[str], tag: str, k: float) -> np.ndarray:
    """Pins of 10 mm printed inside their holes, each with its gap all around."""
    cell, high, per_row = max(17.0, max(_width(t, k) for t in labels) + 2), 8.0, 5
    deep, parts = 5 * k + 2.4, []
    for n, (gap, text) in enumerate(zip(values, labels)):
        x, y, r = (n % per_row) * cell, -(n // per_row) * (cell + deep), 5.0 + gap
        parts += [_pierced(x, y, cell + 0.1, [(r + 0.6, 0), (r + 0.6, 0.4), (r, 1.0), (r, high)]), box(cell + 0.1, deep + 0.2, high, (x - cell / 2, y - cell / 2 - deep, 0)),
                  *_flat(text, x, y - cell / 2 - deep / 2, high, k), _turned([(0, 0), (5, 0), (5, high + 0.6), (0, high + 0.6)], x, y, 64), box(9, 3, 5, (x - 4.5, y - 1.5, high + 0.4))]
    return np.concatenate(parts).astype(np.float32)


# ---------------------------------------------------------------- recipes
@dataclass(frozen=True)
class Shape:
    title: str
    kind: str                                             # height: floors; tile: one piece per value; drawn: the values are in the piece
    make: object
    overrides: dict = field(default_factory=dict)


HOLLOW = {"wall_count": 2, "top_layers": 0, "top_thickness": 0.0, "bottom_layers": 2, "infill_density": 0.0, "seam_position": "rear", "slow_layer_time": 0.0}
SHAPES = {
    "tower": Shape("Tower: bridge, overhangs, cone", "height", _tower),
    "corner": Shape("Hollow square: corners and walls", "height", _corner, {**HOLLOW, "brim_width": 4.0}),
    "strings": Shape("Three posts: strings", "height", _strings, {"slow_layer_time": 4.0}),
    "tubes": Shape("Tubes far and near: start of the lines", "height", _tubes, {**HOLLOW, "wall_count": 1, "bottom_thickness": 1.0, "slow_layer_time": 4.0}),
    "wall": Shape("Long ring of one wall: flow", "height", _wall, {**HOLLOW, "wall_count": 1, "bottom_layers": 0, "brim_width": 5.0}),
    "tile": Shape("Tile: top face", "tile", _tile),
    "cube": Shape("Cube: walls and size", "tile", _cube),
    "overhang": Shape("Slopes side by side", "drawn", _overhangs),
    "bridge": Shape("Bridges side by side", "drawn", _bridges),
    "fit": Shape("Pins in their holes", "drawn", _fits, {"brim_width": 0.0}),
}
DRAWN = {"overhang": ("Angle of the slope", "°", 5, 85, 0), "bridge": ("Length of the bridge", "mm", 3, 150, 0), "fit": ("Gap all around", "mm", 0.02, 1.5, 2)}


@dataclass(frozen=True)
class Recipe:
    key: str
    title: str
    tip: str                                              # what to look at, once printed
    shape: str
    a: str = ""                                           # setting of the first axis; empty: drawn in the piece
    b: str = ""
    overrides: dict = field(default_factory=dict)
    target: str = ""                                      # setting that receives the value of a drawn axis
    margin: float = 1.0


_RECIPES = (
    Recipe("temperature", "Nozzle temperature", "Keep the floor with the straightest bridge, the cleanest overhangs and no strings, then try to break the tower: a floor that snaps off is too cold.", "tower", "nozzle_temperature"),
    Recipe("stringing", "Stringing", "Keep the lowest floor without strings between the posts: a longer retraction wears the filament and clogs the nozzle.", "strings", "retraction_length"),
    Recipe("pressure_advance", "Pressure advance", "Keep the floor with sharp corners: a bulge asks for more, a hollow or a gap for less.", "corner", "pressure_advance",
           overrides={"outer_wall_speed": 100.0, "inner_wall_speed": 100.0}),
    Recipe("restart", "Restart after a travel", "Look at the back of the tubes, where each layer starts: a hole asks for more, a blob for less. Keep the best floor of the lone tube, reached after a long travel. If the middle one of the three close tubes has a blob there, set “Whole from a travel of” to the distance between the far tubes. Set the temperature, the retraction and the pressure advance first.",
           "tubes", "restart_extra"),
    Recipe("coast", "Early stop", "Look at the back of the tubes, where each layer ends, and between them. Keep the lowest floor without strings nor blobs: a hole at the end of the layers asks for less. Set the temperature and the flow first.",
           "tubes", "coast_volume"),
    Recipe("flow", "Flow", "Keep the tile with the smoothest top: ridges ask for less, gaps between the lines for more.", "tile", "flow_ratio", overrides={"infill_density": 100.0, "top_surface_speed": 40.0}),
    Recipe("max_flow", "Highest flow", "Keep the highest floor whose wall stays regular and glossy. 10 % less is written in the profile, as a margin.", "wall", "max_volumetric_speed", margin=0.9),
    Recipe("ringing", "Acceleration", "Look at the walls after each corner, in low light: keep the highest floor without waves.", "corner", "outer_wall_acceleration", overrides={"outer_wall_speed": 100.0, "inner_wall_speed": 100.0}),
    Recipe("overhang", "Overhangs", "Keep the smallest angle whose underside is still clean: supports will only be put under flatter slopes.", "overhang", target="support_threshold"),
    Recipe("bridge", "Bridges", "Keep the longest bridge that does not sag.", "bridge", target="support_bridge_max"),
    Recipe("top", "Top surface", "Keep the tile with the smoothest top.", "tile", "flow_ratio", "top_surface_speed"),
    Recipe("ironing", "Ironing", "Keep the tile with the smoothest top: ridges ask for less flow, pits for more.", "tile", "ironing_flow", "ironing_speed", {"ironing": True}),
    Recipe("fit", "Fit of two parts", "Turn the pins: the smallest gap that turns is the one to draw around your moving parts, the largest one that holds is for parts to press in.", "fit"),
    Recipe("grid", "Free grid", "Two settings of your choice, on the piece that shows them.", "tile", "outer_wall_speed", "layer_height"),
)
RECIPES = tuple(r for r in _RECIPES if all(k in schema.BY_KEY for k in (r.a, r.b) if k))              # a setting can come from an extra
BY_KEY = {r.key: r for r in RECIPES}


@dataclass
class Axis:
    """``key``: a setting, or empty when the values are drawn in the piece."""
    key: str
    values: list

    @property
    def labels(self) -> list[str]:
        if all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in self.values):
            return [f"{v:g}" if abs(v) < 1e5 else str(int(v)) for v in self.values]
        return [str(n + 1) for n in range(len(self.values))]


def usable(s) -> bool:
    """Can this setting be an axis?"""
    return not (s.multiline or s.hidden or s.kind == "text" or s.scope == "printer" and s.key not in BY_HEIGHT or s.page in ("Multi", "Ejection", "Support") or s.key in schema.MULTI_KEYS
                or s.key in ("filament_type", "filament_diameter", "filament_density", "release_temperature", "print_check", "part_numbers", "part_number_size"))


def place(key: str, shape: str, first: bool) -> str:
    """Where the values of an axis go: height, tile, plate, or drawn in the piece."""
    kind = SHAPES[shape].kind
    if not key:
        return "drawn"
    s = schema.BY_KEY[key]
    if first and kind == "height" and (key in BY_HEIGHT or s.scope == "process" and s.per_object and key not in WHOLE):
        return "height"
    return "tile" if s.per_object else "plate"


def digits(key: str, shape: str = "") -> int:
    """Decimals that make sense for a setting."""
    if not key:
        return DRAWN[shape][4]
    s = schema.BY_KEY[key]
    if key == "flow_ratio":
        return 3
    if key == "pressure_advance":
        return 4
    if key in ("restart_extra", "coast_volume"):
        return 3
    if s.unit in ("mm", "s"):
        return 2
    return 1 if s.unit in ("mm³/s", "% of the nozzle") or key == "eject_slenderness" else 0


def spread(first: float, last: float, count: int, decimals: int) -> list[float]:
    """``count`` values from one end to the other, rounded, without two the same."""
    if count < 1 or first == last and count > 1:
        raise ValueError("the two ends must be different")
    values = [round(float(v), decimals) for v in np.linspace(first, last, count)]
    return list(dict.fromkeys(values))


def options(key: str) -> list | None:
    """All the values of a setting that is not a number."""
    s = schema.BY_KEY[key]
    if isinstance(s.default, bool):
        return [False, True]
    return [c[0] if isinstance(c, tuple) else c for c in s.choices] if s.choices else None


def _round(first: float, last: float, count: int) -> tuple[float, float, int]:
    """The same range in round steps."""
    step = abs(last - first) / max(1, count - 1)
    size = 10 ** math.floor(math.log10(step))
    step = next(m * size for m in (1, 2, 2.5, 5, 10) if m * size >= step * 0.8)
    a, b = (round(math.floor(min(first, last) / step + 1e-6) * step, 6), round(math.ceil(max(first, last) / step - 1e-6) * step, 6))
    return (a, b, round((b - a) / step) + 1) if first < last else (b, a, round((b - a) / step) + 1)


def suggested(project: Project, key: str, shape: str, first: bool = True, short: bool = False) -> tuple[float, float, int]:
    """First and last value, and how many, around what the profile holds. ``short``: there is a second axis."""
    a, b, n = _suggested(project, key, shape, first, short)
    if not key or key in ("nozzle_temperature", "flow_ratio", "pressure_advance", "layer_height"):
        return a, b, n
    s = schema.BY_KEY[key]
    x, y, m = _round(a, b, n)
    return (max(s.lo, min(s.hi, x)), max(s.lo, min(s.hi, y)), m) if m > 1 else (a, b, n)


def _suggested(project: Project, key: str, shape: str, first: bool, short: bool) -> tuple[float, float, int]:
    if not key:
        return {"overhang": (65, 15, 11), "bridge": (10, 60, 6), "fit": (0.05, 0.4, 8)}[shape]
    c = project.config[schema.BY_KEY[key].scope][key]
    height = place(key, shape, first) == "height"
    fixed = {"nozzle_temperature": (c + 10, c - 20, 7), "pressure_advance": (0.0, 0.1 if c < 0.1 else round(2 * c, 1), 11), "flow_ratio": (c - 0.08, c + 0.08, 9),
             "retraction_length": (0.0 if c <= 1 else 0.5, 2 * c or 2.0, 8), "max_volumetric_speed": (max(4.0, c / 2), max(20.0, 2 * c), 9),
             "outer_wall_acceleration": (max(500.0, c / 2), max(3000.0, 4 * c), 8), "bed_temperature": (c + 10, max(0, c - 20), 4)}
    if key == "layer_height":
        n = project.config["printer"]["nozzle_diameter"]
        return round(0.3 * n, 2), round(0.75 * n, 2), 4
    if key == "restart_extra":               # what is missing at the start of a line, up to 4 mm of it
        printer = project.config["printer"]
        n, most = printer["nozzle_diameter"], 4 * 1.125 * 0.5
        most = most * n * n / (math.pi / 4 * extras.settled({**printer, **project.config["filament"]})["filament_diameter"] ** 2)
        return -most / 5, most, 6
    if key == "coast_volume":                # what a nozzle holds grows with the cube of its diameter
        return 0.0, 4 * project.config["printer"]["nozzle_diameter"] ** 3, 6 if height else 4
    if key in fixed:
        a, b, n = fixed[key]
        if key == "flow_ratio" and (short or not first):
            return c - 0.04, c + 0.04, 5
        return a, b, n if height or key == "flow_ratio" else min(n, 5)
    s = schema.BY_KEY[key]
    c = float(c or s.lo or 1)
    a, b = max(s.lo, c * 0.5), min(s.hi, c * 1.5)
    return (a, b, 6 if height else 4) if a < b else (s.lo, min(s.hi, s.lo + 10), 4)


PLAIN = {"Layers", "Walls", "Infill", "Precision", "Seam", "Material", "Special modes", "Top and bottom", "Ironing", "Filament"}


def name(key: str, say=str) -> str:
    """Name of a setting out of its page: “Speeds · Outer wall”."""
    s = schema.BY_KEY[key]
    return say(s.label) if s.group in PLAIN else f"{say(s.group)} · {say(s.label)}"


def _text(key: str, value, say=str) -> str:
    if isinstance(value, bool):
        return f"{name(key, say)} {'✓' if value else '✗'}"
    if isinstance(value, str):
        return f"{name(key, say)} {say(next((c[1] for c in schema.BY_KEY[key].choices if c[0] == value), value))}"
    unit = schema.BY_KEY[key].unit
    return f"{name(key, say)} {value:g}{' ' + say(unit) if unit else ''}"


def _with(key: str, value) -> dict:
    """A setting and those that go with it."""
    return {key: value, "nozzle_temperature_first": value} if key == "nozzle_temperature" else {key: value, "bed_temperature_first": value} if key == "bed_temperature" else {key: value}


def _check(axis: Axis | None, where: str, shape: str) -> None:
    if axis is None:
        return
    if not axis.values:
        raise ValueError("choose at least one value")
    if len(axis.values) > MOST[where]:
        raise ValueError(f"at most {MOST[where]} values here")
    lo, hi = (schema.BY_KEY[axis.key].lo, schema.BY_KEY[axis.key].hi) if axis.key else DRAWN[shape][2:4]
    for v in axis.values:
        if isinstance(v, (int, float)) and not isinstance(v, bool) and not lo - 1e-9 <= v <= hi + 1e-9:
            raise ValueError(f"the values must stay between {lo:g} and {hi:g}")


def reach(config: dict, value: float, length: float = 122.0) -> tuple[float, float]:
    """Speed that a flow asks on the ring, and the one that the acceleration allows there."""
    area = config["layer_height"] * (config["outer_wall_width"] or 1.125 * config["nozzle_diameter"])
    a = config["outer_wall_acceleration"] or config["default_acceleration"]
    return value / area, math.sqrt(a * length)


def build(project: Project, recipe: str, a: Axis, b: Axis | None = None, shape: str = "", say=str) -> list[Plate]:
    """The plates of a bench, not yet in the project. ValueError says what does not fit. ``say`` translates the names."""
    r = BY_KEY[recipe]
    shape = shape or r.shape
    form = SHAPES[shape]
    first, second = place(a.key, shape, True), place(b.key, shape, False) if b else ""
    if a.key and form.kind == "drawn" or not a.key and form.kind != "drawn":
        raise ValueError("this piece shows another kind of value")
    if b and b.key == a.key:
        raise ValueError("choose two different settings")
    _check(a, first, shape)
    _check(b, second, shape)
    if first == second == "plate":
        raise ValueError("these two settings change the whole plate: put one of them up the height of a tower")
    if (first == "tile" or first == "plate") and form.kind == "height":
        raise ValueError(f"{name(a.key)} cannot change with the height: choose the tile or the cube")
    known = {k: v for k, v in {**CLEAN, **form.overrides, **r.overrides}.items() if k in schema.BY_KEY}
    if shape == "wall":
        n = project.config["printer"]["nozzle_diameter"]
        known.update(layer_height=round(0.6 * n, 2), first_layer_height=round(0.6 * n, 2), outer_wall_width=round(1.3 * n, 2), outer_wall_speed=1000.0, inner_wall_speed=1000.0, infill_speed=1000.0)
    k = max(1.0, project.config["printer"]["nozzle_diameter"] / 0.4)
    alone = a if first == "plate" else b if second == "plate" else None            # one plate per value
    plates = []
    for q, value in enumerate(alone.values if alone else [None]):
        own = {**known, **(_with(alone.key, value) if alone else {})}
        title = say(r.title) if recipe != "grid" else name(a.key, say)
        plate = Plate(title + (f", {_text(alone.key, value, say)}" if alone else ""), overrides=own, count=1)
        columns = a if first == "tile" else None
        rows = b if second == "tile" else None
        extra = alone.labels[q] if alone else ""
        pieces = []                                       # rows of (name, triangles, settings)
        for j, vb in enumerate(rows.values if rows else [None]):
            tag, mine = rows.labels[j] if rows else extra, _with(rows.key, vb) if rows else {}
            label = f", {_text(rows.key, vb, say)}" if rows else ""
            if form.kind == "tile":
                line = []
                for i, va in enumerate(columns.values if columns else [None]):
                    texts = (columns.labels[i] if columns else "", tag) if columns else (tag, "")
                    line.append(((_text(columns.key, va, say) if columns else title) + label, form.make(*texts, k), {**mine, **(_with(columns.key, va) if columns else {})}))
                pieces.append(line)
            elif form.kind == "drawn":
                pieces.append([(title + label, form.make([float(v) for v in a.values], a.labels, tag, k), mine)])
            else:
                room = project.config["printer"]["bed_x"]
                size = {"length": min(140.0, room - 30)} if shape == "wall" else {"far": max(12.0, min(30.0, (room - 100) / 2))} if shape == "tubes" else {}
                tri, zs = form.make(a.labels, tag, k, **size)
                pieces.append([(title + label, tri, mine)])
        if first == "height":
            plate.steps = [[0.0 if n == 0 else round(z, 3), _with(a.key, v)] for n, (z, v) in enumerate(zip(zs, a.values))]
            plate.overrides.update(plate.steps[0][1])
        plate.bench = {"recipe": recipe, "shape": shape, "a": [a.key, list(a.values)], "b": [b.key, list(b.values)] if b else None, "plate": q if alone else None}
        plates.append(plate)
        _lay_out(project, plate, pieces, bool(columns) and not rows)
    return plates


def _lay_out(project: Project, plate: Plate, pieces: list[list[tuple]], wrap: bool) -> None:
    """Rows of pieces in the middle of the bed, the first one in front on the left."""
    cfg = project.plate_config(plate)
    bx, by = cfg["bed_x"], cfg["bed_y"]
    sizes = [np.ptp(t.reshape(-1, 3), axis=0) for line in pieces for _n, t, _o in line]
    brim = 2 * cfg["brim_width"]
    w, d = max(s[0] for s in sizes) + GAP + brim, max(s[1] for s in sizes) + GAP + brim
    if wrap or len(pieces) > 1 and len(pieces[0]) == 1:   # a single axis: as square as the bed allows
        flat = [p for line in pieces for p in line]
        most = max(1, int((bx - 4 + GAP) // w))
        n = min(range(1, most + 1), key=lambda n: max(min(n, len(flat)) * w / bx, math.ceil(len(flat) / n) * d / by))
        pieces = [flat[i:i + n] for i in range(0, len(flat), n)]
    cols = max(len(line) for line in pieces)
    if cols * w - GAP > bx or len(pieces) * d - GAP > by:
        raise ValueError(f"the bench needs {cols * w - GAP:.0f} × {len(pieces) * d - GAP:.0f} mm and the bed has {bx:g} × {by:g}: use fewer values")
    x0, y0 = bx / 2 - (cols - 1) * w / 2, by / 2 - (len(pieces) - 1) * d / 2
    for j, line in enumerate(pieces):
        for i, (text, tri, own) in enumerate(line):
            plate.items.append(Item(text, project.add_mesh(tri), [[round(x0 + i * w, 3), round(y0 + j * d, 3)]], overrides=own))
    names = tuple(i.name for i in plate.items)
    wrong = [p for p in project.problems(plate) if p.startswith(names) or p.startswith("Several filaments")]
    if wrong:
        raise ValueError(wrong[0])


# ---------------------------------------------------------------- once printed
def chosen(project: Project, plate: Plate, i: int, j: int = 0) -> list[tuple[str, object]]:
    """What the best cell writes in the profiles: [(setting, value)]."""
    r, bench = BY_KEY[plate.bench["recipe"]], plate.bench
    out = []
    key, values = bench["a"]
    if key:
        v = values[i]
        if r.margin != 1.0 and key == r.a:
            v = round(v * r.margin, 1)
        out.append((key, v))
    elif r.target in schema.BY_KEY and r.target:
        out.append((r.target, float(values[i])))
    if bench["b"]:
        out.append((bench["b"][0], bench["b"][1][j]))
    return complete(project, out)


def complete(project: Project, values: list[tuple[str, object]]) -> list[tuple[str, object]]:
    """These settings and those that follow them: the first layer keeps its difference of temperature."""
    more, old = [], project.config["filament"]
    for key, v in values:
        for other, first in (("nozzle_temperature", "nozzle_temperature_first"), ("bed_temperature", "bed_temperature_first")):
            if key == other:
                more.append((first, max(0, v + old[first] - old[other])))
    return [(k, schema.coerce(k, v)) for k, v in values + more]


def write(project: Project, values: list[tuple[str, object]]) -> list[tuple[str, object, object]]:
    """Puts these values in the profiles: [(setting, old value, new value)]."""
    out = []
    for key, value in values:
        config = project.config[schema.BY_KEY[key].scope]
        out.append((key, config[key], value))
        config[key] = value
    return out


def apply(project: Project, plate: Plate, i: int, j: int = 0) -> list[tuple[str, object, object]]:
    """Writes the best cell in the profiles."""
    out = write(project, chosen(project, plate, i, j))
    plate.bench["best"] = [i, j]
    return out
