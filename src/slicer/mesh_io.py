"""Model import: STL, OBJ, 3MF and STEP -> triangles in millimetres."""

from __future__ import annotations

import struct
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np

EXTENSIONS = (".stl", ".3mf", ".obj", ".step", ".stp")
MAX_TRIANGLES = 20_000_000
_UNITS = {"micron": 1e-3, "millimeter": 1.0, "centimeter": 10.0, "inch": 25.4, "foot": 304.8, "meter": 1000.0}


class ModelError(Exception):
    """The file cannot be used; the message is shown as is."""


@dataclass
class Model:
    """One object of a file, in the coordinates of the file (mm)."""
    name: str
    triangles: np.ndarray                                  # (n, 3, 3) float32
    bodies: list[tuple[str, int]] = field(default_factory=list)     # (name, triangles), in the order of the mesh; empty for a single one
    palette: list[tuple[str, str | None]] = field(default_factory=list)      # (name, "#RRGGBB" or None)
    colors: np.ndarray | None = None                       # entry of the palette for every triangle, -1 = none


def assemble(models: list[Model], name: str) -> Model:
    """One part made of all these models, every one staying a body."""
    bodies, palette, colors = [], [], []
    for m in models:
        bodies += [(m.name if len(m.bodies) < 2 else f"{m.name} - {n}", c) for n, c in (m.bodies or [(m.name, len(m.triangles))])]
        for p in m.palette:
            if p not in palette:
                palette.append(p)
        where = np.array([palette.index(p) for p in m.palette] + [-1])
        colors.append(where[m.colors] if m.colors is not None else np.full(len(m.triangles), -1))
    return Model(name, np.concatenate([m.triangles for m in models]), bodies if len(bodies) > 1 else [], palette, np.concatenate(colors) if palette else None)


def load(path: Path, quality: float = 0.03) -> list[tuple[str, np.ndarray]]:
    """[(name, triangles)], without the bodies and the colors."""
    return [(m.name, m.triangles) for m in read(path, quality)]


def read(path: Path, quality: float = 0.03) -> list[Model]:
    """Objects of a file. ``quality``: STEP chord tolerance in mm."""
    path = Path(path)
    ext = path.suffix.lower()
    try:
        if ext == ".stl":
            parts = [Model(path.stem, _stl(path))]
        elif ext == ".obj":
            parts = [_obj(path)]
        elif ext == ".3mf":
            parts = _3mf(path)
        elif ext in (".step", ".stp"):
            parts = [Model(n, t) for n, t in _step(path, quality)]
        else:
            raise ModelError(f"Unsupported file type: {ext or path.name}")
    except ModelError:
        raise
    except (OSError, ValueError, KeyError, IndexError, struct.error, ET.ParseError, zipfile.BadZipFile) as exc:
        raise ModelError(f"{path.name} cannot be read: {exc}") from exc
    out = []
    for m in parts:
        tri = np.asarray(m.triangles, np.float32).reshape(-1, 3, 3)
        if not np.isfinite(tri).all():
            raise ModelError(f"{path.name} contains invalid coordinates")
        n = np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1)
        keep, body = n > 0, np.repeat(np.arange(len(m.bodies)), [c for _n, c in m.bodies]) if m.bodies else None
        tri = tri[keep]
        if len(tri) > MAX_TRIANGLES:
            raise ModelError(f"{path.name} has too many triangles ({len(tri):,})")
        if len(tri) >= 4:
            m.triangles = tri
            if body is not None:
                count = np.bincount(body[keep], minlength=len(m.bodies))
                m.bodies = [(name, int(c)) for (name, _c), c in zip(m.bodies, count) if c]
                m.bodies = m.bodies if len(m.bodies) > 1 else []
            if m.colors is not None:
                m.colors = np.asarray(m.colors)[keep]
                used = [int(k) for k in np.unique(m.colors) if k >= 0]
                where = np.full(len(m.palette) + 1, -1)
                where[used] = np.arange(len(used))
                m.colors, m.palette = where[m.colors], [m.palette[k] for k in used]
                if not used:
                    m.colors = None
            out.append(m)
    if not out:
        raise ModelError(f"{path.name} contains no solid")
    return out


def _stl(path: Path) -> np.ndarray:
    data = path.read_bytes()
    if len(data) >= 84:
        n = struct.unpack_from("<I", data, 80)[0]
        if n and len(data) >= 84 + 50 * n and not (data[:5] == b"solid" and len(data) != 84 + 50 * n):
            rec = np.frombuffer(data, np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]), n, 84)
            return rec["v"].copy()
    rows = [line.split()[1:4] for line in data.decode("ascii", "replace").splitlines()
            if line.lstrip().lower().startswith("vertex")]
    if not rows or len(rows) % 3:
        raise ModelError(f"{path.name} is not a valid STL file")
    return np.array(rows, np.float32).reshape(-1, 3, 3)


