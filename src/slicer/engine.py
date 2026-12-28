"""Python side of the C++ engine (ctypes, no compiled binding)."""

from __future__ import annotations

import ctypes as C
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

import resources
import extras
from slicer import schema

ROLES = ("Outer wall", "Inner wall", "Overhang", "Solid infill", "Top surface", "Bridge", "Sparse infill",
         "Gap fill", "Support", "Support interface", "Skirt / brim", "Ironing", "Purge tower", "Travel", "Retraction", "Prime")
TRAVEL = 13
_LIB_NAMES = {"win32": ["celeau_engine.dll"], "darwin": ["libceleau_engine.dylib"]}
_CB = C.CFUNCTYPE(C.c_int, C.c_double)
_lib = None


class EngineError(Exception):
    pass


class Cancelled(Exception):
    pass


def _candidates() -> list[Path]:
    names = _LIB_NAMES.get(sys.platform, ["libceleau_engine.so"])
    build = resources.REPO_ROOT / "engine" / "build"
    folders = [resources.bundle_root(), resources.bundle_root() / "engine", build, build / "Release"]
    return [f / n for f in folders for n in names]


def library():
    global _lib
    if _lib is not None:
        return _lib
    for path in _candidates():
        if path.is_file():
            lib = C.CDLL(str(path))
            break
    else:
        raise EngineError("The slicing engine is not built. Run: python build_engine.py")
    p, s, d, i64 = C.c_void_p, C.c_char_p, C.c_double, C.c_int64
    for name, res, args in (
        ("csl_version", s, []), ("csl_new", p, [s]), ("csl_free", None, [p]),
        ("csl_add_mesh", C.c_int, [p, C.c_void_p, i64, s]),
        ("csl_add_volume", None, [p, C.c_int, C.c_int, C.c_void_p, i64, d, s]),
        ("csl_add_paint", None, [p, C.c_int, C.c_void_p, i64]),
        ("csl_add_slot", None, [p, s]), ("csl_change_gcode", None, [p, s, s]),
        ("csl_add_body", None, [p, C.c_int, C.c_int, C.c_void_p, i64]), ("csl_add_faces", None, [p, C.c_int, C.c_int, C.c_void_p, i64]),
        ("csl_add_colors", None, [p, C.c_int, C.c_void_p, i64]), ("csl_add_band", None, [p, C.c_int, C.c_int, d, d]),
        ("csl_filaments", None, [p, C.POINTER(d)]),
        ("csl_add_instance", None, [p, C.c_int, d, d, s]), ("csl_add_range", None, [p, C.c_int, d, d, s]), ("csl_add_step", None, [p, d, s]),
        ("csl_layer_gcode", None, [p, s]), ("csl_gcode_at", None, [p, C.c_int, s]), ("csl_gcode_in", None, [p, C.c_int, C.c_int, d, d, s]),
        ("csl_run", C.c_int, [p, _CB]), ("csl_error", s, [p]), ("csl_warnings", s, [p]),
        ("csl_gcode", p, [p, C.POINTER(i64)]), ("csl_moves", p, [p, C.POINTER(i64)]),
        ("csl_cut", p, [p, i64, d]), ("csl_cut_free", None, [p]), ("csl_cut_joined", p, [p, i64, d, p, i64, p, i64]), ("csl_section", p, [p, i64, d]), ("csl_pockets", p, [p, i64, d, d]), ("csl_gcode_from", None, [p, d, s]), ("csl_simplify", p, [p, i64, d, i64]),
        ("csl_fits", None, [p, i64, p, C.c_int, p, C.c_int, d, d, d, p]), ("csl_cut_part", p, [p, C.c_int, C.POINTER(i64)]),
        ("csl_pack", p, [s, i64, C.c_int, i64]), ("csl_pack_data", p, [p, C.POINTER(i64)]), ("csl_pack_free", None, [p]),
        ("csl_picture", None, [p, i64, C.c_int, p]),
        ("csl_view", p, [s, i64, d]), ("csl_view_free", None, [p]),
        ("csl_view_moves", p, [p, C.POINTER(i64)]), ("csl_view_layers", p, [p, C.POINTER(i64)]),
        ("csl_shadow", None, [C.c_void_p, i64, d, d, d, C.c_int, C.c_int, C.c_int, C.c_void_p]),
        ("csl_columns", None, [C.c_void_p, i64, d, d, d, C.c_int, C.c_int, C.c_void_p]),
        ("csl_hits", i64, [C.c_void_p, i64, d, d, C.POINTER(d)]),
        ("csl_layers", p, [p, C.POINTER(i64)]), ("csl_stats", None, [p, C.POINTER(d)]),
    ):
        fn = getattr(lib, name)
        fn.restype, fn.argtypes = res, args
    _lib = lib
    return lib


