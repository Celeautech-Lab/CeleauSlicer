"""The series project and its ``.celeau`` file.

A project holds everything needed to reopen a series exactly as it was left:
plates (one plate = one body of the series, between two ejections), models,
copies, transforms, settings at the three levels (series, plate, object),
order, quantities, cycles, transition, and the G-code already sliced.

The file is a ZIP archive: ``project.json``, ``meshes/<sha>.f32`` (triangles),
``gcode/<plate>.gcode``. It contains no path of the computer it comes from.
"""

from __future__ import annotations

import base64
import hashlib
import json
import math
import os
import re
import tempfile
import uuid
import zipfile
import zlib
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

import app_info
import extras
from slicer import multi, schema
from slicer.profiles import clean
from slicer.schema import BY_KEY, FILAMENT, PRINTER, PROCESS

FORMAT_VERSION = 4                       # 2: volumes (kind, z); 3: support brush (paint); 4: several filaments
SUFFIX = ".celeau"
SCOPES = (PRINTER, FILAMENT, PROCESS)
NOT_COPIED = {"stacked"}                                  # belongs to the shape of one object, not to the way it is printed


# Colors offered for the filaments, told apart with a color vision deficiency as well.
COLORS = ("#E8E8E8", "#1F77B4", "#FF7F0E", "#2CA02C", "#D62728", "#9467BD", "#F2C500", "#17BECF",
          "#1A1A1A", "#E377C2", "#8C564B", "#7F7F7F", "#AEC7E8", "#98DF8A", "#FFBB78", "#C5B0D5")

# Kinds of items: a printed part, or a volume that changes the parts it crosses.
KINDS = (("part", "Part"), ("negative", "Negative volume"), ("blocker", "Support blocker"),
         ("enforcer", "Support enforcer"), ("infill", "Infill zone"), *extras.volumes())
ENGINE_KIND = {"negative": 1, "blocker": 2, "enforcer": 3, "infill": 4, **{kind: 5 for kind, _name in extras.volumes()}}


class ProjectError(Exception):
    pass


def _id() -> str:
    return uuid.uuid4().hex[:12]


def euler(rx, ry, rz) -> np.ndarray:
    a, b, c = (math.radians(v) for v in (rx, ry, rz))
    x = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    y = np.array([[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]])
    z = np.array([[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]])
    return z @ y @ x


def angles(m) -> list[float]:
    """The three angles, in degrees, whose ``euler`` gives this rotation."""
    m = np.asarray(m, float)
    flat = math.hypot(m[0, 0], m[1, 0])
    b = math.atan2(-m[2, 0], flat)
    if flat > 1e-7:
        a, c = math.atan2(m[2, 1], m[2, 2]), math.atan2(m[1, 0], m[0, 0])
    else:                                       # looking along X: only the sum of the two others counts
        a, c = 0.0, math.atan2(-m[0, 1], m[1, 1])
    return [round(math.degrees(v), 6) + 0.0 for v in (a, b, c)]


