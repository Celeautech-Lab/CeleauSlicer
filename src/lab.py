"""Measured materials, print history and tests of real parts, kept on this computer.

One SQLite file in the user configuration folder. It stores file names, never folders.
"""

from __future__ import annotations

import csv
import json
import math
import re
import sqlite3
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

import settings

GRAVITY = 9.80665
# One-sided tolerance factors of a normal law: 95 % confidence that 90 % of the bars are stronger
# than mean - k * deviation. Computed from the noncentral t law.
_K = {3: 6.155, 4: 4.162, 5: 3.407, 6: 3.006, 7: 2.755, 8: 2.582, 9: 2.454, 10: 2.355, 11: 2.275, 12: 2.210, 13: 2.155,
      14: 2.109, 15: 2.068, 20: 1.926, 25: 1.838, 30: 1.777, 40: 1.697, 50: 1.646, 100: 1.527}

_SCHEMA = """
CREATE TABLE IF NOT EXISTS materials(id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL, created TEXT, conditions TEXT);
CREATE TABLE IF NOT EXISTS bars(id INTEGER PRIMARY KEY, material INTEGER NOT NULL REFERENCES materials(id) ON DELETE CASCADE,
  batch INTEGER NOT NULL, grp TEXT, kind TEXT, orientation TEXT, number INTEGER, width REAL, thickness REAL, span REAL,
  walls INTEGER, infill REAL, pattern TEXT, force REAL, slope REAL, modulus REAL, excluded INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS prints(id INTEGER PRIMARY KEY, date TEXT, file TEXT, size INTEGER, title TEXT, total INTEGER,
  numbers TEXT, plates TEXT, state TEXT DEFAULT 'generated', done INTEGER);
CREATE TABLE IF NOT EXISTS part_tests(id INTEGER PRIMARY KEY, print INTEGER NOT NULL REFERENCES prints(id) ON DELETE CASCADE,
  number INTEGER, date TEXT, load TEXT, force REAL, place TEXT, broke INTEGER, note TEXT);
CREATE TABLE IF NOT EXISTS experiments(id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL, created TEXT, data TEXT NOT NULL);
"""


def path() -> Path:
    return settings.user_config_dir() / "lab.db"


@contextmanager
def _db():
    path().parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path())
    try:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.executescript(_SCHEMA)
        with db:                    # commits, or rolls back on an error
            yield db
    finally:
        db.close()


def _rows(sql: str, *args) -> list[dict]:
    with _db() as db:
        return [dict(r) for r in db.execute(sql, args)]


def now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


# What changes the strength of a print: a sheet only holds for these values.
CONDITIONS = ("filament_type", "nozzle_diameter", "layer_height", "nozzle_temperature", "bed_temperature", "flow_ratio", "outer_wall_speed",
              "inner_wall_speed", "solid_infill_speed", "fan_min", "fan_max", "slow_layer_time")
MORE = ("wall_count", "top_layers", "bottom_layers", "infill_density", "infill_pattern")


def conditions(config: dict, more: bool = True) -> dict:
    return {k: config[k] for k in CONDITIONS + (MORE if more else ()) if k in config}


# ---------------------------------------------------------------- materials
def materials() -> list[dict]:
    out = _rows("SELECT * FROM materials ORDER BY name COLLATE NOCASE")
    for m in out:
        m["conditions"] = json.loads(m["conditions"] or "{}")
    return out


def add_bars(name: str, conditions: dict, bars: list) -> int:
    """Adds a batch of bars to a material, created when needed. Returns its id."""
    name = name.strip()
    if not name:
        raise ValueError("a material needs a name")
    with _db() as db:
        row = db.execute("SELECT id, conditions FROM materials WHERE name=?", (name,)).fetchone()
        if row is None:
            mid = db.execute("INSERT INTO materials(name, created, conditions) VALUES(?,?,?)",
                             (name, now(), json.dumps(conditions))).lastrowid
        else:
            mid, before = row["id"], json.loads(row["conditions"] or "{}")
            changed = sorted(k for k in conditions if before.get(k) != conditions[k])
            if changed:
                raise ValueError(f"{name} was measured with other settings ({', '.join(changed)}): use another name")
        batch = db.execute("SELECT COALESCE(MAX(batch), 0) + 1 FROM bars WHERE material=?", (mid,)).fetchone()[0]
        for b in bars:
            d = asdict(b)
            db.execute("INSERT INTO bars(material, batch, grp, kind, orientation, number, width, thickness, span, walls, infill, pattern)"
                       " VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                       (mid, batch, d["group"], d["kind"], d["orientation"], d["number"], d["width"], d["thickness"], d["span"],
                        d["walls"], d["infill"], d["pattern"]))
    return mid