@dataclass
class MeshInput:
    triangles: np.ndarray                 # (n, 3, 3) float32, lying on z = 0
    config: dict                          # full configuration, overrides included
    positions: list[tuple[float, float]]
    name: str = "part"
    volumes: list[tuple] = field(default_factory=list)   # (kind, triangles, density 0..1, pattern)
    paint: np.ndarray | None = None       # support brush, (n, 5): kind, x, y, z, radius
    slot: int = 0                         # filament of the object
    bodies: list[tuple] = field(default_factory=list)    # (filament, triangles) of an assembled part
    faces: list[tuple] = field(default_factory=list)     # (filament, painted triangles)
    colors: np.ndarray | None = None      # color brush, (n, 8): filament, x, y, z, radius, normal
    bands: list[tuple] = field(default_factory=list)     # (filament, z0, z1)
    ranges: list[tuple] = field(default_factory=list)    # (z0, z1, configuration) between two heights


@dataclass
class Filaments:
    """Everything the engine needs to print a plate with several filaments."""
    configs: list[dict]                   # one complete configuration per filament
    colors: list[str]
    plate: dict                           # purge volumes, tower, temperatures of the bed, series
    change_gcode: str
    initial_gcode: str


@dataclass
class SliceResult:
    body: str
    time_s: float
    filament_mm: float
    height: float
    contact_mm2: float
    bounds: tuple
    volumes: dict
    times: dict
    moves: np.ndarray                     # (n, 13): x0 y0 z0 x1 y1 z1 width height speed role fan time filament
    layers: np.ndarray                    # (n, 5): z height time first last
    damaged: list[int] = field(default_factory=list)
    no_skirt: bool = False                # it would have left the bed
    notes: list[tuple] = field(default_factory=list)      # (kind, object, numbers…) from the features of src/extras
    changes: int = 0
    first_slot: int = 0
    last_slot: int = 0
    tower: tuple = ()                     # x, y, width, depth, height; empty without a tower
    slot_mm: list[float] = field(default_factory=list)    # printed with each filament
    tower_mm: list[float] = field(default_factory=list)   # of which on the tower
    flush_mm: list[float] = field(default_factory=list)   # thrown away by the machine, on top


def _array(fn, handle, cols: int) -> np.ndarray:
    n = C.c_int64()
    ptr = fn(handle, C.byref(n))
    if not n.value:
        return np.zeros((0, cols), np.float32)
    return np.ctypeslib.as_array(C.cast(ptr, C.POINTER(C.c_float)), (n.value * cols,)).reshape(-1, cols).copy()


def view(gcode: str, filament_diameter: float = 1.75) -> tuple[np.ndarray, np.ndarray]:
    """(moves, layers) of any G-code, in the format of SliceResult."""
    lib = library()
    data = gcode.encode("utf-8", "replace")
    handle = lib.csl_view(data, len(data), filament_diameter)
    try:
        return _array(lib.csl_view_moves, handle, 13), _array(lib.csl_view_layers, handle, 5)
    finally:
        lib.csl_view_free(handle)


def cut(triangles: np.ndarray, z: float, lower: list = (), upper: list = ()) -> tuple[np.ndarray, np.ndarray]:
    """(lower, upper) closed parts of a model cut at height z. ``lower``, ``upper``: pegs and holes of each face, arrays (rings, points, xyz)."""
    lib = library()
    tri = np.ascontiguousarray(triangles, np.float32)
    if len(lower) or len(upper):
        a, b = (np.concatenate([np.r_[j.shape[1], j.shape[0], j.ravel()] for j in side] or [np.zeros(0)]).astype(np.float64) for side in (lower, upper))
        handle = lib.csl_cut_joined(tri.ctypes.data, len(tri), z, a.ctypes.data, len(a), b.ctypes.data, len(b))
    else:
        handle = lib.csl_cut(tri.ctypes.data, len(tri), z)
    try:
        return tuple(_array(lambda h, n, k=k: lib.csl_cut_part(h, k, n), handle, 9).reshape(-1, 3, 3) for k in (0, 1))
    finally:
        lib.csl_cut_free(handle)


def section(triangles: np.ndarray, z: float) -> list[np.ndarray]:
    """Contours (n, 2) of a model at a height; those of the holes turn the other way."""
    lib = library()
    tri = np.ascontiguousarray(triangles, np.float32)
    handle = lib.csl_section(tri.ctypes.data, len(tri), z)
    try:
        p = _array(lambda h, n: lib.csl_cut_part(h, 0, n), handle, 9).reshape(-1, 3)
    finally:
        lib.csl_cut_free(handle)
    return [p[p[:, 0] == k][:, 1:].astype(float) for k in range(int(p[:, 0].max(initial=-1)) + 1)]


