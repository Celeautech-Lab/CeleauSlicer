"""Several filaments: purge volumes, purge tower, checks and known filament changers."""

from __future__ import annotations

import math
import re

import numpy as np

import extras
from slicer import schema

_HEX = re.compile(r"#[0-9A-Fa-f]{6}")


def rgb(color: str) -> np.ndarray:
    return np.array([int(color[k:k + 2], 16) for k in (1, 3, 5)], float) / 255


def valid_color(text) -> bool:
    return isinstance(text, str) and _HEX.fullmatch(text) is not None


def family(kind: str) -> str:
    """PLA for PLA-CF, PLA+..."""
    return re.split(r"[-+ ]", kind.strip().upper())[0]


def purge_volume(a: dict, b: dict) -> float:
    """Starting volume (mm3) to go from filament a to b: what melts in the nozzle, more when a dark
    color stays visible in a lighter one, or when the materials differ. An estimate, to calibrate."""
    ca, cb = rgb(a["color"]), rgb(b["color"])
    weight = np.array([0.2126, 0.7152, 0.0722])
    lighter = max(0.0, float(weight @ cb ** 2.2) ** (1 / 2.2) - float(weight @ ca ** 2.2) ** (1 / 2.2))
    away = float(np.linalg.norm(ca - cb)) / math.sqrt(3)
    other = family(a["config"]["filament_type"]) != family(b["config"]["filament_type"])
    if away < 0.02 and not other:
        return 60.0
    return float(round((120 + 380 * lighter + 160 * away + (80 if other else 0)) / 5) * 5)


def purge_matrix(project) -> np.ndarray:
    """mm3 from the row to the column, without the multiplier."""
    f = project.filaments
    m = np.zeros((len(f), len(f)))
    for a in range(len(f)):
        for b in range(len(f)):
            if a != b:
                m[a, b] = project.flush.get(f"{a}-{b}", purge_volume(f[a], f[b]))
    return m


def series_state(project, plate) -> tuple[bool, set[int]]:
    """(other parts follow or come before, filaments used by the other plates of the series)."""
    plates = [p for p in project.plates if p.count > 0 and not p.external and any(i.kind == "part" for i in p.items)]
    parts = sum(p.count for p in plates) * max(1, project.cycles)
    others = set().union(*[project.used_slots(p) for p in plates if p.id != plate.id] or [set()])
    return parts > 1, others


def heights(project, plate) -> list[tuple[float, float, int]]:
    """(z0, z1, filament): where every filament may be used, never less than what the engine finds."""
    out = []
    for item in plate.items:
        if item.kind != "part":
            continue
        cfg, z = project.item_config(plate, item), project.geometry(item)[:, :, 2]
        top = float(z.max())
        shell = max(cfg["top_layers"], cfg["bottom_layers"]) * max(cfg["layer_height"], cfg["adaptive_max_height"], schema.layer_span(cfg)[1]) + max(cfg["top_thickness"], cfg["bottom_thickness"]) + 1
        begin, at = len(out), 0
        for _name, count, slot in item.bodies:
            part = z[at:at + count]
            out.append((float(part.min()), float(part.max()), slot))
            at += count
        if not item.bodies:
            out.append((0.0, top, item.slot))
        if item.faces:
            f = np.frombuffer(item.faces, np.uint8)
            out += [(float(z[f == k].min()) - shell, float(z[f == k].max()) + shell, int(k) - 1) for k in np.unique(f) if k]
        for d in project.brushed(item):
            out.append((d[3] - d[4] - shell, d[3] + d[4] + shell, int(d[0])))
        out += [(a, b, int(k)) for a, b, k in item.bands]
        if cfg.get("interlock"):                                    # bars of a material in the other one
            grow = cfg["interlock_depth"] + schema.layer_span(cfg)[1]
            out[begin:] = [(a - grow, b + grow, s) for a, b, s in out[begin:]]
        supports = cfg["support_enable"] or any(d[0] == 3 for d in item.paint) or any(v.kind == "enforcer" for v in plate.items)
        keys = ("wall_filament", "infill_filament", *extras.slot_keys()) + (("support_filament", "support_interface_filament") if supports else ())
        out += [(0.0, top, cfg[k] - 1) for k in keys if cfg[k]]
    return out