def restore_material(name: str, created: str, conditions: dict, bars: list[dict]) -> int:
    """Material that comes with its measured bars (share.py)."""
    with _db() as db:
        mid = db.execute("INSERT INTO materials(name, created, conditions) VALUES(?,?,?)", (name, created or now(), json.dumps(conditions))).lastrowid
        for b in bars:
            db.execute(f"INSERT INTO bars(material, {', '.join(b)}) VALUES({', '.join('?' * (len(b) + 1))})", (mid, *b.values()))
    return mid


def rename_material(mid: int, name: str) -> None:
    with _db() as db:
        db.execute("UPDATE materials SET name=? WHERE id=?", (name.strip(), mid))


def delete_material(mid: int) -> None:
    with _db() as db:
        db.execute("DELETE FROM materials WHERE id=?", (mid,))


def bars(mid: int) -> list[dict]:
    return _rows("SELECT * FROM bars WHERE material=? ORDER BY batch, id", mid)


def set_bar(bar: int, **values) -> None:
    allowed = {"width", "thickness", "span", "force", "slope", "modulus", "excluded"}
    if set(values) - allowed:
        raise ValueError("unknown value")
    for k in ("width", "thickness", "span"):
        if k in values and not (values[k] and values[k] > 0):
            raise ValueError("a dimension must be positive")
    with _db() as db:
        for k, v in values.items():
            db.execute(f"UPDATE bars SET {k}=? WHERE id=?", (v, bar))


# ---------------------------------------------------------------- results
def stress(bar: dict) -> float | None:
    """Highest stress in MPa on the outside section; for a bar with infill, an apparent value."""
    f = bar["force"]
    if not f:
        return None
    if bar["kind"] == "tension":
        return f / (bar["width"] * bar["thickness"])
    return 3 * f * bar["span"] / (2 * bar["width"] * bar["thickness"] ** 2)


def modulus(bar: dict) -> float | None:
    """Modulus in MPa: from the slope in bending, from the extensometer in tension."""
    if bar["modulus"]:
        return bar["modulus"]
    if bar["kind"] != "bending" or not bar["slope"]:
        return None
    return bar["span"] ** 3 * bar["slope"] / (4 * bar["width"] * bar["thickness"] ** 3)


def factor(n: int) -> float | None:
    """Tolerance factor for n bars; between two known sizes, the smaller one (safer)."""
    known = [k for k in _K if k <= n]
    return _K[max(known)] if known else None


@dataclass
class Result:
    group: str
    walls: int
    infill: float
    pattern: str
    planned: int
    tested: int
    mean: float | None = None
    deviation: float | None = None
    low: float | None = None            # value to design with
    modulus: float | None = None


def results(rows: list[dict]) -> list[Result]:
    groups: dict[tuple, list[dict]] = {}
    for b in rows:
        groups.setdefault((b["grp"], b["walls"], b["infill"], b["pattern"]), []).append(b)
    out = []
    for key, members in groups.items():
        used = [b for b in members if not b["excluded"]]
        s = [v for v in map(stress, used) if v is not None]
        r = Result(*key, len(members), len(s))
        if s:
            r.mean = sum(s) / len(s)
            if len(s) > 1:
                r.deviation = math.sqrt(sum((v - r.mean) ** 2 for v in s) / (len(s) - 1))
            k = factor(len(s))
            if k is not None:
                r.low = max(0.0, r.mean - k * r.deviation)
        e = [v for v in map(modulus, used) if v is not None]
        r.modulus = sum(e) / len(e) if e else None
        out.append(r)
    return out


def layer_ratio(found: list[Result]) -> float | None:
    """Strength between layers compared to the strength inside them (1 = same)."""
    mean = {r.group: r.mean for r in found if r.mean}
    for kind in ("tension", "bending"):
        if f"{kind}_XY" in mean and f"{kind}_ZX" in mean:
            return mean[f"{kind}_ZX"] / mean[f"{kind}_XY"]
    return None


def parse_force(text: str) -> float | None:
    """``85``, ``85,2 N`` or ``8.5 kg`` (hanging scale) -> newtons; empty -> None."""
    text = text.strip().lower().replace(",", ".")
    if not text:
        return None
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(n|kn|kg)?", text)
    if not m or float(m[1]) <= 0:
        raise ValueError("Enter a force such as 85, 85 N or 8.5 kg")
    return float(m[1]) * {"kn": 1000.0, "kg": GRAVITY}.get(m[2], 1.0)


# ---------------------------------------------------------------- files of a testing machine
_FORCE = re.compile(r"force|load|kraft|charge|effort", re.I)
_STRAIN = re.compile(r"strain|d[ée]form|dehnung|extensom", re.I)
_MOVE = re.compile(r"displ|d[ée]pl|extension|travers|crosshead|fl[èe]che|deflection|weg|allong|position", re.I)


