"""From a plate to a complete, tagged G-code file."""

from __future__ import annotations

import base64
import json
import re

import app_info
import extras
import marking
import numpy as np

from slicer import engine, macros, multi, schema
from slicer.project import ENGINE_KIND, Plate, Project
from validator import BODYEND_TAG, BODYSTART_TAG

_TOKEN = re.compile(r"\{([a-z][a-z0-9_]*)\}")


def render(template: str, values: dict) -> str:
    """Replaces ``{setting}``; anything else between braces is left untouched."""
    def sub(m):
        if m[1] not in values:
            return m[0]
        v = values[m[1]]
        return f"{v:g}" if isinstance(v, float) else str(int(v) if isinstance(v, bool) else v)
    return _TOKEN.sub(sub, template)


# Lines left by the engine where a G-code of the user goes, when it needs values of that place.
_MARK_CHANGE = ";@change {previous_slot} {next_slot} {layer_num} {layer_z} {lift_z} {flush_length} {change_index}"
_MARK_LAYER = ";@layer"


def _use(template: str, config: dict, values: dict, what: str) -> str:
    """The G-code of the user with its values, in the language it was written in."""
    if config["gcode_language"] != "macro":
        return render(template, values)
    try:
        return macros.evaluate(template, values)
    except macros.Unknown as exc:
        raise engine.EngineError(f"the {what} asks for “{exc.name}”, which is not known: add it to the values of these G-codes, in the printer settings") from None
    except macros.MacroError as exc:
        raise engine.EngineError(f"the {what} is not understood: {exc}") from None


def macro_values(project: Project, plate: Plate, r: engine.SliceResult) -> dict:
    """Values under the names used by the G-code of other slicers, then those read in the file of the printer."""
    base = project.plate_config(plate)
    slots = [schema.resolve(project.slot_config(plate, s)) for s in range(len(project.filaments))]
    used = project.used_slots(plate) if len(slots) > 1 else {0}
    try:
        v = json.loads(base["macro_values"] or "{}")
        if not isinstance(v, dict):
            raise ValueError
    except ValueError:
        raise engine.EngineError("the values used by the G-codes of the printer are not valid JSON") from None

    def each(key):
        return [c[key] for c in slots]
    first, other = each("nozzle_temperature_first"), each("nozzle_temperature")
    bed_first, bed = (max(slots[s][k] for s in used) for k in ("bed_temperature_first", "bed_temperature"))
    c = schema.resolve(base)
    moves = r.moves[int(r.layers[0][3]):int(r.layers[0][4])] if len(r.layers) else r.moves
    xy = np.concatenate([moves[:, 0:2], moves[:, 3:5]]) if len(moves) else np.zeros((1, 2))
    # The first move comes from nowhere: only what is printed counts.
    drawn = moves[moves[:, 9] < 13] if len(moves) else moves
    xy = np.concatenate([drawn[:, 0:2], drawn[:, 3:5]]) if len(drawn) else xy
    (left, front), size = extras.corner(c), (c["bed_x"], c["bed_y"])
    low, high = [round(float(a) + o, 3) for a, o in zip(xy.min(0), (left, front))], [round(float(a) + o, 3) for a, o in zip(xy.max(0), (left, front))]
    total = sum(q["total"] for q in slot_grams(project, plate, r)) if len(slots) > 1 else grams(c, r.filament_mm)
    height, width = c["layer_height"], c["outer_wall_width"]
    v.update({
        "layer_num": 0, "layer_z": round(float(r.layers[0][0]), 3) if len(r.layers) else 0, "max_layer_z": round(r.height, 3), "max_print_z": round(r.height, 3),
        "total_layer_count": len(r.layers), "initial_extruder": r.first_slot, "initial_tool": r.first_slot, "initial_no_support_extruder": r.first_slot,
        "current_extruder": r.first_slot, "next_extruder": r.first_slot, "previous_extruder": r.first_slot, "num_extruders": len(slots),
        "is_extruder_used": [s in used for s in range(len(slots))], "nozzle_temperature": other, "temperature": other, "nozzle_temperature_initial_layer": first,
        "first_layer_temperature": first, "nozzle_temperature_range_high": [t + 20 for t in other], "bed_temperature": [bed] * len(slots),
        "first_layer_bed_temperature": [bed_first] * len(slots), "bed_temperature_initial_layer": [bed_first] * len(slots),
        "bed_temperature_initial_layer_single": bed_first, "bed_temperature_initial_layer_vector": ",".join([str(bed_first)] * len(slots)),
        "filament_type": each("filament_type"), "filament_diameter": each("filament_diameter"), "filament_density": each("filament_density"),
        "filament_max_volumetric_speed": each("max_volumetric_speed"), "filament_flow_ratio": each("flow_ratio"), "extrusion_multiplier": each("flow_ratio"),
        "filament_colour": [f["color"] for f in project.filaments], "extruder_colour": [f["color"] for f in project.filaments],
        "nozzle_diameter": [c["nozzle_diameter"]] * len(slots), "layer_height": height, "initial_layer_print_height": c["first_layer_height"],
        "first_layer_height": c["first_layer_height"], "retraction_length": each("retraction_length"), "retract_length": each("retraction_length"),
        "retraction_speed": each("retraction_speed"), "retract_speed": each("retraction_speed"), "deretraction_speed": each("deretraction_speed"), "z_hop": each("z_hop"),
        "printable_height": c["bed_z"], "max_print_height": c["bed_z"], "print_bed_min": [left, front], "print_bed_max": [left + size[0], front + size[1]], "print_bed_size": list(size),
        "first_layer_print_min": low, "first_layer_print_max": high, "first_layer_print_size": [round(b - a, 3) for a, b in zip(low, high)],
        "curr_bed_type": c["plate_type"], "printer_model": c["printer_model"], "total_toolchanges": r.changes, "toolchange_count": 0, "has_wipe_tower": bool(r.tower),
        "wipe_avoid_perimeter": False, "outer_wall_speed": c["outer_wall_speed"], "inner_wall_speed": c["inner_wall_speed"], "travel_speed": c["travel_speed"],
        "initial_layer_speed": c["first_layer_speed"], "outer_wall_volumetric_speed": round(c["outer_wall_speed"] * width * height, 3),
        "input_filename_base": plate.name, "print_time": duration(r.time_s), "used_filament": round(r.filament_mm, 2), "total_weight": round(total, 2)})
    return v