def purges(project, plate) -> tuple[list[float], list[float]]:
    """Largest purges that the tower may get, in mm3: (in the first layer, in any other layer)."""
    cfg, used = project.plate_config(plate), sorted(project.used_slots(plate))
    series, others = series_state(project, plate)
    m = purge_matrix(project) * cfg["flush_multiplier"] / 100 * (cfg["filament_system"] == "tower")
    prime = cfg["prime_volume"]
    into = {b: max([prime] + [m[a, b] for a in used if a != b]) for b in used}
    spans = heights(project, plate)
    first = {s for a, _b, s in spans if a < cfg["first_layer_height"]}
    best = [into[s] for s in sorted(first, key=lambda s: -into[s])][:-1]
    if series and cfg["filament_system"] != "nozzles":
        before = others | set(used)
        options = [[max(prime, max(m[a, s] for a in before if a != s))] + [into[t] for t in first if t != s] for s in first if before - {s}]
        best = max(options, key=sum, default=best)
    other, last = [], None
    marks = sorted({round(z, 4) for a, b, _s in spans for z in (a, b)})
    for a, b in zip(marks, marks[1:]):
        here = {s for x, y, s in spans if x < b - 1e-6 and y > a + 1e-6}
        volumes = sorted((into[s] for s in here), reverse=True)
        if last is not None and last <= here or last is None:       # one of them is already in the nozzle
            volumes = volumes[:-1]
        other, last = max(other, volumes, key=sum), here
    return best, other


def tower_size(project, plate) -> tuple[float, float] | None:
    """(width, depth) reserved for the purge tower, None when the plate has none. The engine never needs more."""
    if len(project.filaments) < 2 or plate.external or not any(i.kind == "part" for i in plate.items):
        return None
    cfg = project.plate_config(plate)
    if not cfg["tower_enable"]:
        return None
    first, layer = purges(project, plate)
    if not first and not layer:
        return None
    w, width = 1.25 * cfg["nozzle_diameter"], cfg["tower_width"]
    length = max(width - 2 * w, 1.0)

    def depth(volumes, h):
        line, pitch = (w - h) * h + math.pi * h * h / 4, w - h * (1 - math.pi / 4)
        return sum(math.ceil(v / (line * length)) for v in volumes) * pitch
    h = schema.layer_span(cfg)[0]
    d = max(depth(layer, h), depth(first, cfg["first_layer_height"]))
    return width, round(max(d + 2 * w, min_depth(project, plate)) + 0.5, 2)


def min_depth(project, plate) -> float:
    """A tall tower needs a deeper foot."""
    top = max(float(project.size(i)[2]) for i in plate.items if i.kind == "part")
    return max(10.0, 0.12 * top) if len(project.used_slots(plate)) > 1 else 5.0


def tower_spot(project, plate) -> tuple[float, float, float, float] | None:
    """(x, y, width, depth) of the tower, without its brim: where the user put it, else beside the parts.
    None when the plate has no tower; ValueError when there is no room for it."""
    size = tower_size(project, plate)
    if size is None:
        return None
    w, d = size
    if plate.tower is not None:
        return plate.tower[0], plate.tower[1], w, d
    cfg = project.plate_config(plate)
    bx, by, brim = cfg["bed_x"], cfg["bed_y"], cfg["tower_brim"]
    boxes = []
    for i in plate.items:
        if i.kind == "part":
            s, margin = project.size(i), project.item_config(plate, i)["brim_width"] + 2
            boxes += [(x - s[0] / 2 - margin, y - s[1] / 2 - margin, x + s[0] / 2 + margin, y + s[1] / 2 + margin) for x, y in i.copies]
    b = np.array(boxes)
    from slicer.project import zones
    boxes += zones(cfg, outside=True)
    gap = brim + 1
    xs = np.unique(np.round(np.clip(np.r_[b[:, 2] + gap, b[:, 0] - gap - w, b[:, 0], (b[:, 0] + b[:, 2] - w) / 2, brim, bx - brim - w], brim, max(brim, bx - brim - w)), 2))
    ys = np.unique(np.round(np.clip(np.r_[b[:, 3] + gap, b[:, 1] - gap - d, b[:, 1], (b[:, 1] + b[:, 3] - d) / 2, brim, by - brim - d], brim, max(brim, by - brim - d)), 2))
    if w + 2 * brim > bx or d + 2 * brim > by:
        raise ValueError("no room")
    x, y = (g.ravel() for g in np.meshgrid(xs, ys))
    hit = np.zeros(len(x), bool)
    for x0, y0, x1, y1 in boxes:
        hit |= (x - gap < x1 - 1e-6) & (x + w + gap > x0 + 1e-6) & (y - gap < y1 - 1e-6) & (y + d + gap > y0 + 1e-6)
    if hit.all():
        raise ValueError("no room")
    cx, cy = (b[:, 0].min() + b[:, 2].max()) / 2, (b[:, 1].min() + b[:, 3].max()) / 2
    far = np.hypot(x + w / 2 - cx, y + d / 2 - cy) - 1e-3 * y + np.where(hit, 1e9, 0)      # the back is preferred
    k = int(np.argmin(far))
    return float(x[k]), float(y[k]), w, d