def rotation_between(a, b) -> np.ndarray:
    """Rotation that brings the unit vector a onto b."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    v, c = np.cross(a, b), float(a @ b)
    if c < -0.999999:
        axis = np.cross(a, [1, 0, 0] if abs(a[0]) < 0.9 else [0, 1, 0])
        axis /= np.linalg.norm(axis)
        return 2 * np.outer(axis, axis) - np.eye(3)
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + k + k @ k / (1 + c)


@dataclass
class Item:
    """A model on a plate, with its copies."""
    name: str
    mesh: str                                             # key in Project.meshes
    copies: list[list[float]] = field(default_factory=lambda: [[0.0, 0.0]])   # centre X, Y of each copy
    base: list = field(default_factory=lambda: np.eye(3).tolist())            # lay-flat rotation
    rotation: list[float] = field(default_factory=lambda: [0.0, 0.0, 0.0])    # degrees
    scale: list[float] = field(default_factory=lambda: [1.0, 1.0, 1.0])       # negative = mirrored
    overrides: dict = field(default_factory=dict)
    id: str = field(default_factory=_id)
    kind: str = "part"
    z: float = 0.0                                        # height of the bottom, volumes only
    # Support brush: [kind (2 blocks, 3 forces, 4 seam), x, y, z, radius], in the coordinates of the stored
    # model, so that it follows every rotation and scale.
    paint: list[list[float]] = field(default_factory=list)
    slot: int = 0                                         # filament, from 0
    bodies: list[list] = field(default_factory=list)      # assembled part: [name, triangles, filament], in the order of the mesh
    faces: bytes = b""                                    # painted faces: one byte per triangle, 0 or filament + 1
    colors: list[list[float]] = field(default_factory=list)   # color brush: [filament, x, y, z, radius, normal], like paint
    bands: list[list[float]] = field(default_factory=list)    # height bands: [z0, z1, filament], from the bed
    use: str = ""                                         # simple mode: what it is for (slicer/usage.py)
    auto: dict = field(default_factory=dict)              # and the settings that this wrote
    origin: list[float] | None = None                     # where its centre was in the imported file, to assemble parts

    def __post_init__(self):
        self.z = float(self.z)
        self.copies = [[float(x), float(y)] for x, y in self.copies]
        self.rotation = [float(v) for v in self.rotation]
        self.scale = [float(v) for v in self.scale]

    def matrix(self) -> np.ndarray:
        return euler(*self.rotation) @ np.asarray(self.base, float) @ np.diag(self.scale)


@dataclass
class Plate:
    name: str
    items: list[Item] = field(default_factory=list)
    overrides: dict = field(default_factory=dict)
    pauses: dict[int, str] = field(default_factory=dict)  # custom G-code before a layer (1-based)
    stops: list[list] = field(default_factory=list)       # custom G-code inside a layer: [layer, rank of the move, x, y, text]
    steps: list[list] = field(default_factory=list)       # test benches: [z, {setting: value}], from this height to the next one
    bench: dict = field(default_factory=dict)             # what it tests (slicer/bench.py)
    count: int = 1                                        # parts per cycle
    external: bool = False                                # G-code made by another slicer
    tower: list[float] | None = None                      # corner of the purge tower, None = automatic
    gcode: str | None = None                              # last result, complete and tagged
    sliced_key: str | None = None
    id: str = field(default_factory=_id)


def _steps(rows) -> list[list]:
    """Steps of a test bench read in a file: what is not known is left out."""
    out = []
    for z, values in rows or []:
        out.append([float(z), {k: schema.coerce(k, v) for k, v in values.items() if k in BY_KEY and not BY_KEY[k].multiline}])
    return sorted(out, key=lambda r: r[0])


class Project:
    def __init__(self, configs: dict[str, dict] | None = None):
        configs = configs or {}
        self.presets = {s: "" for s in SCOPES}
        self.config = {s: {**schema.defaults(s), **clean(s, configs.get(s))} for s in SCOPES}
        self.meshes: dict[str, np.ndarray] = {}
        self.plates: list[Plate] = [Plate("Plate 1")]
        self.cycles = 1
        self.pause_every = 0             # pause for a check every N parts, 0 = never
        self.transition = {"name": "", "gcode": None, "duration_s": None}
        self.color = COLORS[0]
        self.extra: list[dict] = []      # other filaments: {preset, config, color}
        self.lacks: list[list[str]] = []     # plugins of other people that made this series and are not here: [id, title, version]
        self.flush: dict[str, float] = {}      # purge volumes set by the user, "from-to" (from 0): mm3
        self._geo: dict = {}

    # ------------------------------------------------------------ filaments
    @property
    def filaments(self) -> list[dict]:
        """[{preset, config, color}], the first one being the filament of the series."""
        return [{"preset": self.presets[FILAMENT], "config": self.config[FILAMENT], "color": self.color}, *self.extra]

    # ------------------------------------------------------------ models
    def add_mesh(self, tri: np.ndarray) -> str:
        """Stores a model, centred on its own origin; identical models are shared."""
        tri = np.ascontiguousarray(tri, np.float32)
        p = tri.reshape(-1, 3)
        tri = np.ascontiguousarray(tri - (p.min(0) + p.max(0)) / 2, np.float32)
        key = hashlib.sha256(tri.tobytes()).hexdigest()[:24]
        self.meshes.setdefault(key, tri)
        return key

    def geometry(self, item: Item) -> np.ndarray:
        """Transformed triangles: centred in X/Y, lying on z = 0."""
        m = item.matrix()
        key = (item.mesh, np.round(m, 9).tobytes())
        hit = self._geo.get(item.id)
        if hit and hit[0] == key:
            return hit[1]
        tri = self.meshes[item.mesh] @ m.T.astype(np.float32)
        if np.linalg.det(m) < 0:
            tri = tri[:, ::-1]
        p = tri.reshape(-1, 3)
        lo, hi = p.min(0), p.max(0)
        tri = np.ascontiguousarray(tri - np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]]), np.float32)
        self._geo[item.id] = (key, tri)
        return tri

    def _frame(self, item: Item) -> tuple[np.ndarray, np.ndarray, float]:
        """(matrix, shift, scale): geometry = stored model @ matrix.T - shift."""
        m = item.matrix()
        det = float(np.linalg.det(m))
        corner = self.meshes[item.mesh][0, 2 if det < 0 else 0].astype(float)
        return m, corner @ m.T - self.geometry(item)[0, 0], abs(det) ** (1 / 3)

    def label_place(self, item: Item, size: float) -> tuple[float, float, int] | None:
        """(x, y, digits) of a flat place on the top of the item, relative to its centre."""
        from marking import text_width
        tri = self.geometry(item).astype(float)
        top = tri[:, :, 2].max()
        flat = tri[(tri[:, :, 2] > top - 0.005).all(1)][:, :, :2]
        if not len(flat):
            return None
        a, ab, ac = flat[:, 0], flat[:, 1] - flat[:, 0], flat[:, 2] - flat[:, 0]
        det = ab[:, 0] * ac[:, 1] - ab[:, 1] * ac[:, 0]
        ok = np.abs(det) > 1e-9
        a, ab, ac, det = a[ok], ab[ok], ac[ok], det[ok]

        def covered(p):
            d = p[:, None] - a[None]
            u = (d[..., 0] * ac[:, 1] - d[..., 1] * ac[:, 0]) / det
            v = (ab[:, 0] * d[..., 1] - ab[:, 1] * d[..., 0]) / det
            return ((u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6)).any(1)
        lo, hi = flat.reshape(-1, 2).min(0), flat.reshape(-1, 2).max(0)
        for digits in (4, 3, 2, 1):
            w, h = text_width(digits, size) / 2 + 1, size / 2 + 1       # 1 mm around the text
            xs, ys = (np.arange(lo[k] + m, hi[k] - m + 1e-6, max(1.0, (hi[k] - lo[k]) / 24)) for k, m in ((0, w), (1, h)))
            spots = np.array([(x, y) for x in xs for y in ys] + [tuple((lo + hi) / 2)])
            spots = spots[((spots >= lo + [w - 1e-6, h - 1e-6]) & (spots <= hi - [w - 1e-6, h - 1e-6])).all(1)]
            grid = np.array([(x, y) for x in np.linspace(-w, w, 9) for y in np.linspace(-h, h, 7)])
            for s in sorted(spots.tolist(), key=lambda s: np.hypot(*(np.array(s) - (lo + hi) / 2))):
                if covered(grid + s).all():
                    return float(s[0]), float(s[1]), digits
        return None

    def painted(self, item: Item) -> np.ndarray:
        """Touches of the brush in the coordinates of ``geometry``: (n, 5)."""
        if not item.paint:
            return np.zeros((0, 5))
        m, shift, scale = self._frame(item)
        out = np.array(item.paint, float)
        out[:, 1:4] = out[:, 1:4] @ m.T - shift
        out[:, 4] *= scale
        return out

    # ------------------------------------------------------------ colors of an object
    def body_of(self, item: Item) -> np.ndarray:
        """Filament of every triangle, before the paint."""
        n = len(self.meshes[item.mesh])
        out = np.full(n, item.slot, np.int16)
        at = 0
        for _name, count, slot in item.bodies:
            out[at:at + count] = slot
            at += count
        return out

    def face_colors(self, item: Item) -> np.ndarray:
        """Filament of every triangle, painted faces included, without the brush and the bands."""
        out = self.body_of(item)
        if item.faces:
            f = np.frombuffer(item.faces, np.uint8)
            out = np.where(f > 0, f.astype(np.int16) - 1, out)
        return out

    def brushed(self, item: Item) -> np.ndarray:
        """Touches of the color brush in the coordinates of ``geometry``: (n, 8)."""
        if not item.colors:
            return np.zeros((0, 8))
        m, shift, scale = self._frame(item)
        out = np.array(item.colors, float)
        out[:, 1:4] = out[:, 1:4] @ m.T - shift
        out[:, 4] *= scale
        n = out[:, 5:8] @ np.linalg.inv(m)
        out[:, 5:8] = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
        return out

    def brush(self, item: Item, slot: int, point, radius: float, normal) -> bool:
        """One touch of the color brush (coordinates of ``geometry``); slot -1 erases."""
        m, shift, scale = self._frame(item)
        now, point = self.brushed(item), np.asarray(point, float)
        near = np.linalg.norm(now[:, 1:4] - point, axis=1)
        if slot < 0:
            keep = near > radius
        else:
            top = np.flatnonzero(near < radius)             # the last touch decides
            if len(top) and near[top[-1]] < radius * 0.35 and now[top[-1], 0] == slot and now[top[-1], 4] >= radius * 0.99:
                return False
            keep = ~((near + now[:, 4] <= radius * 1.001) & (now[:, 5:8] @ np.asarray(normal, float) > 0.5))   # entirely covered
        item.colors = [d for d, k in zip(item.colors, keep) if k]
        if slot >= 0:
            raw, n = np.linalg.solve(m, point + shift), np.asarray(normal, float) @ m
            n = n / max(np.linalg.norm(n), 1e-12)
            item.colors.append([slot, *(round(float(v), 4) for v in raw), round(radius / scale, 4), *(round(float(v), 4) for v in n)])
        return slot >= 0 or not keep.all()

    def surface(self, item: Item, triangle: int, angle: float = 20.0) -> np.ndarray:
        """Triangles joined to this one without any edge sharper than ``angle`` degrees."""
        key = (item.mesh, "edges")
        if key not in self._geo:
            tri = np.round(self.meshes[item.mesh].astype(float), 4)
            _u, v = np.unique(tri.reshape(-1, 3), axis=0, return_inverse=True)
            v = v.reshape(-1, 3)
            e = np.sort(np.concatenate([v[:, [0, 1]], v[:, [1, 2]], v[:, [2, 0]]]), axis=1)
            owner = np.tile(np.arange(len(v)), 3)
            order = np.lexsort((e[:, 1], e[:, 0]))
            e, owner = e[order], owner[order]
            same = (e[1:] == e[:-1]).all(1)
            self._geo[key] = owner[:-1][same], owner[1:][same]
        a, b = self._geo[key]
        tri = self.geometry(item).astype(float)
        n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
        ok = (n[a] * n[b]).sum(1) > math.cos(math.radians(angle))
        a, b = a[ok], b[ok]
        inside = np.zeros(len(tri), bool)
        inside[triangle] = True
        while True:                                          # grows by one ring of triangles
            new = np.concatenate([b[inside[a] & ~inside[b]], a[inside[b] & ~inside[a]]])
            if not len(new):
                return np.flatnonzero(inside)
            inside[new] = True

    def fill_surface(self, item: Item, triangle: int, slot: int, angle: float = 20.0) -> bool:
        """Paints a whole face; slot -1 gives it back its own filament."""
        which = self.surface(item, triangle, angle)
        f = np.frombuffer(item.faces, np.uint8).copy() if item.faces else np.zeros(len(self.meshes[item.mesh]), np.uint8)
        f[which] = slot + 1
        item.faces = f.tobytes() if f.any() else b""
        if item.colors:                                      # the older touches under it disappear
            tri = self.geometry(item)[which].astype(float)
            n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
            n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
            keep = []
            for k, d in enumerate(self.brushed(item)):
                on = np.abs(((d[1:4] - tri[:, 0]) * n).sum(1)) < 0.05
                same = on & ((n * d[5:8]).sum(1) > 0.9)
                keep.append(not any(_inside(d[1:4], t) for t in tri[same]))
            item.colors = [c for c, k in zip(item.colors, keep) if k]
        return True

    def assemble(self, plate: Plate, items: list[Item], from_file: bool = False) -> Item:
        """Replaces objects by a single part, every one becoming a body. ``from_file``: placed as in the
        files they come from, else as they are on the plate."""
        tris, bodies, faces, any_face = [], [], [], False
        for i in items:
            tri = self.geometry(i).astype(float)
            at = i.origin if from_file and i.origin else [i.copies[0][0], i.copies[0][1], float(self.size(i)[2]) / 2]
            tri = tri + np.array([at[0], at[1], at[2] - float(self.size(i)[2]) / 2])
            tris.append(tri)
            bodies += [[f"{i.name} - {n}", c, s] for n, c, s in i.bodies] or [[i.name, len(tri), i.slot]]
            faces.append(i.faces or bytes(len(tri)))
            any_face |= bool(i.faces)
        first = items[0]
        out = Item(first.name, self.add_mesh(np.concatenate(tris)), slot=first.slot, bodies=bodies,
                   overrides=dict(first.overrides), faces=b"".join(faces) if any_face else b"")
        p = np.concatenate(tris).reshape(-1, 3)
        c = (p.min(0) + p.max(0)) / 2
        out.copies = [[round(float(c[0]), 3), round(float(c[1]), 3)]] if not from_file else [list(first.copies[0])]
        plate.items[plate.items.index(first)] = out
        for i in items[1:]:
            plate.items.remove(i)
        return out

    def split(self, plate: Plate, item: Item) -> list[Item]:
        """One object per body, at the same place on the plate."""
        tri, at, out = self.geometry(item), 0, []
        for name, count, slot in item.bodies:
            t = tri[at:at + count]
            p = t.reshape(-1, 3)
            c = (p.min(0) + p.max(0)) / 2
            new = Item(name, self.add_mesh(t), slot=slot, overrides=dict(item.overrides), origin=[round(float(v), 4) for v in c],
                       copies=[[round(x + float(c[0]), 3), round(y + float(c[1]), 3)] for x, y in item.copies])
            if item.faces and any(item.faces[at:at + count]):
                new.faces = item.faces[at:at + count]
            out.append(new)
            at += count
        k = plate.items.index(item)
        plate.items[k:k + 1] = out
        return out

    def clear_colors(self, item: Item) -> None:
        item.faces, item.colors, item.bands = b"", [], []

    def model_slots(self, plate: Plate, item: Item) -> set[int]:
        """Filaments of the walls, the surfaces and the infill of an object."""
        cfg = self.item_config(plate, item)
        out = {b[2] for b in item.bodies} or {item.slot}
        out |= {int(f) - 1 for f in set(item.faces)} - {-1} if item.faces else set()
        out |= {int(d[0]) for d in item.colors} | {int(b[2]) for b in item.bands}
        for key in ("wall_filament", "infill_filament", *extras.slot_keys()):
            if cfg[key]:
                out.add(cfg[key] - 1)
        return out

    def used_slots(self, plate: Plate) -> set[int]:
        """Filaments that the plate may need."""
        if len(self.filaments) < 2:
            return {0}
        out = set()
        for item in plate.items:
            if item.kind != "part":
                continue
            out |= self.model_slots(plate, item)
            cfg = self.item_config(plate, item)
            if cfg["support_enable"] or any(d[0] == 3 for d in item.paint) or any(v.kind == "enforcer" for v in plate.items):
                out |= {cfg[k] - 1 for k in ("support_filament", "support_interface_filament") if cfg[k]}
        return out or {0}

    def remove_filament(self, slot: int) -> None:
        """Everything printed with it goes back to the first filament; the next ones move down."""
        def new(s):
            return 0 if s == slot else s - 1 if s > slot else s
        if slot == 0:
            first = self.extra.pop(0)
            self.presets[FILAMENT], self.config[FILAMENT], self.color = first["preset"], first["config"], first["color"]
        else:
            self.extra.pop(slot - 1)
        self.flush = {f"{new(int(a))}-{new(int(b))}": v for (a, b), v in ((k.split("-"), v) for k, v in self.flush.items()) if slot not in (int(a), int(b))}
        keys = ("wall_filament", "infill_filament", "support_filament", "support_interface_filament", *extras.slot_keys())
        dicts = [self.config[PROCESS]] + [p.overrides for p in self.plates] + [i.overrides for p in self.plates for i in p.items]
        for d in dicts:
            for k in keys:
                if d.get(k):
                    d[k] = 0 if d[k] - 1 == slot else d[k] - 1 if d[k] - 1 > slot else d[k]
        for item in (i for p in self.plates for i in p.items):
            item.slot = new(item.slot)
            item.bodies = [[n, c, new(s)] for n, c, s in item.bodies]
            item.colors = [[new(int(d[0])), *d[1:]] for d in item.colors]
            item.bands = [[a, b, new(int(s))] for a, b, s in item.bands]
            if item.faces:
                item.faces = bytes(0 if f == 0 else new(f - 1) + 1 for f in item.faces)

    def snapshot(self) -> "Project":
        """Frozen copy for the slicing thread: shares the models only."""
        import copy
        out = Project()
        out.meshes = self.meshes
        for key in ("presets", "config", "color", "extra", "flush", "cycles"):
            setattr(out, key, copy.deepcopy(getattr(self, key)))
        out.plates = []
        for p in self.plates:
            light = copy.copy(p)
            light.gcode = None
            light.items, light.overrides = copy.deepcopy(p.items), dict(p.overrides)
            out.plates.append(light)
        return out

    def touch(self, item: Item, kind: int, point, radius: float) -> bool:
        """One touch of the brush at ``point`` (coordinates of ``geometry``); kind 0 erases."""
        m, shift, scale = self._frame(item)
        now, point = self.painted(item), np.asarray(point, float)
        near = np.linalg.norm(now[:, 1:4] - point, axis=1)
        if kind == 0:
            keep = near > radius
        else:
            if ((near < radius * 0.35) & (now[:, 0] == kind) & (now[:, 4] >= radius * 0.99)).any():
                return False                             # already covered
            keep = ~((near < radius * 0.7) & (now[:, 0] != kind) & (now[:, 0] != 4) & (kind != 4))   # the last color wins
        changed = kind != 0 or not keep.all()
        item.paint = [d for d, k in zip(item.paint, keep) if k]
        if kind:
            raw = np.linalg.solve(m, point + shift)
            item.paint.append([kind, *(round(float(v), 4) for v in raw), round(radius / scale, 4)])
        return changed

    def size(self, item: Item) -> np.ndarray:
        p = self.geometry(item).reshape(-1, 3)
        return (p.max(0) - p.min(0)).astype(float)

    def outline(self, item: Item) -> np.ndarray:
        """The points of its shadow that matter, around its middle."""
        p = self.geometry(item).reshape(-1, 3)[:, :2]
        a = np.radians(np.arange(0, 360, 4))
        return p[np.unique([int(np.argmax(p @ (math.cos(t), math.sin(t)))) for t in a])].astype(float)

    # ------------------------------------------------------------ settings
    def plate_config(self, plate: Plate) -> dict:
        """Settings of a plate; the filament is the first one, or the only one that the plate uses."""
        used = self.used_slots_of_parts(plate) if self.extra else {0}
        return self.slot_config(plate, min(used) if len(used) == 1 else 0)

    def used_slots_of_parts(self, plate: Plate) -> set[int]:
        return {s for i in plate.items if i.kind == "part" for s in ({b[2] for b in i.bodies} or {i.slot})} or {0}

    def slot_config(self, plate: Plate, slot: int) -> dict:
        """Complete settings of what is printed with a filament. Layers: those of the parts when they agree, the finest ones otherwise."""
        return {**self._level_config(plate, slot), **self._layers(plate)[0]}

    def _layers(self, plate: Plate) -> tuple[dict, bool]:
        """(settings of the layers when the parts have some of their own, all the same)."""
        parts = [i for i in plate.items if i.kind == "part"]
        if not any(k in i.overrides for i in parts for k in schema.LAYER_KEYS):
            return {}, True
        base = self._level_config(plate, 0)
        each = [{k: i.overrides.get(k, base[k]) for k in schema.LAYER_KEYS} for i in parts]
        finest = min(each, key=lambda c: schema.layer_span(c)[0])
        return finest, all(c == each[0] for c in each)

    def own_layers(self, plate: Plate) -> bool:
        """Some objects of the plate have layers of their own."""
        return not self._layers(plate)[1]

    def _level_config(self, plate: Plate, slot: int) -> dict:
        """Settings of the series, then of the plate."""
        slots = self.filaments
        slot = slot if 0 <= slot < len(slots) else 0
        out = extras.own({**self.config[PRINTER], **slots[slot]["config"], **self.config[PROCESS]})
        # Filament settings changed on a plate belong to the first filament.
        out.update({k: v for k, v in plate.overrides.items() if slot == 0 or BY_KEY[k].scope != FILAMENT})
        return extras.settled(out)

    def item_config(self, plate: Plate, item: Item) -> dict:
        out = {**self._level_config(plate, item.slot), **{k: v for k, v in item.overrides.items() if BY_KEY[k].per_object}}
        return {**out, **self._layers(plate)[0]} if self.extra else out

    # ------------------------------------------------------------ settings from one object to another
    def own_settings(self, plate: Plate, item: Item | None = None) -> dict:
        """What makes this object, or this plate, different from the settings of the series."""
        out = {k: v for k, v in plate.overrides.items() if item is None or BY_KEY[k].per_object}
        out.update({k: v for k, v in (item.overrides if item is not None else {}).items()})
        return {k: v for k, v in out.items() if k not in NOT_COPIED}

    def give_settings(self, values: dict, plate: Plate, item: Item | None = None) -> None:
        """Makes this object, or this plate, print with exactly these settings on top of those of the series."""
        values = {k: v for k, v in _clean(values, item is not None).items() if k not in NOT_COPIED}
        top = len(self.extra) + 1
        values = {k: v for k, v in values.items() if not (k.endswith("_filament") and v > top)}
        if item is None:
            plate.overrides = values
            return
        kept = {k: v for k, v in item.overrides.items() if k in NOT_COPIED}
        for k in plate.overrides:                        # the plate would change them
            if BY_KEY[k].per_object and k not in values:
                values[k] = self.config[BY_KEY[k].scope][k]
        item.overrides = {**kept, **{k: v for k, v in values.items() if k not in plate.overrides or plate.overrides[k] != v}}
        item.use, item.auto = "", {}

    def differing(self) -> set[str]:
        """Settings that are not at their default value, somewhere in the series."""
        rows = [*self.config.values(), *(f["config"] for f in self.extra), *(p.overrides for p in self.plates), *(i.overrides for p in self.plates for i in p.items)]
        return {k for values in rows for k, v in values.items() if k in BY_KEY and v != BY_KEY[k].default}

    def plugins(self, settings_only: bool = False) -> list[list[str]]:
        """Those of other people that this series needs: [id, title, version]. ``settings_only``: by their settings, among those that run."""
        used, out = self.differing(), []
        for name, m in extras.ALL.items():
            if hasattr(m, "EXTERNAL") and (hasattr(m, "MARK") and not settings_only or extras.setting_keys(name) & used):
                i = m.EXTERNAL.info
                out.append([i.id, i.title, i.version])
        return out if settings_only else out + [row for row in self.lacks if row[0] not in {r[0] for r in out}]

    def slice_key(self, plate: Plate) -> str:
        """Changes as soon as the G-code of the plate would change."""
        if plate.external:
            return "external"
        config = {k: v for k, v in self.plate_config(plate).items() if BY_KEY[k].page != "Ejection" and (k not in schema.EXTRA_KEYS or v != BY_KEY[k].default)}
        data = [app_info.VERSION, config, [*sorted(plate.pauses.items()), *plate.steps, *plate.stops], plate.name,
                [[i.mesh, np.round(i.matrix(), 6).tolist(), np.round(i.copies, 4).tolist(), i.overrides, i.name, i.kind, round(i.z, 4), i.paint] for i in plate.items], *extras.marks()]
        if len(self.filaments) < 2:
            data[1] = {k: v for k, v in config.items() if k not in schema.MULTI_KEYS}
        else:
            series, others = multi.series_state(self, plate)
            try:
                spot = multi.tower_spot(self, plate)
            except ValueError:
                spot = None
            data += [[[f["config"], f["color"]] for f in self.filaments], sorted(self.flush.items()), series, sorted(others), spot,
                     [[i.slot, i.bodies, zlib.crc32(i.faces), i.colors, [[float(a), float(b), s] for a, b, s in i.bands]] for i in plate.items]]
        return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()

    def is_current(self, plate: Plate) -> bool:
        return plate.gcode is not None and (plate.external or plate.sliced_key == self.slice_key(plate))

    def problems(self, plate: Plate) -> list[str]:
        """What prevents or endangers the print, known before slicing."""
        if plate.external:
            used = set().union(*[self.used_slots(p) for p in self.plates if p.count and p.items] or [set()])
            return ["G-code from another slicer: it is printed with the filament left in the nozzle by the part before"] if len(used) > 1 else []
        out, cfg = [], self.plate_config(plate)
        bx, by, bz, ej = cfg["bed_x"], cfg["bed_y"], cfg["bed_z"], cfg["eject_height"]
        boxes, cut = [], extras.closed(cfg)
        if plate.items and not any(i.kind == "part" for i in plate.items):
            out.append("This plate only holds volumes: nothing would be printed")
        for item in plate.items:
            if item.kind != "part":
                continue
            w, d, h = self.size(item)
            if h > bz + 1e-3:
                out.append(f"{item.name}: {h:.1f} mm high, the printer stops at {bz:g} mm")
            elif ej and h > ej + 1e-3:
                out.append(f"{item.name}: {h:.1f} mm high, above the ejection limit of {ej:g} mm")
            for x, y in item.copies:
                if x - w / 2 < -1e-3 or y - d / 2 < -1e-3 or x + w / 2 > bx + 1e-3 or y + d / 2 > by + 1e-3 or (
                        cut and extras.off_bed(cfg, self.outline(item) + [x, y])):
                    out.append(f"{item.name}: outside the bed")
                    break
            boxes += [(item, x, y, w, d) for x, y in item.copies]
            for zx0, zy0, zx1, zy1 in zones(cfg):
                if any(x - w / 2 < zx1 and x + w / 2 > zx0 and y - d / 2 < zy1 and y + d / 2 > zy0 for x, y in item.copies):
                    out.append(f"{item.name}: in the zone where nothing is printed")
        for i, (a, ax, ay, aw, ad) in enumerate(boxes):
            if any(abs(ax - x) < (aw + w) / 2 - 1e-3 and abs(ay - y) < (ad + d) / 2 - 1e-3 and self._collide(a, ax, ay, b, x, y) and extras.overlap(self, (a, ax, ay), (b, x, y))
                   for b, x, y, w, d in boxes[i + 1:]):
                out.append(f"{a.name}: overlaps another object")
        if any(self.item_config(plate, i)["spiral_vase"] for i in plate.items if i.kind == "part") and len(boxes) > 1:
            out.append("Spiral vase: keep a single object on the plate")
        if boxes and self.own_layers(plate):
            if self.extra:
                out.append("Several filaments: the thinnest layers asked for are used for the whole plate")
            elif any(self.item_config(plate, i).get("brick_layers") for i in plate.items if i.kind == "part"):
                out.append("Brick layers: not printed when the objects have different layer heights")
        wide = max((float(self.item_config(plate, i)[k]) for i in plate.items if i.kind == "part" for k in schema.WIDTHS), default=0.0)
        if wide > 2.5 * cfg["nozzle_diameter"]:
            out.append(f"Lines of {wide:g} mm are too wide for a nozzle of {cfg['nozzle_diameter']:g} mm")
        if boxes:
            out += multi.problems(self, plate)
            out += extras.collect("problems", self, plate)
            out += [f"Made with the plugin “{title}” {version}, which is not here: printed without it, and its settings are lost if you save"
                    for _id, title, version in self.lacks]
        return list(dict.fromkeys(out))

    def _hull(self, item: Item) -> np.ndarray:
        tri = self.geometry(item)
        cached = self._geo[item.id]
        if len(cached) < 3:
            cached = (*cached, convex_hull(tri.reshape(-1, 3)[:, :2]))
            self._geo[item.id] = cached
        return cached[2]

    def _collide(self, a, ax, ay, b, bx, by) -> bool:
        """Separating axis test on the convex footprints."""
        p, q = self._hull(a) + [ax, ay], self._hull(b) + [bx, by]
        for poly in (p, q):
            e = np.roll(poly, -1, 0) - poly
            n = np.c_[-e[:, 1], e[:, 0]]
            dp, dq = p @ n.T, q @ n.T
            if ((dp.max(0) <= dq.min(0) + 1e-4) | (dq.max(0) <= dp.min(0) + 1e-4)).any():
                return False
        return True

    # ------------------------------------------------------------ placement
    def attachments(self, plate: Plate) -> list[tuple]:
        """[(volume, copy, part, copy of the part, part x, part y)]: the part each volume acts on."""
        out = []
        parts = [(i, k, *self.size(i)[:2], x, y) for i in plate.items if i.kind == "part" for k, (x, y) in enumerate(i.copies)]
        for v in plate.items:
            if v.kind == "part":
                continue
            w, d, _ = self.size(v)
            for n, (vx, vy) in enumerate(v.copies):
                near = [(abs(vx - x) + abs(vy - y), i, k, x, y) for i, k, pw, pd, x, y in parts
                        if abs(vx - x) < (w + pw) / 2 and abs(vy - y) < (d + pd) / 2]
                if near:
                    _, i, k, x, y = min(near, key=lambda t: t[0])
                    out.append((v, n, i, k, x, y))
        return out

    @staticmethod
    def follow(attachments: list[tuple], skip=()) -> None:
        """Moves the volumes with the parts they were attached to."""
        for v, n, part, k, x, y in attachments:
            if (v.id, n) not in skip and k < len(part.copies):
                v.copies[n] = [round(v.copies[n][0] + part.copies[k][0] - x, 3), round(v.copies[n][1] + part.copies[k][1] - y, 3)]

    def arrange(self, plate: Plate, gap: float = 5.0, attached: list | None = None) -> bool:
        """Packs the copies around the centre of the bed; False when some do not fit.

        ``attached``: what the volumes belong to, when their places do not tell it (copies one on the other)."""
        attached = self.attachments(plate) if attached is None else attached
        try:
            return self._arrange(plate, gap)
        finally:
            self.follow(attached)

    def _arrange(self, plate: Plate, gap: float) -> bool:
        cfg = self.plate_config(plate)
        bx, by = cfg["bed_x"], cfg["bed_y"]
        margin = max([self.item_config(plate, i)["brim_width"] for i in plate.items] or [0])
        gap = max(gap, 2 * margin + 2)
        closed, cut, shape = zones(cfg), extras.closed(cfg), {}

        def lost(item, x, y, w, d) -> bool:       # out of a round bed
            return bool(cut) and extras.off_bed(cfg, (shape[item.id] if item else np.array([[-w, -d], [w, -d], [w, d], [-w, d]]) / 2) + [x, y])

        def blocked(x, y, w, d):
            return any(x - w / 2 < x1 and x + w / 2 > x0 and y - d / 2 < y1 and y + d / 2 > y0 for x0, y0, x1, y1 in closed)
        todo = []
        for item in plate.items:
            if item.kind != "part":              # volumes stay where they were put
                continue
            w, d, _ = self.size(item)
            todo += [(w * d, w + gap, d + gap, item, k) for k in range(len(item.copies))]
            if cut:
                shape[item.id] = self.outline(item)
        tower = multi.tower_size(self, plate) if plate.tower is None else None
        if tower:                                # keeps room for the purge tower, put there afterwards
            b = 2 * cfg["tower_brim"] + 8
            todo.append((0, tower[0] + b + gap, tower[1] + b + gap, None, 0))
        todo.sort(key=lambda t: -t[0])
        placed, ok = [], True
        for _a, w, d, item, k in todo:
            best = None
            # Candidate corners: the centre first, then against every placed box.
            cand = [(bx / 2, by / 2)] if not placed else [
                (px + sx * (pw + w) / 2, y) for px, py, pw, pd, _i in placed for sx in (-1, 1)
                for y in (py, py + (pd - d) / 2, py - (pd - d) / 2)] + [
                (x, py + sy * (pd + d) / 2) for px, py, pw, pd, _i in placed for sy in (-1, 1)
                for x in (px, px + (pw - w) / 2, px - (pw - w) / 2)]
            if len(placed) > 8:                      # the same question asked of all the places at once
                spot, box = np.array(cand), np.array([p[:4] for p in placed])
                near = [np.abs(spot[:, None, a] - box[None, :, a]) < ((w, d)[a] + box[None, :, 2 + a]) / 2 - 1e-6 for a in (0, 1)]
                cand = [c for c, hit in zip(cand, (near[0] & near[1]).any(1)) if not hit]
            for x, y in cand:
                if x - (w - gap) / 2 < 0 or y - (d - gap) / 2 < 0 or x + (w - gap) / 2 > bx or y + (d - gap) / 2 > by:
                    continue
                score = (x - bx / 2) ** 2 + (y - by / 2) ** 2
                if best is not None and score >= best[0] - 1e-9:        # asked first: the costly questions are for the better places
                    continue
                if len(placed) <= 8 and any(abs(x - px) < (w + pw) / 2 - 1e-6 and abs(y - py) < (d + pd) / 2 - 1e-6 for px, py, pw, pd, _i in placed):
                    continue
                if closed and blocked(x, y, w - gap, d - gap):
                    continue
                if lost(item, x, y, w - gap, d - gap):
                    continue
                best = (score, x, y)
            if best is None:
                ok = False
                continue
            placed.append((best[1], best[2], w, d, item))
            if item is None:
                continue
            item.copies[k] = [round(float(best[1]), 3), round(float(best[2]), 3)]
        if ok and placed:            # centres the whole group
            x0, x1 = min(p[0] - p[2] / 2 for p in placed), max(p[0] + p[2] / 2 for p in placed)
            y0, y1 = min(p[1] - p[3] / 2 for p in placed), max(p[1] + p[3] / 2 for p in placed)
            dx, dy = bx / 2 - (x0 + x1) / 2, by / 2 - (y0 + y1) / 2
            if any(blocked(x + dx, y + dy, w - gap, d - gap) or lost(i, x + dx, y + dy, w - gap, d - gap) for x, y, w, d, i in placed):
                dx = dy = 0.0
            for item in plate.items:
                if item.kind != "part":
                    continue
                item.copies = [[round(float(x + dx), 3), round(float(y + dy), 3)] for x, y in item.copies]
        return ok

    def lay_on(self, item: Item, normal) -> None:
        """Puts the face whose current normal is ``normal`` on the bed."""
        r = rotation_between(np.asarray(normal, float) / np.linalg.norm(normal), [0, 0, -1])
        total = r @ euler(*item.rotation) @ np.asarray(item.base, float)
        item.base, item.rotation = total.tolist(), [0.0, 0.0, 0.0]

    @staticmethod
    def turn(item: Item, axis: int, degrees: float) -> None:
        """Turns around an axis of the bed, whatever was turned before."""
        if axis == 2:
            item.rotation[2] = round((item.rotation[2] + degrees + 180) % 360 - 180, 6)
            return
        step = [0.0, 0.0, 0.0]
        step[axis] = degrees
        item.rotation = angles(euler(*step) @ euler(*item.rotation))

    def auto_orient(self, item: Item, threshold: float = 40.0) -> None:
        """Chooses the face to lay down: least overhang, then most contact, then lowest."""
        tri = self.geometry(item).astype(float)
        cr = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        area = np.linalg.norm(cr, axis=1) / 2
        n = cr / np.maximum(2 * area[:, None], 1e-12)
        q = np.round(n, 2)
        uniq, inv = np.unique(q, axis=0, return_inverse=True)
        weight = np.bincount(inv.ravel(), area)
        order = np.argsort(-weight)[:24]
        cand = [uniq[i] / np.linalg.norm(uniq[i]) for i in order if np.linalg.norm(uniq[i]) > 0] + [np.array([0, 0, -1.0])]
        cent, total, best = tri.mean(1), area.sum(), None
        limit = -math.cos(math.radians(threshold))
        for d in cand:
            z = -(tri @ d)
            zmin, zmax = z.min(), z.max()
            up = -(n @ d)
            on_bed = (up < -0.999) & (-(cent @ d) < zmin + 0.05)
            hang = area[(up < limit) & ~on_bed].sum()
            contact = area[on_bed].sum()
            score = hang / total - 0.5 * contact / total + 0.1 * (zmax - zmin) / max(np.ptp(tri.reshape(-1, 3), axis=0).max(), 1e-9)
            if best is None or score < best[0] - 1e-9:
                best = (score, d)
        self.lay_on(item, best[1])

    # ------------------------------------------------------------ file
    def to_json(self) -> dict:
        return {
            "format": "celeau-series", "version": FORMAT_VERSION + any(i.kind in dict(extras.volumes()) for p in self.plates for i in p.items), "application": f"{app_info.NAME} {app_info.VERSION}",
            "presets": self.presets, "config": self.config, "cycles": self.cycles, "pause_every": self.pause_every, "transition": self.transition,
            "color": self.color, "filaments": self.extra, "flush": self.flush, **({"plugins": needed} if (needed := self.plugins()) else {}),
            "plates": [{
                "id": p.id, "name": p.name, "count": p.count, "external": p.external, "overrides": p.overrides,
                "pauses": {str(k): v for k, v in p.pauses.items()}, "stops": p.stops, "steps": p.steps, "bench": p.bench, "sliced_key": p.sliced_key, "has_gcode": p.gcode is not None, "tower": p.tower,
                "items": [{"id": i.id, "name": i.name, "mesh": i.mesh, "copies": i.copies, "base": i.base,
                           "rotation": i.rotation, "scale": i.scale, "overrides": i.overrides, "kind": i.kind, "z": i.z, "paint": i.paint,
                           "slot": i.slot, "use": i.use, "auto": i.auto, "bodies": i.bodies, "origin": i.origin, "colors": i.colors, "bands": i.bands,
                           "faces": base64.b64encode(zlib.compress(i.faces, 9)).decode() if i.faces else ""} for i in p.items],
            } for p in self.plates]}

    def save(self, path: Path) -> None:
        """Atomic: an existing file is replaced only once the new one is complete."""
        path = Path(path)
        used = {i.mesh for p in self.plates for i in p.items}
        fd, tmp = tempfile.mkstemp(prefix=".celeau-", dir=path.parent)
        try:
            with os.fdopen(fd, "wb") as handle, zipfile.ZipFile(handle, "w", zipfile.ZIP_DEFLATED, compresslevel=4) as z:
                z.writestr("project.json", json.dumps(self.to_json(), indent=1, ensure_ascii=False))
                for key in sorted(used):
                    z.writestr(f"meshes/{key}.f32", self.meshes[key].astype("<f4").tobytes())
                for p in self.plates:
                    if p.gcode is not None:
                        z.writestr(f"gcode/{p.id}.gcode", p.gcode)
            os.replace(tmp, path)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise

    @classmethod
    def load(cls, path: Path) -> "Project":
        path = Path(path)
        try:
            with zipfile.ZipFile(path) as z:
                data = json.loads(z.read("project.json"))
                if data.get("format") != "celeau-series":
                    raise ProjectError(f"{path.name} is not a CeleauSlicer series")
                if int(data["version"]) > FORMAT_VERSION + bool(extras.volumes()):       # one more with the volumes of src/extras
                    raise ProjectError(f"{path.name} was made by a newer version of {app_info.NAME}")
                self = cls(data["config"])
                self.presets.update({s: str(data["presets"].get(s, "")) for s in SCOPES})
                here = {m.EXTERNAL.info.id for m in extras.ALL.values() if hasattr(m, "EXTERNAL")}
                self.lacks = [[str(v)[:80] for v in row] for row in data.get("plugins", [])[:50] if len(row) == 3 and row[0] not in here]
                self.cycles = max(1, int(data["cycles"]))
                self.pause_every = max(0, int(data.get("pause_every", 0)))
                self.transition.update({k: data["transition"].get(k) for k in self.transition})
                self.color = data["color"] if multi.valid_color(data.get("color")) else COLORS[0]
                self.extra = [{"preset": str(f["preset"]), "config": {**schema.defaults(FILAMENT), **clean(FILAMENT, f["config"])},
                               "color": f["color"] if multi.valid_color(f["color"]) else COLORS[0]} for f in data.get("filaments", [])[:schema.MAX_FILAMENTS - 1]]
                self.flush = {f"{int(a)}-{int(b)}": min(max(float(v), 0.0), 2000.0) for (a, b), v in ((k.split("-"), v) for k, v in data.get("flush", {}).items())}
                top = len(self.extra)
                self.plates = []
                for p in data["plates"]:
                    if not re.fullmatch(r"\w{1,40}", p["id"]):
                        raise ValueError("invalid plate")
                    plate = Plate(str(p["name"]), overrides=_clean(p["overrides"], False), count=max(0, int(p["count"])),
                                  pauses={int(k): str(v) for k, v in p["pauses"].items()}, steps=_steps(p.get("steps")),
                                  stops=[[int(a), int(b), float(x), float(y), str(t)] for a, b, x, y, t in p.get("stops", [])], bench=p["bench"] if isinstance(p.get("bench"), dict) else {}, external=bool(p["external"]),
                                  sliced_key=p["sliced_key"], id=p["id"], tower=[float(v) for v in p["tower"]][:2] if p.get("tower") else None)
                    for i in p["items"]:
                        if i.get("kind", "part") not in dict(KINDS):
                            continue             # a volume that no longer exists: never printed as a part
                        key = i["mesh"]
                        if key not in self.meshes:
                            raw = np.frombuffer(z.read(f"meshes/{key}.f32"), "<f4").reshape(-1, 3, 3).astype(np.float32)
                            if not len(raw) or not np.isfinite(raw).all():
                                raise ValueError("invalid model")
                            self.meshes[key] = np.ascontiguousarray(raw)
                        plate.items.append(Item(
                            str(i["name"]), key, [[float(x), float(y)] for x, y in i["copies"]],
                            np.array(i["base"], float).reshape(3, 3).tolist(), [float(v) for v in i["rotation"]],
                            [float(v) for v in i["scale"]], _clean(i["overrides"], True), str(i["id"]),
                            i.get("kind", "part") if i.get("kind", "part") in dict(KINDS) else "part", float(i.get("z", 0)),
                            [_dab(d) for d in i.get("paint", [])], _slot(i.get("slot", 0), top)))
                        plate.items[-1].use, plate.items[-1].auto = str(i.get("use", ""))[:80], _clean(i.get("auto") or {}, True)
                        _load_colors(plate.items[-1], i, len(self.meshes[key]), top)
                    if p.get("has_gcode"):
                        plate.gcode = z.read(f"gcode/{plate.id}.gcode").decode("utf-8")
                    self.plates.append(plate)
        except ProjectError:
            raise
        except (OSError, ValueError, KeyError, TypeError, AttributeError, zipfile.BadZipFile) as exc:
            raise ProjectError(f"{path.name} cannot be opened: {exc}") from exc
        if not self.plates:
            self.plates = [Plate("Plate 1")]
        return self


def _slot(value, top: int) -> int:
    return min(max(int(value), 0), top)


def _load_colors(item: Item, data: dict, triangles: int, top: int) -> None:
    bodies = [[str(n), int(c), _slot(s, top)] for n, c, s in data.get("bodies", [])]
    if bodies and (sum(b[1] for b in bodies) != triangles or min(b[1] for b in bodies) < 1):
        raise ValueError("invalid bodies")
    item.bodies = bodies
    if data.get("faces"):
        d = zlib.decompressobj()
        raw = d.decompress(base64.b64decode(data["faces"]), triangles + 1)
        if len(raw) != triangles or max(raw) > top + 1:
            raise ValueError("invalid painted faces")
        item.faces = raw
    for c in data.get("colors", []):
        slot, *rest = (float(v) for v in c)
        if len(rest) != 7 or not all(math.isfinite(v) for v in rest) or rest[3] <= 0:
            raise ValueError("invalid color brush")
        item.colors.append([_slot(slot, top), *rest])
    if data.get("origin"):
        item.origin = [float(v) for v in data["origin"]][:3]
    for a, b, s in data.get("bands", []):
        if not (math.isfinite(float(a)) and math.isfinite(float(b))):
            raise ValueError("invalid height band")
        item.bands.append([float(a), float(b), _slot(s, top)])


def zones(config: dict, outside: bool = False) -> list[tuple[float, float, float, float]]:
    """(x0, y0, x1, y1) of the places of the bed where nothing is printed: four corners each.

    ``outside``: with the corners that a round bed does not have."""
    left, front = extras.corner(config)
    points = [(float(a) - left, float(b) - front) for a, b in re.findall(r"(-?[\d.]+)x(-?[\d.]+)", config.get("bed_exclude") or "")]
    groups = [points[k:k + 4] for k in range(0, len(points), 4)] if len(points) % 4 == 0 else [points]
    out = [(min(x for x, _y in g), min(y for _x, y in g), max(x for x, _y in g), max(y for _x, y in g)) for g in groups if len(g) > 1]
    return [z for z in out if z[2] > z[0] and z[3] > z[1]] + (extras.closed(config) if outside else [])


def _inside(p, t) -> bool:
    """Point of the plane of a triangle, inside it."""
    a, u, v = p - t[0], t[1] - t[0], t[2] - t[0]
    uu, uv, vv, au, av = u @ u, u @ v, v @ v, a @ u, a @ v
    d = uu * vv - uv * uv
    if d <= 0:
        return False
    s, r = (vv * au - uv * av) / d, (uu * av - uv * au) / d
    return s >= -1e-6 and r >= -1e-6 and s + r <= 1 + 1e-6


def _dab(values) -> list[float]:
    kind, *rest = (float(v) for v in values)
    if kind not in (2, 3, 4) or len(rest) != 4 or not all(math.isfinite(v) for v in rest) or rest[3] <= 0:
        raise ValueError("invalid support brush")
    return [int(kind), *rest]


def _clean(values: dict, per_object: bool) -> dict:
    out = {}
    for key, value in values.items():
        s = BY_KEY.get(key)
        if s is not None and s.scope != PRINTER and (s.per_object or not per_object):
            try:
                out[key] = schema.coerce(key, value)
            except ValueError:
                pass
    return out


def convex_hull(pts: np.ndarray) -> np.ndarray:
    pts = np.unique(np.round(pts.astype(float), 3), axis=0)
    if len(pts) < 3:
        return pts
    if len(pts) > 2000:                      # extreme points in 360 directions are enough for a footprint
        a = np.radians(np.arange(360))
        pts = np.unique(pts[np.argmax(pts @ np.array([np.cos(a), np.sin(a)]), axis=0)], axis=0)

    def half(points):
        h = []
        for p in points:
            while len(h) > 1 and (h[-1][0] - h[-2][0]) * (p[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (p[0] - h[-2][0]) <= 0:
                h.pop()
            h.append(p)
        return h
    lo, hi = half(pts), half(pts[::-1])
    return np.array(lo[:-1] + hi[:-1])