def _change_values(v: dict, mark: list[str], after: tuple[float, float]) -> dict:
    a, b, layer, z, lift, flush, index = (float(x) for x in mark)
    a, b, layer = int(a), int(b), int(layer) - 1
    heat = v["nozzle_temperature"] if layer else v["nozzle_temperature_initial_layer"]

    def feed(s):
        return round(v["filament_max_volumetric_speed"][s] / (np.pi / 4 * v["filament_diameter"][s] ** 2) * 60)
    out = {**v, "previous_extruder": a, "next_extruder": b, "current_extruder": a, "layer_num": layer, "layer_z": z, "toolchange_z": z, "z_after_toolchange": z,
           "max_layer_z": z, "flush_length": flush, "toolchange_count": int(index), "old_filament_temp": heat[a], "new_filament_temp": heat[b],
           "old_retract_length": v["retraction_length"][a], "new_retract_length": v["retraction_length"][b], "old_filament_e_feedrate": feed(a), "new_filament_e_feedrate": feed(b),
           "x_after_toolchange": after[0], "y_after_toolchange": after[1], "lift_z": lift}
    out.update({f"flush_length_{k}": round(flush / 4, 3) for k in (1, 2, 3, 4)}, old_retract_length_toolchange=out["old_retract_length"], new_retract_length_toolchange=out["new_retract_length"])
    return out


_XY = re.compile(r"G[01] X(-?[\d.]+) Y(-?[\d.]+)")


