"""Reads the description of a printer in a file made for it by another slicer.

The user slices anything with the slicer already set up for the machine, and opens the result
here: G-code or ``.gcode.3mf`` of Bambu Studio, OrcaSlicer, Creality Print or PrusaSlicer, or a 3MF
project. Bed, nozzle, retraction and the start, end and change G-code are taken from it. Nothing
of those slicers is shipped with this one: the values are the ones of the user's own file.
"""

from __future__ import annotations

import json
import math
import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

import bgcode
from slicer import macros, schema

MAX_SIZE = 400_000_000
# Values this application gives by itself to the macros (see ``job.macro_values``).
OWN = set("""layer_num layer_z max_layer_z max_print_z total_layer_count initial_extruder initial_tool initial_no_support_extruder current_extruder next_extruder
 previous_extruder num_extruders is_extruder_used nozzle_temperature temperature nozzle_temperature_initial_layer first_layer_temperature nozzle_temperature_range_high
 bed_temperature first_layer_bed_temperature bed_temperature_initial_layer bed_temperature_initial_layer_single bed_temperature_initial_layer_vector filament_type
 filament_diameter filament_density filament_max_volumetric_speed filament_flow_ratio extrusion_multiplier filament_colour extruder_colour nozzle_diameter layer_height
 initial_layer_print_height first_layer_height retraction_length retract_length retraction_speed retract_speed deretraction_speed z_hop printable_height max_print_height
 print_bed_min print_bed_max print_bed_size first_layer_print_min first_layer_print_max first_layer_print_size curr_bed_type printer_model total_toolchanges toolchange_count
 has_wipe_tower wipe_avoid_perimeter outer_wall_speed inner_wall_speed travel_speed initial_layer_speed outer_wall_volumetric_speed input_filename_base print_time
 used_filament total_weight flush_length flush_length_1 flush_length_2 flush_length_3 flush_length_4 old_filament_temp new_filament_temp old_retract_length new_retract_length
 old_retract_length_toolchange new_retract_length_toolchange old_filament_e_feedrate new_filament_e_feedrate toolchange_z z_after_toolchange x_after_toolchange y_after_toolchange""".split())


class MachineError(ValueError):
    pass


@dataclass
class Machine:
    name: str
    values: dict                                    # settings of the printer profile
    missing: list[str] = field(default_factory=list)        # names used by its G-code and unknown here
    notes: list[str] = field(default_factory=list)


def value(text):
    """Text of a configuration -> number, text or list."""
    if isinstance(text, list):
        return [value(t) for t in text]
    text = str(text).strip()
    if re.fullmatch(r"-?\d+", text):
        return int(text)
    if re.fullmatch(r"-?(\d+\.\d*|\.\d+)", text):
        return float(text)
    if len(text) > 1 and text[0] == text[-1] == '"':
        return text[1:-1]
    parts = text.split(",")
    if len(parts) > 1 and all(re.fullmatch(r"\s*-?[\d.]+\s*", p) for p in parts):
        return [value(p) for p in parts]
    if ";" in text and "\\n" not in text and len(text) < 2000:
        return [value(p) for p in text.split(";")]
    return text


def _comments(raw: str) -> dict:
    """``; key = value`` lines: the settings written by a slicer in its G-code."""
    out = {}
    for m in re.finditer(r"(?m)^; ([a-z][a-z0-9_]*) = ?(.*)$", raw):
        out[m[1]] = m[2].rstrip("\r")
    return out


def _gcode(raw: str) -> dict:
    # The settings are at one of the two ends of the file.
    return _comments(raw if len(raw) < 6_000_000 else raw[:3_000_000] + "\n" + raw[-3_000_000:])