def _numbers(cells: list[str], comma: bool) -> list[float | None]:
    out = []
    for c in cells:
        c = c.strip().strip('"').replace("\u202f", "").replace("\xa0", "").replace(" ", "")
        try:
            v = float(c.replace(",", ".") if comma else c)
            out.append(v if math.isfinite(v) else None)
        except ValueError:
            out.append(None)
    return out


@dataclass
class Curve:
    force: list[float]                  # N
    move: list[float] | None            # mm, crosshead or deflection
    strain: list[float] | None          # mm/mm, from an extensometer


def read_curve(file: Path) -> Curve:
    """Curve of a text export (CSV or tabs) that has a line of column names."""
    raw = Path(file).read_bytes()
    if len(raw) > 50_000_000:
        raise ValueError("the file is too large")
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        text = raw.decode("utf-16", "replace")
    else:
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("cp1252", "replace")
    lines = [ln for ln in text.splitlines() if ln.strip()]
    best = None
    for sep in (";", "\t", ","):
        rows = list(csv.reader(lines, delimiter=sep))
        values = [_numbers(r, sep != ",") for r in rows]
        good = [i for i, v in enumerate(values) if len(v) > 1 and sum(x is not None for x in v) > 1]
        if good and (best is None or len(good) > len(best[2])):
            best = (rows, values, good)
    if best is None:
        raise ValueError("no table of numbers was found in this file")
    rows, values, good = best
    head = rows[:good[0]]
    width = max(len(values[i]) for i in good)
    names = [" ".join(r[c] for r in head if len(r) == width) for c in range(width)]
    f = next((c for c, n in enumerate(names) if _FORCE.search(n)), None)
    if f is None:
        raise ValueError("no force column was found: name it Force or Load in the first line")
    e = next((c for c, n in enumerate(names) if c != f and _STRAIN.search(n)), None)
    d = next((c for c, n in enumerate(names) if c not in (f, e) and _MOVE.search(n)), None)
    scale = 1000.0 if re.search(r"\bkn\b", names[f], re.I) else 1.0
    kept = [values[i] for i in good if len(values[i]) == width and all(values[i][c] is not None for c in (f, d, e) if c is not None)]
    if not kept:
        raise ValueError("no table of numbers was found in this file")
    force = [v[f] * scale for v in kept]
    sign = 1.0 if max(force) >= -min(force) else -1.0           # compression is often negative
    force = [sign * v for v in force]
    if max(force) <= 0:
        raise ValueError("the force stays at zero in this file")

    def column(c, k=1.0):
        if c is None:
            return None
        v = [k * row[c] for row in kept]
        way = 1.0 if v[force.index(max(force))] >= v[0] else -1.0
        return [way * x for x in v]
    return Curve(force, column(d), column(e, 0.01 if e is not None and "%" in names[e] else 1.0))


def _slope(force: list[float], move: list[float], lo: float, hi: float) -> float | None:
    """Slope of the force between two abscissas, counted from the moment the bar is loaded."""
    peak = max(force)
    start = next(i for i, v in enumerate(force) if v >= 0.005 * peak)
    zero = move[start]
    pts = []
    for x, y in zip(move[start:], force[start:]):
        if x - zero > hi or y >= peak:
            break
        if x - zero >= lo:
            pts.append((x - zero, y))
    if len(pts) < 3:
        return None
    mx, my = (sum(p[k] for p in pts) / len(pts) for k in (0, 1))
    var = sum((x - mx) ** 2 for x, _ in pts)
    slope = sum((x - mx) * (y - my) for x, y in pts) / var if var else 0.0
    return slope if slope > 0 else None


def measures(bar: dict, curve: Curve) -> dict:
    """Values to store for a bar. Slopes are taken between 0.05 % and 0.25 % of strain."""
    out = {"force": max(curve.force), "slope": None, "modulus": None}
    if bar["kind"] == "bending" and curve.move:
        lo, hi = (e * bar["span"] ** 2 / (6 * bar["thickness"]) for e in (0.0005, 0.0025))
        out["slope"] = _slope(curve.force, curve.move, lo, hi)
    if bar["kind"] == "tension" and curve.strain:
        s = _slope(curve.force, curve.strain, 0.0005, 0.0025)
        out["modulus"] = s / (bar["width"] * bar["thickness"]) if s else None
    return out


# ---------------------------------------------------------------- history
def add_print(file: str, size: int, title: str, total: int, numbers: list[int], plates: list[dict]) -> int:
    """``plates``: [{name, first part order...}] with ``count``, ``pieces`` and ``settings`` of each plate, in print order."""
    with _db() as db:
        return db.execute("INSERT INTO prints(date, file, size, title, total, numbers, plates) VALUES(?,?,?,?,?,?,?)",
                          (now(), file, size, title, total, json.dumps(numbers), json.dumps(plates))).lastrowid


