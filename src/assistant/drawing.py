"""Simple parts described by an AI: solids added and cut in order, with the exact modeller used for STEP files."""

from __future__ import annotations

import math
from pathlib import Path


class DrawingError(ValueError):
    """Said to the AI, which corrects its description."""


def _need(s: dict, k: int, *names: str) -> list:
    missing = [n for n in names if n not in s]
    if missing:
        raise DrawingError(f"solids[{k}] ({s['shape']}): {', '.join(missing)} missing")
    return [s[n] for n in names]


def _face(points: list[tuple[float, float, float]]):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
    from OCP.gp import gp_Pnt
    wire = BRepBuilderAPI_MakePolygon()
    last = None
    for p in points + points[:1]:
        if last is None or math.dist(p, last) > 1e-6:
            wire.Add(gp_Pnt(*map(float, p)))
        last = p
    face = BRepBuilderAPI_MakeFace(wire.Wire(), True)
    if not face.IsDone():
        raise DrawingError("this outline does not make a surface")
    return face.Face()


def _crosses(pts: list) -> bool:
    """An outline that cuts itself has no inside."""
    n = len(pts)

    def side(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        for j in range(i + 2, n - (i == 0)):
            c, d = pts[j], pts[(j + 1) % n]
            if side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0:
                return True
    return False


def _solid(s: dict, k: int):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCone, BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakePrism, BRepPrimAPI_MakeRevol, BRepPrimAPI_MakeSphere
    from OCP.gp import gp_Ax1, gp_Ax2, gp_Dir, gp_Pnt, gp_Vec
    up = gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1))
    shape = s["shape"]
    if shape == "box":
        (x, y, z), = _need(s, k, "size")
        if min(x, y, z) < 0.1:
            raise DrawingError(f"solids[{k}] (box): every size must be at least 0.1 mm")
        out = BRepPrimAPI_MakeBox(gp_Pnt(-x / 2, -y / 2, 0), float(x), float(y), float(z)).Shape()
        most = min(x, y) / 2
    elif shape == "cylinder":
        d, h = _need(s, k, "diameter", "height")
        return BRepPrimAPI_MakeCylinder(up, d / 2, float(h)).Shape()
    elif shape == "cone":
        d, t, h = _need(s, k, "diameter", "top_diameter", "height")
        if abs(d - t) < 1e-6:
            return BRepPrimAPI_MakeCylinder(up, d / 2, float(h)).Shape()
        return BRepPrimAPI_MakeCone(up, d / 2, t / 2, float(h)).Shape()
    elif shape == "sphere":
        d, = _need(s, k, "diameter")
        return BRepPrimAPI_MakeSphere(gp_Pnt(0, 0, d / 2), d / 2).Shape()
    else:
        pts, = _need(s, k, "outline")
        if _crosses(pts):
            raise DrawingError(f"solids[{k}] ({shape}): the outline crosses itself")
        area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1])) / 2
        if abs(area) < 0.01:
            raise DrawingError(f"solids[{k}] ({shape}): the outline is empty")
        if shape == "turned":
            if min(p[0] for p in pts) < 0:
                raise DrawingError(f"solids[{k}] (turned): a radius cannot be negative")
            return BRepPrimAPI_MakeRevol(_face([(r, 0, z) for r, z in pts]), gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1))).Shape()
        h, = _need(s, k, "height")
        pts = pts if area > 0 else pts[::-1]
        out = BRepPrimAPI_MakePrism(_face([(x, y, 0) for x, y in pts]), gp_Vec(0, 0, float(h))).Shape()
        most = None
    if r := s.get("round_edges"):
        if most is not None and r >= most - 1e-6:
            raise DrawingError(f"solids[{k}] (box): round_edges must be under {most:g}, half of its smallest side")
        out = _rounded(out, r, k)
    return out