def expand(body: str, config: dict, values, r: engine.SliceResult) -> str:
    """Puts the G-code of the user where the engine left a mark, and the progress of the print."""
    report = config["progress_report"]
    if report == "none" and "\n;@" not in body:
        return body
    lines, out, layer = body.split("\n"), [], 0
    v = values() if config["gcode_language"] == "macro" else {}
    done = np.concatenate([[0.0], np.cumsum(r.layers[:, 2])]) if len(r.layers) else np.zeros(1)
    total = max(float(done[-1]), 1.0)
    for k, line in enumerate(lines):
        if line == ";LAYER_CHANGE":
            layer += 1
            out.append(line)
            continue
        if line.startswith(";HEIGHT:") and report != "none":
            past = float(done[min(layer - 1, len(done) - 1)])
            out += [line, f"M73 P{100 * past / total:.0f} R{(total - past) / 60:.0f}"]
            if report == "layers":
                out.append(f"M73 L{layer}")
            continue
        if line == _MARK_LAYER:
            z = round(float(r.layers[layer - 1][0]), 3)
            here = {**v, "layer_num": layer - 1, "layer_z": z, "max_layer_z": z} if v else {"layer_num": layer, "layer_z": z}
            out += _use(config["layer_gcode"], config, here, "G-code of each layer").strip("\n").split("\n")
            continue
        if line.startswith(";@change "):
            after = next((m for text in lines[k:k + 400] if (m := _XY.match(text))), None)
            place = (float(after[1]), float(after[2])) if after else (0.0, 0.0)
            here = _change_values(v, line.split()[1:], place)
            out += _use(config["change_gcode"], config, here, "filament change G-code").strip("\n").split("\n")
            continue
        if line.startswith(";@initial "):
            a = int(line.split()[1])
            out += _use(config["initial_gcode"], config, {**v, "next_extruder": a, "previous_extruder": a, "current_extruder": a}, "G-code of the first filament").strip("\n").split("\n")
            continue
        out.append(line)
    return "\n".join(out)


def duration(seconds: float) -> str:
    s = max(1, round(seconds))
    d, s = divmod(s, 86400)
    h, s = divmod(s, 3600)
    m, s = divmod(s, 60)
    parts = [(d, "d"), (h, "h"), (m, "m"), (s, "s")]
    while len(parts) > 1 and parts[0][0] == 0:
        parts.pop(0)
    return " ".join(f"{v}{k}" for v, k in parts)


def release_temperature(project: Project, plate: Plate) -> int:
    """The coldest release temperature asked by the objects of the plate."""
    return min([project.item_config(plate, i)["release_temperature"] for i in plate.items if i.kind == "part"]
               or [project.plate_config(plate)["release_temperature"]])


def read_back(gcode: str, config: dict) -> tuple[np.ndarray, np.ndarray]:
    """Moves and layers of a G-code, counted from the front left corner of the bed."""
    moves, layers = engine.view(gcode, config["filament_diameter"])
    left, front = extras.corner(config)
    if left or front:
        moves = moves.copy()
        moves[:, [0, 3]] -= left
        moves[:, [1, 4]] -= front
    return moves, layers


def limits(config: dict) -> dict:
    """Where the G-code may go."""
    left, front = extras.corner(config)
    return {"x_min": left, "x_max": left + config["bed_x"], "y_min": front, "y_max": front + config["bed_y"], "max_z": config["eject_height"] or config["bed_z"]}


def _volumes(project: Project, plate: Plate, item, x: float, y: float) -> list[tuple]:
    """Volumes that cross the copy of ``item`` at x, y, in the coordinates of that copy."""
    w, d, h = project.size(item)
    out = []
    for v in plate.items:
        if v.kind == "part":
            continue
        vw, vd, vh = project.size(v)
        cfg = project.item_config(plate, v)
        for vx, vy in v.copies:
            if abs(vx - x) < (vw + w) / 2 and abs(vy - y) < (vd + d) / 2 and v.z < h and v.z + vh > 0:
                tri = project.geometry(v) + np.array([vx - x, vy - y, v.z], np.float32)
                carries = extras.carries(v.kind)
                if carries:                             # its settings, on top of those of the part
                    mine = project.item_config(plate, item)
                    own = {**mine, **{k: a for k, a in v.overrides.items() if carries(schema.BY_KEY[k])}}
                    if own != mine:
                        out.append((ENGINE_KIND[v.kind], tri, 1.0, schema.to_engine(own, slot=item.slot)))
                    continue
                out.append((ENGINE_KIND[v.kind], tri, cfg["infill_density"] / 100, cfg["infill_pattern"]))
    return out