def pockets(triangles: np.ndarray, width: float = 2.5, depth: float = 1.0) -> np.ndarray:
    """Pockets closed by a flat roof: rows of (height of the roof, depth, area, x, y, x0, y0, x1, y1)."""
    lib = library()
    tri = np.ascontiguousarray(triangles, np.float32)
    handle = lib.csl_pockets(tri.ctypes.data, len(tri), width, depth)
    try:
        return _array(lambda h, n: lib.csl_cut_part(h, 0, n), handle, 9).reshape(-1, 9).astype(float)
    finally:
        lib.csl_cut_free(handle)


def simplify(triangles: np.ndarray, tolerance: float, target: int = 0) -> np.ndarray:
    """Same shape with fewer triangles: none farther than ``tolerance`` mm from the planes that it replaces."""
    lib = library()
    tri = np.ascontiguousarray(triangles, np.float32)
    handle = lib.csl_simplify(tri.ctypes.data, len(tri), tolerance, target)
    try:
        return _array(lambda h, n: lib.csl_cut_part(h, 0, n), handle, 9).reshape(-1, 3, 3)
    finally:
        lib.csl_cut_free(handle)


def fits(triangles: np.ndarray, ring: np.ndarray, at: np.ndarray, z0: float, z1: float, margin: float) -> np.ndarray:
    """Places (n, 2) with material all around this contour between two heights."""
    tri, ring, at = np.ascontiguousarray(triangles, np.float32), np.ascontiguousarray(ring, np.float64), np.ascontiguousarray(at, np.float64).reshape(-1, 2)
    out = np.zeros(len(at), np.uint8)
    library().csl_fits(tri.ctypes.data, len(tri), ring.ctypes.data, len(ring), at.ctypes.data, len(at), z0, z1, margin, out.ctypes.data)
    return out.astype(bool)


def hits(moves: np.ndarray, bed_x: float, bed_y: float) -> tuple[int, float, int]:
    """(how many, depth of the worst, its rank): moves whose nozzle goes into what is already printed."""
    m, out = np.ascontiguousarray(moves, np.float32), (C.c_double * 2)()
    n = library().csl_hits(m.ctypes.data, len(m), bed_x, bed_y, out)
    return int(n), float(out[0]), int(out[1])


def shadow(triangles: np.ndarray, cell: float, whole: bool = True) -> tuple[np.ndarray, float, float]:
    """(squares, x, y of the first corner): what a part covers seen from above, line 0 at the front."""
    tri = np.ascontiguousarray(triangles, np.float32)
    p = tri.reshape(-1, 3)[:, :2].astype(float)
    lo, hi = p.min(0), p.max(0)
    n = np.maximum(1, np.ceil((hi - lo) / cell - 1e-6)).astype(int)
    at = (lo + hi) / 2 - n * cell / 2                       # as much room on each side
    out = np.zeros((n[1], n[0]), np.uint8)
    library().csl_shadow(tri.ctypes.data, len(tri), cell, at[0], at[1], int(n[0]), int(n[1]), int(whole), out.ctypes.data)
    return out.astype(bool), float(at[0]), float(at[1])


def columns(triangles: np.ndarray, cell: float) -> np.ndarray:
    """(ny, nx) heights of the material standing on the bed, 0 where nothing touches it; line 0 at the front."""
    tri = np.ascontiguousarray(triangles, np.float32)
    p = tri.reshape(-1, 3)[:, :2].astype(float)
    lo, n = p.min(0), np.maximum(1, np.ceil(np.ptp(p, 0) / cell - 1e-6)).astype(int)
    at = lo - (n * cell - np.ptp(p, 0)) / 2
    out = np.zeros((n[1], n[0]), np.float32)
    library().csl_columns(tri.ctypes.data, len(tri), cell, at[0], at[1], int(n[0]), int(n[1]), out.ctypes.data)
    return out