def _rounded(shape, r: float, k: int):
    """The edges that go up, rounded."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp, TopExp_Explorer
    from OCP.TopoDS import TopoDS
    fillet, done, walk = BRepFilletAPI_MakeFillet(shape), set(), TopExp_Explorer(shape, TopAbs_EDGE)
    while walk.More():
        edge = TopoDS.Edge_s(walk.Current()) if hasattr(TopoDS, "Edge_s") else TopoDS.Edge(walk.Current())
        a, b = (BRep_Tool.Pnt_s(f(edge)) for f in (TopExp.FirstVertex_s, TopExp.LastVertex_s))
        key = (round(a.X(), 4), round(a.Y(), 4))
        if abs(a.X() - b.X()) + abs(a.Y() - b.Y()) < 1e-6 and key not in done:
            done.add(key)
            fillet.Add(float(r), edge)
        walk.Next()
    try:
        out = fillet.Shape()
    except Exception:                                # noqa: BLE001 - the modeller has its own errors
        raise DrawingError(f"solids[{k}]: round_edges {r:g} is too large for this outline") from None
    return out


def _placed(shape, s: dict):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec
    t = gp_Trsf()
    for axis, a in zip(((1, 0, 0), (0, 1, 0), (0, 0, 1)), s.get("turn", (0, 0, 0))):
        if a:
            one = gp_Trsf()
            one.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(*axis)), math.radians(a))
            t.PreMultiply(one)
    move = gp_Trsf()
    move.SetTranslation(gp_Vec(*map(float, s.get("at", (0, 0, 0)))))
    t.PreMultiply(move)
    return BRepBuilderAPI_Transform(shape, t, True).Shape()


def draw(solids: list[dict]):
    """The finished shape."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
    out = None
    for k, s in enumerate(solids):
        one = _placed(_solid(s, k), s)
        if s.get("action", "add") == "cut":
            if out is None:
                raise DrawingError("the first solid must add material")
            out = BRepAlgoAPI_Cut(out, one).Shape()
        else:
            out = one if out is None else BRepAlgoAPI_Fuse(out, one).Shape()
    if out is None or volume(out) < 0.01:
        raise DrawingError("nothing is left: the cuts remove the whole part")
    clean = ShapeUpgrade_UnifySameDomain(out, True, True, False)
    clean.Build()
    out = clean.Shape()
    if not BRepCheck_Analyzer(out).IsValid():
        raise DrawingError("these solids do not make a valid part: avoid faces that only touch, let them overlap by 0.1 mm")
    return out


def volume(shape) -> float:
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    p = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, p)
    return abs(p.Mass())


def pieces(shape) -> int:
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    n, walk = 0, TopExp_Explorer(shape, TopAbs_SOLID)
    while walk.More():
        n += 1
        walk.Next()
    return n


def _inside(s: dict, points):
    """Which points are in this solid, from its definition alone. Rounded edges are left out."""
    import numpy as np
    q = points - np.array(s.get("at", (0, 0, 0)), float)
    for axis, a in reversed(list(enumerate(s.get("turn", (0, 0, 0))))):
        t, (i, j), u = math.radians(-a), ((1, 2), (2, 0), (0, 1))[axis], q.copy()
        u[:, i], u[:, j] = math.cos(t) * q[:, i] - math.sin(t) * q[:, j], math.sin(t) * q[:, i] + math.cos(t) * q[:, j]
        q = u
    x, y, z = q.T
    r = np.hypot(x, y)

    def outlined(a, b):
        on, pts = np.zeros(len(a), bool), s["outline"]
        for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
            if y0 != y1:
                on ^= ((y0 > b) != (y1 > b)) & (a < (x1 - x0) * (b - y0) / (y1 - y0) + x0)
        return on
    shape = s["shape"]
    if shape == "box":
        w, d, h = s["size"]
        return (abs(x) < w / 2) & (abs(y) < d / 2) & (z > 0) & (z < h)
    if shape == "sphere":
        half = s["diameter"] / 2
        return x * x + y * y + (z - half) ** 2 < half * half
    if shape == "turned":
        return outlined(r, z)
    level = (z > 0) & (z < s["height"])
    if shape == "prism":
        return level & outlined(x, y)
    top = s["top_diameter"] if shape == "cone" else s["diameter"]
    return level & (r < (s["diameter"] + (top - s["diameter"]) * z / s["height"]) / 2)