def settings_of(path: Path) -> dict:
    path = Path(path)
    if path.stat().st_size > MAX_SIZE:
        raise MachineError(f"{path.name} is too large")
    if path.suffix.lower() != ".3mf":
        try:
            return _gcode(bgcode.read(path))
        except bgcode.BinaryError as exc:
            raise MachineError(f"{path.name} cannot be read: {exc}") from None
    try:
        with zipfile.ZipFile(path) as z:
            names = z.namelist()

            def read(name):
                if z.getinfo(name).file_size > MAX_SIZE:
                    raise MachineError(f"{path.name} is too large")
                return z.read(name).decode("utf-8", "replace")
            out = {}
            if "Metadata/project_settings.config" in names:
                data = json.loads(read("Metadata/project_settings.config"))
                out = data if isinstance(data, dict) else {}
            if "Metadata/Slic3r_PE.config" in names:
                out = _comments(read("Metadata/Slic3r_PE.config"))
            sliced = next((n for n in names if re.fullmatch(r"Metadata/plate_\d+\.gcode", n)), None)
            if not out.get("machine_start_gcode") and sliced:
                out = {**out, **_gcode(read(sliced))}
            if "Metadata/slice_info.config" in names and (m := re.search(r'key="printer_model_id" value="([^"]+)"', read("Metadata/slice_info.config"))):
                out["printer_model_id"] = m[1]
            return out
    except (zipfile.BadZipFile, KeyError, ValueError) as exc:
        raise MachineError(f"{path.name} cannot be read: {exc}") from None


def _first(v, default=None):
    v = value(v) if not isinstance(v, (int, float)) else v
    return (v[0] if v else default) if isinstance(v, list) else v if v != "" else default


def _text(v) -> str:
    v = v[0] if isinstance(v, list) and v else v
    v = str(v or "")
    if len(v) > 1 and v[0] == v[-1] == '"' and '"' not in v[1:-1].replace('\\"', ""):
        v = v[1:-1].replace('\\"', '"')
    return v.replace("\\n", "\n").replace("\\t", "\t").strip("\n") if "\n" not in v else v.strip("\n")


def _points(v) -> list[tuple[float, float]]:
    text = ",".join(map(str, v)) if isinstance(v, list) else str(v or "")
    return [(float(a), float(b)) for a, b in re.findall(r"(-?[\d.]+)x(-?[\d.]+)", text)]