def problems(project, plate) -> list[str]:
    """What prevents or endangers a print with several filaments."""
    out, used = [], project.used_slots(plate)
    count = len(project.filaments)
    if any(s >= count for s in used):
        out.append(f"Filament {max(used) + 1} is used but does not exist")
        return out
    if count < 2:
        return out
    cfg = project.plate_config(plate)
    try:
        spot = tower_spot(project, plate)
    except ValueError:
        out.append("No room for the purge tower: move the objects, or make the tower narrower")
        spot = None
    if spot:
        x, y, w, d = spot
        b = cfg["tower_brim"]
        if x - b < -1e-3 or y - b < -1e-3 or x + w + b > cfg["bed_x"] + 1e-3 or y + d + b > cfg["bed_y"] + 1e-3:
            out.append("Purge tower: outside the bed")
        from slicer.project import zones
        if any(x - b < x1 and x + w + b > x0 and y - b < y1 and y + d + b > y0 for x0, y0, x1, y1 in zones(cfg, outside=True)):
            out.append("Purge tower: in the zone where nothing is printed")
        for i in plate.items:
            if i.kind == "part":
                s = project.size(i)
                if any(abs(px - x - w / 2) < (s[0] + w) / 2 and abs(py - y - d / 2) < (s[1] + d) / 2 for px, py in i.copies):
                    out.append(f"{i.name}: overlaps the purge tower")
    if len(used) < 2:
        return out
    if not cfg["tower_enable"] and cfg["filament_system"] != "machine":
        out.append("Several filaments without a purge tower: the colors will mix after every change")
    fil = [project.filaments[s] for s in sorted(used)]
    for i in plate.items:
        if i.kind != "part":
            continue
        if project.item_config(plate, i)["spiral_vase"] and len(project.model_slots(plate, i)) > 1:
            out.append(f"{i.name}: a spiral vase is printed with a single filament")
        kinds = sorted({family(project.filaments[s]["config"]["filament_type"]) for s in project.model_slots(plate, i)})
        if len(kinds) > 1:
            out.append(f"{i.name}: {' and '.join(kinds)} in the same part, their adhesion must be tested first")
    beds = [f["config"]["bed_temperature"] for f in fil]
    if max(beds) - min(beds) > 15:
        out.append(f"Bed temperatures from {min(beds)} to {max(beds)} °C on the same plate: the highest one is used")
    hot = [f["config"]["nozzle_temperature"] for f in fil]
    if cfg["filament_system"] != "nozzles" and max(hot) - min(hot) > 40:
        out.append(f"Nozzle temperatures from {min(hot)} to {max(hot)} °C in the same nozzle: the leftovers may burn or clog")
    pa = [f["config"]["pressure_advance"] > 0 for f in fil]
    if any(pa) and not all(pa):
        out.append("Pressure advance is set for some filaments only: the others would inherit it")
    if len({project.slot_config(plate, n)["filament_diameter"] for n in used}) > 1 and cfg["filament_system"] != "nozzles":
        out.append("The filaments do not have the same diameter")
    return out


def start_values(project, first: int, changes: int, used) -> dict:
    """Variables of the start G-code."""
    f = project.filaments
    m = purge_matrix(project) * project.config["process"]["flush_multiplier"] / 100
    return {"initial_slot": first, "initial_number": first + 1, "used_slots": ",".join(str(s) for s in sorted(used)), "change_count": changes,
            "slot_colors": ",".join(x["color"].lstrip("#") for x in f), "slot_types": ",".join(x["config"]["filament_type"].replace(",", " ") for x in f),
            "slot_temperatures": ",".join(str(x["config"]["nozzle_temperature"]) for x in f),
            "flush_volumes": ",".join(f"{v:.0f}" for v in m.ravel())}