def _mtl(path: Path) -> dict[str, str]:
    """Color of each material of an OBJ file, when the companion file is there."""
    out, name = {}, None
    try:
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            w = line.split()
            if len(w) > 1 and w[0] == "newmtl":
                name = " ".join(w[1:])
            elif len(w) >= 4 and w[0] == "Kd" and name is not None:
                out[name] = "#" + "".join(f"{round(min(max(float(v), 0.0), 1.0) * 255):02X}" for v in w[1:4])
    except (OSError, ValueError):
        pass
    return out


def _obj(path: Path) -> Model:
    verts, faces, names, owner, known, now = [], [], [], [], {}, -1
    with path.open(encoding="utf-8", errors="replace") as handle:
        for line in handle:
            w = line.split()
            if not w:
                continue
            if w[0] == "v":
                verts.append([float(x) for x in w[1:4]])
            elif w[0] == "f":
                idx = [int(x.split("/")[0]) for x in w[1:]]
                idx = [i - 1 if i > 0 else len(verts) + i for i in idx]
                faces += [(idx[0], idx[k], idx[k + 1]) for k in range(1, len(idx) - 1)]
                owner += [now] * (len(idx) - 2)
            elif w[0] == "usemtl" and len(w) > 1:
                name = " ".join(w[1:])
                if name not in names:
                    names.append(name)
                now = names.index(name)
            elif w[0] == "mtllib" and len(w) > 1:
                file = Path(" ".join(w[1:]).replace("\\", "/")).name      # next to the model only
                known.update(_mtl(path.parent / file))
    if not faces:
        raise ModelError(f"{path.name} contains no face")
    tri = np.array([v[:3] for v in verts], np.float32)[np.array(faces)]
    return Model(path.stem, tri, palette=[(n, known.get(n)) for n in names], colors=np.array(owner) if names else None)


def _3mf(path: Path) -> list[Model]:
    with zipfile.ZipFile(path) as z:
        if sum(i.file_size for i in z.infolist()) > 4 << 30:
            raise ModelError(f"{path.name} is too large")
        roots = {("/" + n): ET.fromstring(z.read(n)) for n in z.namelist() if n.lower().endswith(".model")}
    if not roots:
        raise ModelError(f"{path.name} contains no model")

    def tag(e):
        return e.tag.rsplit("}", 1)[-1]

    def attr(e, name):
        return next((v for k, v in e.attrib.items() if k.rsplit("}", 1)[-1] == name), None)

    def matrix(e):
        t = e.get("transform")
        return np.array([float(x) for x in t.split()]).reshape(4, 3) if t else None

    def apply(tri, m):
        if m is None:
            return tri
        out = tri @ m[:3] + m[3]
        return out[:, ::-1] if np.linalg.det(m[:3]) < 0 else out

    objects, groups, main = {}, {}, None
    palette: list[tuple[str, str | None]] = []

    def entry(name, text):
        """Index in the palette of a color written #RRGGBB or #RRGGBBAA."""
        color = text[:7].upper() if text and len(text) in (7, 9) and text[0] == "#" else None
        found = next((k for k, p in enumerate(palette) if p[1] == color and color), None)
        if found is None:
            palette.append((name or color or "", color))
            found = len(palette) - 1
        return found
    for file, root in roots.items():
        scale = _UNITS.get(root.get("unit", "millimeter"), 1.0)
        for o in root.iter():
            if tag(o) == "basematerials":        # core specification, then its materials extension
                groups[file, o.get("id")] = [entry(b.get("name"), b.get("displaycolor")) for b in o if tag(b) == "base"]
            elif tag(o) == "colorgroup":
                groups[file, o.get("id")] = [entry(None, c.get("color")) for c in o if tag(c) == "color"]
            elif tag(o) == "object":
                objects[file, o.get("id")] = (o, scale)
            elif tag(o) == "build" and len(o) and main is None:
                main = (file, o, scale)

    def color(file, pid, index):
        g = groups.get((file, pid))
        try:
            return g[int(index)] if g and 0 <= int(index) < len(g) else -1
        except (TypeError, ValueError):
            return -1

    def mesh(file, oid, depth=0):
        """[(name, triangles, colors)], one per body."""
        if depth > 16:
            raise ModelError(f"{path.name}: components nested too deeply")
        o, scale = objects[file, oid]
        parts, own = [], (o.get("pid"), o.get("pindex"))
        for child in o:
            if tag(child) == "mesh":
                v = f = c = None
                for sub in child:
                    if tag(sub) == "vertices":
                        v = np.array([[float(p.get(a)) for a in "xyz"] for p in sub], float) * scale
                    elif tag(sub) == "triangles":
                        f = np.array([[int(t.get(a)) for a in ("v1", "v2", "v3")] for t in sub], int)
                        if groups:
                            c = np.array([color(file, t.get("pid") or own[0], t.get("p1") or own[1]) for t in sub], int)
                if v is not None and f is not None and len(f):
                    parts.append((o.get("name") or "", v[f], c if c is not None else np.full(len(f), -1)))
            elif tag(child) == "components":
                for c in child:
                    m = matrix(c)
                    parts += [(n, apply(t, m), k) for n, t, k in mesh(attr(c, "path") or file, c.get("objectid"), depth + 1)]
        return parts

    out = []
    if main is None:
        raise ModelError(f"{path.name} has nothing to build")
    file, build, _ = main
    for n, item in enumerate(build, 1):
        src = attr(item, "path") or file
        m = matrix(item)
        bodies = [(b, apply(t, m), c) for b, t, c in mesh(src, item.get("objectid"))]
        name = objects[src, item.get("objectid")][0].get("name") or (path.stem if len(build) == 1 else f"{path.stem} {n}")
        if bodies:
            colors = np.concatenate([c for _b, _t, c in bodies])
            out.append(Model(name, np.concatenate([t for _b, t, _c in bodies]),
                             [(b or f"{name} {k}", len(t)) for k, (b, t, _c) in enumerate(bodies, 1)] if len(bodies) > 1 else [],
                             list(palette), colors if (colors >= 0).any() else None))
    for m in out:
        if m.colors is None:
            m.palette = []
    return out