def read(path: Path) -> Machine:
    """Printer profile described by a file. Raises MachineError when there is not enough in it."""
    s = settings_of(path)
    orca = "machine_start_gcode" in s
    if not orca and "start_gcode" not in s:
        raise MachineError(f"{Path(path).name} does not hold the settings of a printer. Open a G-code file, or a 3MF project, "
                           "made by Bambu Studio, OrcaSlicer, Creality Print or PrusaSlicer for your printer")
    bed = _points(s.get("printable_area" if orca else "bed_shape"))
    height = _first(s.get("printable_height" if orca else "max_print_height"))
    nozzle = _first(s.get("nozzle_diameter"))
    if len(bed) < 3 or not isinstance(height, (int, float)) or not isinstance(nozzle, (int, float)):
        raise MachineError(f"{Path(path).name} does not give the size of the bed and the nozzle")
    xs, ys = [p[0] for p in bed], [p[1] for p in bed]
    notes = []
    left, front, width, depth = min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)
    circle = len(bed) > 8 and all(abs(math.hypot((x - left) / width * 2 - 1, (y - front) / depth * 2 - 1) - 1) < 0.03 for x, y in bed)
    if (left or front) and "bed_left" not in schema.BY_KEY:
        raise MachineError("The origin of this printer is not at the front left corner of its bed: it is not supported yet")
    if circle and "bed_round" not in schema.BY_KEY:
        raise MachineError("Round beds are not supported yet")
    if len(bed) > 8 and not circle:
        raise MachineError("The bed of this printer is neither a rectangle nor a disc: it is not supported")
    flavor = str(_first(s.get("gcode_flavor"), "marlin"))
    out = {"bed_x": round(width, 2), "bed_y": round(depth, 2), "bed_z": float(height), "nozzle_diameter": float(nozzle),
           "gcode_flavor": {"klipper": "klipper", "reprapfirmware": "reprap", "smoothie": "smoothie", "repetier": "repetier"}.get(flavor, "marlin"), "gcode_language": "macro", "exclude_objects": flavor == "klipper"}
    if flavor not in ("klipper", "marlin", "marlin2", "reprapfirmware", "smoothie", "repetier"):
        notes.append(f"Its firmware ({flavor}) is treated like Marlin")
    if left or front:
        out.update(bed_left=float(left), bed_front=float(front))
    if circle:
        out["bed_round"] = True
    model = _text(s.get("printer_model"))
    maker = model.startswith("Bambu Lab")
    texts = {
        "start_gcode": _text(s.get("machine_start_gcode" if orca else "start_gcode")),
        "end_gcode": _text(s.get("machine_end_gcode" if orca else "end_gcode")),
        "layer_gcode": "\n".join(t for t in (_text(s.get("before_layer_change_gcode" if orca else "before_layer_gcode")),
                                             _text(s.get("layer_change_gcode" if orca else "layer_gcode"))) if t),
        "change_gcode": _text(s.get("change_filament_gcode" if orca else "toolchange_gcode"))}
    # The settings of this application already write what these templates only repeat.
    texts["layer_gcode"] = re.sub(r"(?m)^\s*;.*$\n?|^\s*G92 E0\s*$\n?", "", texts["layer_gcode"]).strip()
    if not texts["change_gcode"]:
        texts["change_gcode"] = "T[next_extruder]"
    out.update(texts, initial_gcode="T[next_extruder]")
    for ours, theirs in (("retraction_length", ("retraction_length", "retract_length")), ("retraction_speed", ("retraction_speed", "retract_speed")),
                         ("deretraction_speed", ("deretraction_speed", "deretract_speed")), ("z_hop", ("z_hop", "retract_lift")), ("restart_extra", ("retract_restart_extra",))):
        v = next((_first(s[k]) for k in theirs if k in s), None)
        if isinstance(v, (int, float)) and ours in schema.BY_KEY and (v > 0 or ours in ("retraction_length", "z_hop", "restart_extra")):
            out[ours] = float(v)
    fed = _first(s.get("filament_diameter"))
    if "feed" in schema.BY_KEY:                                      # extras/feed
        cubic = _first(s.get("pellet_flow_coefficient"))
        if str(_first(s.get("pellet_modded_printer"), "0")) in ("1", "true") and isinstance(cubic, (int, float)) and cubic > 0:
            out.update(feed="pellets", feed_volume=float(cubic))
        elif isinstance(fed, (int, float)) and 0.5 <= fed <= 20:
            out["feed_diameter"] = float(fed)
    if zone := _points(s.get("bed_exclude_area")):
        out["bed_exclude"] = ",".join(f"{x:g}x{y:g}" for x, y in zone)
    if model:
        out["printer_model"] = model
    if s.get("printer_model_id"):
        out["printer_model_id"] = str(s["printer_model_id"])
    if pause := _text(s.get("machine_pause_gcode" if orca else "pause_print_gcode")):
        out["pause_gcode"] = pause
    if s.get("curr_bed_type"):
        out["plate_type"] = _text(s["curr_bed_type"])
    changes = sum(v for k in ("machine_load_filament_time", "machine_unload_filament_time") if isinstance(v := _first(s.get(k, 0)), (int, float)))
    if changes:
        out["change_time"] = float(changes)
    if maker:                       # its machines throw the purge away by themselves
        out.update(filament_system="machine", progress_report="layers")
    elif flavor != "klipper":
        out["progress_report"] = "percent"
    used = set()
    for text in texts.values():
        try:
            used |= macros.names(text)
        except macros.MacroError as exc:
            notes.append(f"A part of its G-code is not understood: {exc}")
    kept = {n: value(s[n]) for n in sorted(used - OWN) if n in s}
    missing = sorted(n for n in used - OWN - set(kept) if not re.fullmatch(r"\w+_\d+", n))
    out["macro_values"] = json.dumps(kept, ensure_ascii=False) if kept else ""
    for k in list(out):
        out[k] = schema.coerce(k, out[k])
    if maker:
        notes.append("Keep the calibrations of the printer itself: the pressure advance of the filaments stays at 0 here unless you measured it")
    return Machine(_text(s.get("printer_settings_id")) or model or Path(path).stem, out, missing, notes)