def slice_plate(project: Project, plate: Plate, progress=None) -> engine.SliceResult:
    """Slices ``plate`` and stores its G-code in it. Raises EngineError or Cancelled."""
    if plate.external:
        raise engine.EngineError("this plate comes from another slicer")
    items = [i for i in plate.items if i.copies and i.kind == "part"]
    if not items:
        raise engine.EngineError("the plate is empty")
    key = project.slice_key(plate)
    config = schema.resolve(project.plate_config(plate))
    several = _filaments(project, plate, config) if len(project.filaments) > 1 else None
    meshes, owners = [], []
    for i in items:
        cfg = schema.resolve(project.item_config(plate, i))
        ranges = _ranges(project.item_config(plate, i)) + _steps(plate, project.item_config(plate, i))
        free = []                                # copies that no volume touches share one slicing
        for x, y in i.copies:
            volumes = _volumes(project, plate, i, x, y)
            if volumes:
                meshes.append(engine.MeshInput(project.geometry(i), cfg, [(x, y)], i.name, volumes, project.painted(i), ranges=ranges, **_colors(project, i)))
                owners.append(i)
            else:
                free.append((x, y))
        if free:
            meshes.append(engine.MeshInput(project.geometry(i), cfg, free, i.name, paint=project.painted(i), ranges=ranges, **_colors(project, i)))
            owners.append(i)
    for mesh in meshes:
        extras.prepare(mesh)
    wanted = config
    if config["layer_gcode"].strip() and (config["gcode_language"] == "macro" or "{layer_" in config["layer_gcode"]):
        wanted = {**config, "layer_gcode": _MARK_LAYER}
    up = extras.lift(config)
    steps = [(float(z) + (up if z > 0 else 0), schema.resolve({**config, **values})) for z, values in plate.steps]
    result = engine.run(wanted, meshes, progress, plate.pauses, several, steps, plate.stops, [(z + up, text) for z, text in extras.at_heights(config)])
    result.body = expand(result.body, config, lambda: macro_values(project, plate, result), result)
    result.damaged = list(dict.fromkeys(owners[k].name for k in result.damaged))
    result.notes = [(kind, owners[k].name, *numbers) for kind, k, *numbers in result.notes]
    plate.gcode, plate.sliced_key = document(project, plate, config, result), key
    return result


def _ranges(config: dict) -> list[tuple]:
    """Settings that change with the height, as the engine wants them."""
    return [(z0, z1, schema.resolve({**config, **values})) for z0, z1, values in extras.ranges(config)]


def _steps(plate: Plate, config: dict) -> list[tuple]:
    """What the steps of a test bench change in an object: walls, infill, speeds. The engine changes the rest of the plate."""
    out, ends = [], [float(z) for z, _v in plate.steps[1:]] + [1e6]
    for (z, values), end in zip(plate.steps, ends):
        own = {k: v for k, v in values.items() if schema.BY_KEY[k].scope == "process" and schema.BY_KEY[k].per_object}
        if own:
            out.append((float(z), end, schema.resolve({**config, **own})))
    return out


def _colors(project: Project, item) -> dict:
    """Filaments of an object, as the engine wants them."""
    if len(project.filaments) < 2:
        return {}
    tri, out = project.geometry(item), {"slot": item.slot, "bodies": [], "faces": []}
    at = 0
    for _name, count, slot in item.bodies:
        out["bodies"].append((slot, tri[at:at + count]))
        at += count
    if item.faces:
        f = np.frombuffer(item.faces, np.uint8)
        out["faces"] = [(int(s) - 1, tri[f == s]) for s in np.unique(f) if s]
    out["colors"] = project.brushed(item)
    out["bands"] = [(int(s), a, b) for a, b, s in item.bands]
    return out