def prints(limit: int = 500) -> list[dict]:
    out = _rows("SELECT p.*, (SELECT COUNT(*) FROM part_tests t WHERE t.print=p.id) AS tests FROM prints p ORDER BY id DESC LIMIT ?", limit)
    for p in out:
        p["numbers"], p["plates"] = json.loads(p["numbers"]), json.loads(p["plates"])
    return out


def plate_of(record: dict, number: int) -> dict | None:
    """Plate that made the part ``number`` of a series."""
    cycle = sum(p["count"] for p in record["plates"])
    if not cycle or number < 1:
        return None
    place = (number - 1) % cycle
    for p in record["plates"]:
        if place < p["count"]:
            return p
        place -= p["count"]
    return None


def outcome(file: str, size: int | None, state: str, done: int) -> None:
    """The printer says how the latest print of a file ended."""
    name = file.replace("\\", "/").rsplit("/", 1)[-1]
    with _db() as db:
        row = db.execute("SELECT id FROM prints WHERE file=? AND (? IS NULL OR size=?) ORDER BY id DESC LIMIT 1", (name, size, size)).fetchone()
        if row:
            db.execute("UPDATE prints SET state=?, done=? WHERE id=?", (state, done, row["id"]))


def delete_print(pid: int) -> None:
    with _db() as db:
        db.execute("DELETE FROM prints WHERE id=?", (pid,))


def add_part_test(pid: int, number: int, load: str, force: float, broke: bool, place: str, note: str) -> int:
    record = next((p for p in prints() if p["id"] == pid), None)
    if record is None or number not in record["numbers"]:
        raise ValueError("this part number is not in the file")
    if not force or force <= 0:
        raise ValueError("Enter a force such as 85, 85 N or 8.5 kg")
    with _db() as db:
        return db.execute("INSERT INTO part_tests(print, number, date, load, force, place, broke, note) VALUES(?,?,?,?,?,?,?,?)",
                          (pid, number, now(), load.strip(), force, place.strip(), int(broke), note.strip())).lastrowid


def part_tests(pid: int) -> list[dict]:
    return _rows("SELECT * FROM part_tests WHERE print=? ORDER BY number, id", pid)


def delete_part_test(tid: int) -> None:
    with _db() as db:
        db.execute("DELETE FROM part_tests WHERE id=?", (tid,))


# ---------------------------------------------------------------- experiments (slicer/trials.py)
def experiments() -> list[dict]:
    """[{id, name, created, data}], the latest first."""
    out = _rows("SELECT * FROM experiments ORDER BY id DESC")
    for e in out:
        e["data"] = json.loads(e["data"])
    return out


def save_experiment(name: str, data: dict, eid: int | None = None) -> int:
    name = name.strip()
    if not name:
        raise ValueError("a plan needs a name")
    with _db() as db:
        if db.execute("SELECT 1 FROM experiments WHERE name=? AND id IS NOT ?", (name, eid)).fetchone():
            raise ValueError(f"{name} already exists: use another name")
        if eid is None:
            return db.execute("INSERT INTO experiments(name, created, data) VALUES(?,?,?)", (name, now(), json.dumps(data))).lastrowid
        db.execute("UPDATE experiments SET name=?, data=? WHERE id=?", (name, json.dumps(data), eid))
        return eid


def delete_experiment(eid: int) -> None:
    with _db() as db:
        db.execute("DELETE FROM experiments WHERE id=?", (eid,))


def export_material(material: dict, file: Path, tr=str, title=str) -> None:
    """Material sheet and raw values in one CSV file."""
    rows = bars(material["id"])
    with open(file, "w", encoding="utf-8-sig", newline="") as handle:
        w = csv.writer(handle, delimiter=";")
        w.writerow([tr("Material"), material["name"]])
        for k, v in material["conditions"].items():
            w.writerow([k, v])
        w.writerow([])
        w.writerow([tr(t) for t in ("Bars", "Walls", "Infill (%)", "Tested", "Mean (MPa)", "Deviation (MPa)", "Value to design with (MPa)",
                                    "Modulus (MPa)")])

        def num(v, digits=2):
            return "" if v is None else f"{v:.{digits}f}"
        for r in results(rows):
            w.writerow([tr(title(r.group)), r.walls, f"{r.infill:g}", r.tested, num(r.mean), num(r.deviation), num(r.low), num(r.modulus, 0)])
        w.writerow([])
        w.writerow([tr(t) for t in ("Bars", "Batch", "No.", "Width (mm)", "Thickness (mm)", "Span (mm)", "Max force (N)", "Stress (MPa)", "Modulus (MPa)", "Excluded")])
        for b in rows:
            w.writerow([tr(title(b["grp"])), b["batch"], b["number"], num(b["width"]), num(b["thickness"]), num(b["span"]), num(b["force"], 1),
                        num(stress(b)), num(modulus(b), 0), "x" if b["excluded"] else ""])