# ---------------------------------------------------------------- known systems
# Commands taken from the public documentation of each project, none tried on a machine here.
# start / end: lines to add to the G-code of the printer, shown to the user and never written silently.
SYSTEMS = (
    {"id": "firmware", "name": "Changer handled by the firmware (T command)",
     "text": "The most common case: the slicer sends T0, T1… and a macro of the printer cuts, unloads and loads. The purge goes on the tower.",
     "set": {"filament_system": "tower", "change_gcode": "T{next_slot}", "initial_gcode": "T{next_slot}", "change_time": 90.0}},
    {"id": "happy_hare", "name": "Happy Hare (ERCF, Tradrack, Box Turtle…)",
     "text": "Tip shaping and loading are done by Happy Hare. Turn it into “The machine purges” only with a purge system set up there: it reads the volumes from MMU_START_SETUP.",
     "set": {"filament_system": "tower", "change_gcode": "T{next_slot}", "initial_gcode": "T{next_slot}", "change_time": 90.0},
     "start": "MMU_START_SETUP INITIAL_TOOL={initial_slot} TOTAL_TOOLCHANGES={change_count} REFERENCED_TOOLS={used_slots} TOOL_COLORS={slot_colors} "
              "TOOL_TEMPS={slot_temperatures} TOOL_MATERIALS={slot_types} PURGE_VOLUMES={flush_volumes}\nMMU_START_CHECK\n; your own start G-code goes here\nMMU_START_LOAD_INITIAL_TOOL",
     "end": "MMU_END"},
    {"id": "afc", "name": "AFC (Box Turtle, Night Owl…), purge on the tower",
     "text": "For AFC without its poop macro. The first filament is also given to PRINT_START with TOOL={initial_slot}.",
     "set": {"filament_system": "tower", "change_gcode": "T{next_slot}", "initial_gcode": "T{next_slot}", "change_time": 90.0}},
    {"id": "afc_poop", "name": "AFC with the poop macro",
     "text": "AFC purges the length asked by the slicer in its bucket; the tower only primes the nozzle.",
     "set": {"filament_system": "machine", "change_gcode": "T{next_slot} PURGE_LENGTH={flush_length}", "initial_gcode": "T{next_slot} PURGE_LENGTH={flush_length}", "change_time": 90.0}},
    {"id": "cfs", "name": "Creality CFS (K2, K1 with the CFS kit)",
     "text": "The firmware cuts, changes and purges by itself, with its own volumes: the ones of the slicer are then only an estimate of the waste.",
     "set": {"filament_system": "machine", "change_gcode": "T{next_slot}", "initial_gcode": "T{next_slot}", "change_time": 100.0}},
    {"id": "nozzles", "name": "Tool changer, IDEX or several nozzles",
     "text": "Every filament keeps its nozzle: nothing to purge, the tower primes the nozzle that was waiting. The offsets between the nozzles are set in the firmware.",
     "set": {"filament_system": "nozzles", "change_gcode": "M104 T{next_slot} S{next_temperature}\nT{next_slot}", "initial_gcode": "T{next_slot}", "change_time": 15.0, "standby_drop": 0}},
    {"id": "manual", "name": "By hand, with a pause",
     "text": "The printer stops and shows the filament to load. Keep the number of changes low: one color per height band, for example.",
     "set": {"filament_system": "tower", "change_gcode": "M117 Load filament {next_number}\nPAUSE", "initial_gcode": "M117 Load filament {next_number}\nPAUSE", "change_time": 120.0},
     "marlin": {"change_gcode": "M117 Load filament {next_number}\nM600", "initial_gcode": "M117 Load filament {next_number}\nM0"}},
    {"id": "bambu", "name": "Bambu Lab AMS, X1 and P1 only (experimental)",
     "text": "Bambu Lab does not document these commands: the sequence comes from its users, with the positions of the cutter and of the chute of a 256 mm X1 or P1. "
             "Never use it on an A1 or an H2. The start G-code of the printer and the way to send the file remain yours to provide.",
     "set": {"filament_system": "machine", "change_time": 100.0,
             "change_gcode": "M620 S{next_slot}A\nG1 Z{lift_z} F1200\nG1 X120 F12000\nG1 X20 Y50 F12000\nG1 Y-3\nT{next_slot}\nG1 X54 F12000\nG1 Y265\nM400\n"
                             "M109 S{next_temperature}\nG92 E0\nG1 E{flush_length} F200\nM400\nM621 S{next_slot}A",
             "initial_gcode": ""}},
)


def system_values(system: dict, flavor: str) -> dict:
    values = {**system["set"], **(system.get("marlin", {}) if flavor != "klipper" else {})}
    return {k: schema.coerce(k, v) for k, v in values.items()}