def _filaments(project: Project, plate: Plate, config: dict) -> engine.Filaments:
    used = project.used_slots(plate)
    if max(used) >= len(project.filaments):
        raise engine.EngineError(f"filament {max(used) + 1} is used but does not exist")
    series, others = multi.series_state(project, plate)
    try:
        spot = multi.tower_spot(project, plate)
    except ValueError:
        raise engine.EngineError("there is no room for the purge tower") from None
    slots = [schema.resolve(project.slot_config(plate, s)) for s in range(len(project.filaments))]
    flush = multi.purge_matrix(project) * config["flush_multiplier"] / 100
    bed = {k: float(max(slots[s][k] for s in used)) for k in ("bed_temperature_first", "bed_temperature")}
    templates = {k: v for k, v in config.items() if not schema.BY_KEY[k].multiline}
    return engine.Filaments(slots, [f["color"] for f in project.filaments], {
        "flush": ",".join(f"{v:.3f}" for v in flush.ravel()), "series": series, "other_filaments": sum(1 << s for s in others if s < len(slots)),
        "tower_enable": spot is not None, "tower_x": spot[0] if spot else 0.0, "tower_y": spot[1] if spot else 0.0,
        "tower_min_depth": float(multi.min_depth(project, plate)), **bed},
        *((_MARK_CHANGE, ";@initial {next_slot}") if config["gcode_language"] == "macro" else
          (render(config["change_gcode"], templates), render(config["initial_gcode"], templates))))


def slot_grams(project: Project, plate: Plate, r: engine.SliceResult) -> list[dict]:
    """[{slot, total, tower, flush}] in grams, for the filaments really used."""
    out = []
    for s, (printed, tower, flush) in enumerate(zip(r.slot_mm, r.tower_mm, r.flush_mm)):
        if printed + flush > 0:
            c = project.slot_config(plate, s)
            out.append({"slot": s, "total": grams(c, printed + flush), "tower": grams(c, tower), "flush": grams(c, flush)})
    return out


def total_grams(project: Project, plate: Plate, config: dict, r: engine.SliceResult) -> float:
    return sum(q["total"] for q in slot_grams(project, plate, r)) if len(project.filaments) > 1 else grams(config, r.filament_mm)


def grams(config: dict, filament_mm: float) -> float:
    return filament_mm * 3.141592653589793 / 4 * config["filament_diameter"] ** 2 * config["filament_density"] / 1000


def thumbnails(project: Project, plate: Plate) -> list[str]:
    """Pictures shown by Mainsail, Fluidd and KlipperScreen."""
    parts = [project.geometry(i) + np.array([x, y, 0], np.float32) for i in plate.items if i.kind == "part" for x, y in i.copies]
    out = []
    for size in (32, 300):
        text = base64.b64encode(engine.picture(np.concatenate(parts), size)).decode()
        out += [f"; thumbnail begin {size}x{size} {len(text)}", *(f"; {text[k:k + 78]}" for k in range(0, len(text), 78)), "; thumbnail end", ";"]
    return out


def part_label(project: Project, plate: Plate, config: dict, height: float) -> dict:
    """Where and how the sequencer writes the number of each piece."""
    parts = [i for i in plate.items if i.kind == "part"]
    marks, digits, (left, front) = [], 4, extras.corner(config)
    tallest = max(float(project.size(i)[2]) for i in parts)
    for item in parts:
        if float(project.size(item)[2]) < tallest - 0.35 * config["layer_height"] - 0.05:
            raise engine.EngineError(f"{item.name}: to number the pieces, every object of the plate must have the same height")
        place = project.label_place(item, config["part_number_size"])
        if place is None:
            raise engine.EngineError(f"{item.name}: no flat place on its top for a number of {config['part_number_size']:g} mm")
        marks += [[round(x + place[0] + left, 3), round(y + place[1] + front, 3)] for x, y in item.copies]
        digits = min(digits, place[2])
    return {"marks": marks, "digits": digits, "z": round(height, 3), "size": config["part_number_size"],
            "h": config["layer_height"], "w": round(config["nozzle_diameter"] * 1.05, 3), "flow": config["flow_ratio"],
            "filament": config["filament_diameter"], "retract": config["retraction_length"], "v_retract": config["retraction_speed"],
            "speed": min(30.0, config["top_surface_speed"]), "travel": config["travel_speed"]}