def _counted(solids: list[dict], n: int = 250_000) -> tuple[float, float]:
    """(volume in mm³ from random points, how far it can be from the truth)."""
    import numpy as np
    lo, hi, rounded = np.full(3, np.inf), np.full(3, -np.inf), 0.0
    for s in solids:
        reach = sum(max((abs(p[k]) for p in s.get("outline", [])), default=0.0) for k in (0, 1)) + s.get("height", 0) + max(s.get("diameter", 0), s.get("top_diameter", 0)) + sum(s.get("size", [0]))
        if s.get("action") != "cut":
            at = np.array(s.get("at", (0, 0, 0)), float)
            lo, hi = np.minimum(lo, at - reach), np.maximum(hi, at + reach)
        rounded += 2 * s.get("round_edges", 0) ** 2 * (s.get("height") or s.get("size", [0, 0, 0])[2])
    rng = np.random.default_rng(1)
    first = rng.uniform(lo, hi, (n, 3))                                          # a first look, to count again where the part is
    seen = first[np.logical_or.reduce([_inside(s, first) for s in solids if s.get("action") != "cut"])]
    if len(seen) > 50:
        margin = (hi - lo) * 0.02
        lo, hi = np.maximum(lo, seen.min(0) - margin), np.minimum(hi, seen.max(0) + margin)
    points = rng.uniform(lo, hi, (n, 3))
    on = np.zeros(n, bool)
    for s in solids:
        here = _inside(s, points)
        on = on & ~here if s.get("action") == "cut" else on | here
    room, share = float(np.prod(hi - lo)), float(on.mean())
    return room * share, 5 * room * math.sqrt(max(share * (1 - share), 4 / n) / n) + rounded


def make(solids: list[dict], path: Path) -> tuple[list[float], float, float, int]:
    """Draws and writes the part. (size, lowest point, volume in mm³, separate pieces).

    The modeller sometimes combines two solids wrongly, or makes a surface that cannot be meshed, and says nothing. So the volume
    is counted twice more: on what was written, read back as it will be printed, and with points, without the modeller."""
    import numpy as np
    from slicer import mesh_io
    shape = draw(solids)
    write(shape, path)
    try:
        tri = np.concatenate([m.triangles.reshape(-1, 3, 3) for m in mesh_io.read(path)]).astype(float)
        meshed = abs(float(np.einsum("ij,ij->i", tri[:, 0], np.cross(tri[:, 1], tri[:, 2])).sum()) / 6)
    except (mesh_io.ModelError, ValueError):
        tri, meshed = None, 0.0
    exact = volume(shape)
    counted, doubt = _counted(solids)
    if tri is None or abs(meshed - exact) > 0.03 * exact + 1 or abs(counted - exact) > 0.02 * exact + doubt:
        path.unlink(missing_ok=True)
        raise DrawingError("this combination of solids comes out wrong: move or resize one of them a little, or make the part with fewer solids")
    low, high = _bounds(shape)                  # of the exact shape: the facets of a round part are a little inside
    return [round(b - a, 2) for a, b in zip(low, high)], round(low[2], 2) + 0.0, exact, pieces(shape)


def _bounds(shape) -> tuple[tuple[float, ...], tuple[float, ...]]:
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, box, False, False)
    box.SetGap(0.0)
    a, b = box.CornerMin(), box.CornerMax()
    return (a.X(), a.Y(), a.Z()), (b.X(), b.Y(), b.Z())


def write(shape, path: Path) -> None:
    """STEP file, so that the part can still be changed in a CAD program."""
    from OCP.STEPControl import STEPControl_AsIs, STEPControl_Writer
    writer = STEPControl_Writer()
    writer.Transfer(shape, STEPControl_AsIs)
    writer.Write(str(path))
    if not path.is_file():
        raise OSError(f"{path.name} was not written")