def picture(triangles: np.ndarray, size: int) -> bytes:
    """PNG picture of a model or a plate."""
    import struct
    import zlib
    tri = np.ascontiguousarray(triangles, np.float32)
    out = np.zeros((size, size, 4), np.uint8)
    library().csl_picture(tri.ctypes.data, len(tri), size, out.ctypes.data)
    raw = np.concatenate([np.zeros((size, 1), np.uint8), out.reshape(size, -1)], axis=1).tobytes()

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def run(config: dict, meshes: list[MeshInput], progress=None, pauses: dict[int, str] | None = None,
        filaments: Filaments | None = None, steps: list[tuple[float, dict]] = (), stops: list[list] = (), heights: list[tuple[float, str]] = ()) -> SliceResult:
    """Slice; ``progress(0..1)`` may return True to cancel. ``steps``: other settings of the plate from a height on.
    ``stops``: G-code inside a layer, [layer (from 1), rank of the move, x, y, text]. ``heights``: [(z, G-code before the first layer above it)]."""
    lib = library()
    job = lib.csl_new(schema.to_engine(config, slot=0, **(filaments.plate if filaments else {})).encode())
    try:
        for cfg, color in zip(filaments.configs, filaments.colors) if filaments else ():
            kind = "".join(c for c in cfg["filament_type"] if c.isalnum() or c in "-+_.")
            own = ";".join(extras.own_keys(cfg))
            lib.csl_add_slot(job, schema.to_engine(cfg, slot=0, filament_type=kind or "unknown", filament_color=color, own_keys=own).encode("ascii", "replace"))
        if filaments:
            lib.csl_change_gcode(job, filaments.change_gcode.encode(), filaments.initial_gcode.encode())
        for m in meshes:
            tri = np.ascontiguousarray(m.triangles, dtype=np.float32)
            idx = lib.csl_add_mesh(job, tri.ctypes.data, len(tri), schema.to_engine(m.config, slot=m.slot).encode())
            for kind, vol, density, pattern in m.volumes:
                vol = np.ascontiguousarray(vol, dtype=np.float32)
                lib.csl_add_volume(job, idx, kind, vol.ctypes.data, len(vol), density, pattern.encode())
            if m.paint is not None and len(m.paint):
                dabs = np.ascontiguousarray(m.paint, dtype=np.float64)
                lib.csl_add_paint(job, idx, dabs.ctypes.data, len(dabs))
            for slot, part in m.bodies:
                part = np.ascontiguousarray(part, dtype=np.float32)
                lib.csl_add_body(job, idx, slot, part.ctypes.data, len(part))
            for slot, part in m.faces:
                part = np.ascontiguousarray(part, dtype=np.float32)
                lib.csl_add_faces(job, idx, slot, part.ctypes.data, len(part))
            if m.colors is not None and len(m.colors):
                dabs = np.ascontiguousarray(m.colors, dtype=np.float64)
                lib.csl_add_colors(job, idx, dabs.ctypes.data, len(dabs))
            for slot, z0, z1 in m.bands:
                lib.csl_add_band(job, idx, slot, z0, z1)
            for z0, z1, cfg in m.ranges:
                lib.csl_add_range(job, idx, z0, z1, schema.to_engine(cfg, slot=m.slot).encode())
            for x, y in m.positions:
                lib.csl_add_instance(job, idx, x, y, m.name.encode("ascii", "replace"))
        for z, cfg in steps:
            lib.csl_add_step(job, z, schema.to_engine(cfg, slot=0).encode())
        lib.csl_layer_gcode(job, config.get("layer_gcode", "").encode())
        for layer, text in (pauses or {}).items():
            lib.csl_gcode_at(job, int(layer), text.encode())
        for z, text in heights:
            lib.csl_gcode_from(job, z, text.encode())
        for layer, rank, x, y, text in stops:
            lib.csl_gcode_in(job, int(layer), int(rank), x, y, text.encode())
        cb = _CB(lambda f: 1 if progress and progress(f) else 0)
        code = lib.csl_run(job, cb)
        if code == 2:
            raise Cancelled()
        if code:
            raise EngineError(lib.csl_error(job).decode())
        n = C.c_int64()

        ptr = lib.csl_gcode(job, C.byref(n))
        body = C.string_at(ptr, n.value).decode()
        st = (C.c_double * 40)()
        lib.csl_stats(job, st)
        fil = (C.c_double * 56)()
        lib.csl_filaments(job, fil)
        n_slots = len(filaments.configs) if filaments else 1
        warn = lib.csl_warnings(job).decode().split()
        return SliceResult(
            body, st[0], st[1], st[2], st[3], tuple(st[4:10]),
            {ROLES[i]: st[10 + i] for i in range(TRAVEL) if st[10 + i] > 0},
            {ROLES[i]: st[23 + i] for i in range(TRAVEL + 1) if st[23 + i] > 0},
            _array(lib.csl_moves, job, 13), _array(lib.csl_layers, job, 5),
            [int(w.split(":")[1]) for w in warn if w.startswith("mesh:")], "skirt" in warn,
            [(w.split(":")[0], int(w.split(":")[1]), *map(float, w.split(":")[2:])) for w in warn if ":" in w and not w.startswith("mesh:")],
            int(fil[0]), int(fil[1]), int(fil[2]), tuple(fil[3:8]) if fil[5] > 0 else (),
            list(fil[8:8 + n_slots]), list(fil[24:24 + n_slots]), list(fil[40:40 + n_slots]))
    finally:
        lib.csl_free(job)