def document(project: Project, plate: Plate, config: dict, r: engine.SliceResult) -> str:
    """Header (start G-code), tagged body, footer (end G-code, estimates, settings)."""
    grams_, many = total_grams(project, plate, config, r), len(project.filaments) > 1
    if many:                                     # the head and the foot are printed with the first and the last filament
        config = schema.resolve(project.slot_config(plate, r.last_slot))
        used = project.used_slots(plate)
        bed = {k: max(project.slot_config(plate, s)[k] for s in used) for k in ("bed_temperature_first", "bed_temperature")}
        first = {**schema.resolve(project.slot_config(plate, r.first_slot)), **bed}
        config = {**config, **bed}
    values = {**(first if many else config), "layer_count": len(r.layers), "part_height": round(r.height, 3),
              "print_time_s": round(r.time_s), "filament_g": round(grams_, 2)}
    head = [f"; generated by {app_info.NAME} {app_info.VERSION}",
            f"; estimated printing time (normal mode) = {duration(r.time_s)}",
            f"; filament used [mm] = {r.filament_mm:.2f}",
            f"; filament used [g] = {grams_:.2f}",
            f"; total layers count = {len(r.layers)}",
            f"; part_height_mm = {r.height:.3f}",
            f"; contact_area_mm2 = {r.contact_mm2:.1f}",
            f"; release_temperature = {release_temperature(project, plate)}", ""]
    head.insert(-1, f"; pieces = {sum(len(i.copies) for i in plate.items if i.kind == 'part')}")
    if config["part_numbers"]:
        head.insert(-1, f"; {marking.LABEL_KEY} = {json.dumps(part_label(project, plate, config, r.height), separators=(',', ':'))}")
    if many:
        values.update(multi.start_values(project, r.first_slot, r.changes, {q["slot"] for q in slot_grams(project, plate, r)}))
        info = [{"filament": q["slot"] + 1, "type": project.filaments[q["slot"]]["config"]["filament_type"], "color": project.filaments[q["slot"]]["color"],
                 "g": round(q["total"], 2), "tower_g": round(q["tower"], 2), "flush_g": round(q["flush"], 2)} for q in slot_grams(project, plate, r)]
        head[-1:] = [f"; filament_changes = {r.changes}", f"; filaments = {json.dumps(info, separators=(',', ':'))}",
                     f"; filament_colour = {';'.join(f['color'] for f in project.filaments)}", ""]
    if config["printer_model"]:
        head.insert(-1, f"; printer_model = {config['printer_model']}")
    if config["printer_model_id"]:
        head.insert(-1, f"; printer_model_id = {config['printer_model_id']}")
    head += thumbnails(project, plate)
    end = values
    if config["gcode_language"] == "macro":
        values = macro_values(project, plate, r)
        end = {**values, "current_extruder": r.last_slot, "layer_num": max(0, len(r.layers) - 1), "layer_z": values["max_layer_z"]}
    head += _use(config["start_gcode"], config, values, "start G-code").splitlines()
    # Every body starts and ends with the filament retracted: this is the first retraction.
    head += ["G21", "G90", "M83", "G92 E0"]
    pull = first if many else config
    if pull["retraction_length"] > 0:
        head.append(f"G1 E-{pull['retraction_length']:g} F{pull['retraction_speed'] * 60:.0f}")
    foot = _use(config["end_gcode"], config, end, "end G-code").splitlines() + ["", "; settings"]
    for s in schema.SETTINGS:
        if not s.multiline and s.key != "release_temperature" and (s.key not in schema.MULTI_KEYS or len(project.filaments) > 1) \
                and (s.key not in schema.QUIET_KEYS or config[s.key] != s.default):
            v = config[s.key]
            foot.append(f"; {s.key} = {int(v) if isinstance(v, bool) else f'{v:g}' if isinstance(v, float) else v}")
    text = "\n".join(head) + f"\n{BODYSTART_TAG}\n" + r.body + f"{BODYEND_TAG}\n" + "\n".join(foot) + "\n"
    try:
        return extras.rewrite(config, text)
    except ValueError as exc:
        raise engine.EngineError(str(exc)) from None