def step_available() -> bool:
    try:
        import OCP.STEPControl  # noqa: F401
        return True
    except ImportError:
        return False


def _step(path: Path, tol: float) -> list[tuple[str, np.ndarray]]:
    try:
        from OCP.BRep import BRep_Tool
        from OCP.BRepMesh import BRepMesh_IncrementalMesh
        from OCP.IFSelect import IFSelect_ReturnStatus
        from OCP.STEPControl import STEPControl_Reader
        from OCP.TopAbs import TopAbs_Orientation, TopAbs_ShapeEnum
        from OCP.TopExp import TopExp_Explorer
        from OCP.TopLoc import TopLoc_Location
        from OCP.TopoDS import TopoDS
    except ImportError as exc:
        raise ModelError("STEP import needs the cadquery-ocp-novtk package") from exc
    reader = STEPControl_Reader()
    if reader.ReadFile(str(path)) != IFSelect_ReturnStatus.IFSelect_RetDone:
        raise ModelError(f"{path.name} is not a valid STEP file")
    reader.TransferRoots()                       # OpenCASCADE converts the units to mm
    shape = reader.OneShape()
    if shape is None or shape.IsNull():
        raise ModelError(f"{path.name} contains no shape")
    BRepMesh_IncrementalMesh(shape, tol, False, 0.2, True)
    to_face = getattr(TopoDS, "Face_s", None) or TopoDS.Face
    tri_of = getattr(BRep_Tool, "Triangulation_s", None) or BRep_Tool.Triangulation

    def triangles(solid):
        out = []
        ex = TopExp_Explorer(solid, TopAbs_ShapeEnum.TopAbs_FACE)
        while ex.More():
            face = to_face(ex.Current())
            loc = TopLoc_Location()
            t = tri_of(face, loc)
            if t is not None:
                tr = loc.Transformation()
                pts = np.array([(p.X(), p.Y(), p.Z()) for p in
                                (t.Node(i).Transformed(tr) for i in range(1, t.NbNodes() + 1))])
                idx = np.array([t.Triangle(i).Get() for i in range(1, t.NbTriangles() + 1)]) - 1
                if face.Orientation() == TopAbs_Orientation.TopAbs_REVERSED:
                    idx = idx[:, ::-1]
                out.append(pts[idx])
            ex.Next()
        return np.concatenate(out) if out else np.zeros((0, 3, 3))

    solids = []
    ex = TopExp_Explorer(shape, TopAbs_ShapeEnum.TopAbs_SOLID)
    while ex.More():
        solids.append(ex.Current())
        ex.Next()
    if not solids:
        return [(path.stem, triangles(shape))]
    if len(solids) == 1:
        return [(path.stem, triangles(solids[0]))]
    return [(f"{path.stem} {i}", triangles(s)) for i, s in enumerate(solids, 1)]


def write_stl(path: Path, tri: np.ndarray) -> None:
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    rec = np.zeros(len(tri), np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]))
    rec["n"], rec["v"] = n, tri
    path.write_bytes(b"CeleauSlicer".ljust(80, b" ") + struct.pack("<I", len(tri)) + rec.tobytes())
