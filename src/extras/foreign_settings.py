"""Takes the print and filament settings from a file made by another slicer, or by this one.

Reads what the file of the user itself says (``key = value`` at the end of a G-code, project of a 3MF, exported
profile) and translates the names. What has no equivalent here is listed, never guessed.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

TITLE = "Settings from another slicer"
TIP = "Opens a G-code, a 3MF project or an exported profile of Bambu Studio, OrcaSlicer, Creality Print or PrusaSlicer, and makes profiles of its print and filament settings. Also reads the G-code made here."
ASKED = "OrcaSlicer #2294"
ORDER = 6
GROUP = "comfort"

FRENCH = """
Settings from another slicer => Réglages d'un autre slicer
Opens a G-code, a 3MF project or an exported profile of Bambu Studio, OrcaSlicer, Creality Print or PrusaSlicer, and makes profiles of its print and filament settings. Also reads the G-code made here. => Ouvre un G-code, un projet 3MF ou un profil exporté de Bambu Studio, OrcaSlicer, Creality Print ou PrusaSlicer, et fait des profils de ses réglages d'impression et de filament. Lit aussi les G-code faits ici.
Settings from another slicer… => Réglages d'un autre slicer…
Choose a file of the other slicer => Choisissez un fichier de l'autre slicer
Print settings => Réglages d'impression
Filament settings => Réglages de filament
{0} read, {1} different from the current ones => {0} lus, {1} différents des réglages actuels
Name of the profile => Nom du profil
Make the profiles => Créer les profils
No setting was recognised in {0} => Aucun réglage reconnu dans {0}
{0} is only the difference with the profile {1}, which is not in the file: the other values are those of this application. A sliced G-code holds everything. => {0} ne contient que l'écart avec le profil {1}, absent du fichier : les autres valeurs sont celles de cette application. Un G-code tranché contient tout.
The infill pattern {0} does not exist here: gyroid instead => Le motif de remplissage {0} n'existe pas ici : gyroïde à la place
The automatic brim does not exist here: no brim => La bordure automatique n'existe pas ici : pas de bordure
Check the speeds and the flow with a first small print: the two slicers do not cut the same way. => Vérifiez les vitesses et le débit avec une petite pièce : les deux slicers ne découpent pas de la même façon.
A name is needed, other than those of the built-in profiles => Il faut un nom, différent de ceux des profils intégrés
Profiles made: {0} => Profils créés : {0}
"""

# ours: (names elsewhere: Bambu Studio and OrcaSlicer first, then PrusaSlicer)
PRINT = {
    "layer_height": ("layer_height",), "first_layer_height": ("initial_layer_print_height", "first_layer_height"),
    "first_layer_width": ("initial_layer_line_width", "first_layer_extrusion_width"), "outer_wall_width": ("outer_wall_line_width", "external_perimeter_extrusion_width"),
    "inner_wall_width": ("inner_wall_line_width", "perimeter_extrusion_width"), "infill_width": ("sparse_infill_line_width", "infill_extrusion_width"),
    "solid_infill_width": ("internal_solid_infill_line_width", "solid_infill_extrusion_width"), "top_surface_width": ("top_surface_line_width", "top_infill_extrusion_width"),
    "support_width": ("support_line_width", "support_material_extrusion_width"), "xy_compensation": ("xy_contour_compensation", "xy_size_compensation"),
    "elephant_foot": ("elefant_foot_compensation",), "ironing_spacing": ("ironing_spacing",), "ironing_flow": ("ironing_flow", "ironing_flowrate"),
    "wall_count": ("wall_loops", "perimeters"), "avoid_crossing_walls": ("reduce_crossing_wall", "avoid_crossing_perimeters"),
    "top_layers": ("top_shell_layers", "top_solid_layers"), "top_thickness": ("top_shell_thickness", "top_solid_min_thickness"),
    "bottom_layers": ("bottom_shell_layers", "bottom_solid_layers"), "bottom_thickness": ("bottom_shell_thickness", "bottom_solid_min_thickness"),
    "infill_density": ("sparse_infill_density", "fill_density"), "infill_angle": ("infill_direction", "fill_angle"),
    "support_enable": ("enable_support", "support_material"), "support_threshold": ("support_threshold_angle", "support_material_threshold"),
    "support_plate_only": ("support_on_build_plate_only", "support_material_buildplate_only"), "support_z_gap": ("support_top_z_distance", "support_material_contact_distance"),
    "support_xy_gap": ("support_object_xy_distance",), "support_interface_layers": ("support_interface_top_layers", "support_material_interface_layers"),
    "skirt_loops": ("skirt_loops", "skirts"), "skirt_distance": ("skirt_distance",), "brim_width": ("brim_width",), "brim_gap": ("brim_object_gap", "brim_separation"),
    "first_layer_speed": ("initial_layer_speed", "first_layer_speed"), "outer_wall_speed": ("outer_wall_speed", "external_perimeter_speed"),
    "inner_wall_speed": ("inner_wall_speed", "perimeter_speed"), "infill_speed": ("sparse_infill_speed", "infill_speed"), "solid_infill_speed": ("internal_solid_infill_speed", "solid_infill_speed"),
    "top_surface_speed": ("top_surface_speed", "top_solid_infill_speed"), "bridge_speed": ("bridge_speed",), "overhang_speed": ("overhang_3_4_speed",),
    "gap_fill_speed": ("gap_infill_speed", "gap_fill_speed"), "support_speed": ("support_speed", "support_material_speed"),
    "support_interface_speed": ("support_interface_speed", "support_material_interface_speed"), "ironing_speed": ("ironing_speed",), "travel_speed": ("travel_speed",),
    "default_acceleration": ("default_acceleration",), "outer_wall_acceleration": ("outer_wall_acceleration", "external_perimeter_acceleration"),
    "top_surface_acceleration": ("top_surface_acceleration", "top_solid_infill_acceleration"), "bridge_acceleration": ("bridge_acceleration",),
    "first_layer_acceleration": ("initial_layer_acceleration", "first_layer_acceleration"), "travel_acceleration": ("travel_acceleration",),
    "spiral_vase": ("spiral_mode", "spiral_vase"), "fuzzy_skin_thickness": ("fuzzy_skin_thickness",), "fuzzy_skin_distance": ("fuzzy_skin_point_distance", "fuzzy_skin_point_dist"),
    "tower_enable": ("enable_prime_tower", "wipe_tower"), "tower_width": ("prime_tower_width", "wipe_tower_width"), "tower_brim": ("prime_tower_brim_width", "wipe_tower_brim_width"),
    "prime_volume": ("prime_volume",), "flush_into_infill": ("flush_into_infill", "wipe_into_infill"), "flush_into_support": ("flush_into_support",)}
MATERIAL = {
    "filament_type": ("filament_type",), "filament_diameter": ("filament_diameter",), "filament_density": ("filament_density",),
    "flow_ratio": ("filament_flow_ratio", "extrusion_multiplier"), "max_volumetric_speed": ("filament_max_volumetric_speed",),
    "nozzle_temperature_first": ("nozzle_temperature_initial_layer", "first_layer_temperature"), "nozzle_temperature": ("nozzle_temperature", "temperature"),
    "fan_min": ("fan_min_speed", "min_fan_speed"), "fan_max": ("fan_max_speed", "max_fan_speed"), "fan_bridge": ("overhang_fan_speed", "bridge_fan_speed"),
    "fan_off_layers": ("close_fan_the_first_x_layers", "disable_fan_first_layers"), "fan_layer_time": ("fan_cooling_layer_time", "fan_below_layer_time"),
    "slow_layer_time": ("slow_down_layer_time", "slowdown_below_layer_time"), "min_print_speed": ("slow_down_min_speed", "min_print_speed")}
# Retraction of a filament profile, "nil" when it follows the printer.
OWN = {"retraction_length": ("filament_retraction_length", "filament_retract_length"), "retraction_speed": ("filament_retraction_speed", "filament_retract_speed"),
       "deretraction_speed": ("filament_deretraction_speed", "filament_deretract_speed"), "z_hop": ("filament_z_hop", "filament_retract_lift"),
       "retraction_min_travel": ("filament_retraction_minimum_travel", "filament_retract_before_travel"), "wipe_distance": ("filament_wipe_distance",),
       "restart_extra": ("filament_retract_restart_extra",)}
# Settings that may be a share of another one, written with %.
SHARE = {"outer_wall_speed": "inner_wall_speed", "solid_infill_speed": "infill_speed", "top_surface_speed": "solid_infill_speed", "support_interface_speed": "support_speed",
         "first_layer_speed": "inner_wall_speed", "bridge_acceleration": "outer_wall_acceleration", "gap_fill_speed": "inner_wall_speed", "overhang_speed": "outer_wall_speed",
         **{w: "nozzle_diameter" for w in ("first_layer_width", "outer_wall_width", "inner_wall_width", "infill_width", "solid_infill_width", "top_surface_width", "support_width")}}
PERCENT = {"infill_density", "ironing_flow"}
PATTERNS = {"gyroid": "gyroid", "grid": "grid", "triangles": "triangles", "cubic": "cubic", "rectilinear": "rectilinear", "zig-zag": "rectilinear", "zigzag": "rectilinear",
            "line": "rectilinear", "alignedrectilinear": "aligned", "concentric": "concentric", "stars": "stars", "tri-hexagon": "stars", "adaptivecubic": "adaptive_cubic", "supportcubic": "support_cubic",
            "honeycomb": "honeycomb", "hilbertcurve": "hilbert", "archimedeanchords": "archimedean", "octagramspiral": "octagram", "tpmsd": "schwarz_d"}
SURFACES = {"monotonic": "monotonic", "monotoniclines": "monotonic_lines", "monotonicline": "monotonic_lines", "rectilinear": "zigzag", "zig-zag": "zigzag", "alignedrectilinear": "aligned", "concentric": "concentric",
            "hilbertcurve": "hilbert", "archimedeanchords": "archimedean", "octagramspiral": "octagram"}
SEAMS = {"aligned": "aligned", "back": "rear", "rear": "rear", "nearest": "nearest", "random": "random"}
PLATES = {"Cool Plate": "cool_plate_temp", "Engineering Plate": "eng_plate_temp", "High Temp Plate": "hot_plate_temp", "Textured PEI Plate": "textured_plate_temp"}


def read(path: Path) -> dict:
    """Settings written in the file, under the names of its own slicer."""
    from slicer import machine_file
    path = Path(path)
    if path.suffix.lower() == ".json":
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise machine_file.MachineError(f"{path.name} cannot be read: {exc}") from None
        return data if isinstance(data, dict) else {}
    if path.suffix.lower() == ".ini":
        return {m[1]: m[2].strip() for m in re.finditer(r"(?m)^([a-z][a-z0-9_]*) = ?(.*)$", path.read_text(encoding="utf-8", errors="replace"))}
    return machine_file.settings_of(path)


def translate(source: dict) -> tuple[dict, dict, list[str]]:
    """(print settings, filament settings, notes)."""
    from slicer import schema
    from slicer.machine_file import _first
    notes: list[str] = []

    def take(ours: str, names, base: dict) -> None:
        text = next((source[n] for n in names if n in source), None)
        v = _first(text) if text is not None else None
        if v is None or v == "nil":
            return
        if isinstance(v, str) and v.endswith("%"):
            try:
                share = float(v[:-1])
            except ValueError:
                return
            if ours in PERCENT:
                v = share
            elif ours in SHARE and (ref := base.get(SHARE[ours]) or (_first(source.get("nozzle_diameter", 0)) if SHARE[ours] == "nozzle_diameter" else None)):
                v = round(float(ref) * share / 100, 4)
            else:
                return
        if ours.endswith("_acceleration") and v == 0 and ours in ("default_acceleration", "travel_acceleration"):
            return
        try:
            base[ours] = schema.coerce(ours, v)
        except ValueError:
            pass

    if "infill_density" in source and "nozzle_temperature" in source and "wall_count" in source:       # a file made here
        own = {k: _first(v) if schema.BY_KEY[k].kind != "text" else v for k, v in source.items() if k in schema.BY_KEY}
        parts: list[dict] = [{}, {}]
        for k, v in own.items():
            scope = schema.BY_KEY[k].scope
            if scope != schema.PRINTER:
                try:
                    parts[scope == schema.FILAMENT][k] = schema.coerce(k, str(v))
                except ValueError:
                    pass
        return parts[0], parts[1], []

    print_, material = {}, {}
    for ours, names in sorted(PRINT.items(), key=lambda q: q[0] in SHARE):      # the shares once their base is known
        take(ours, names, print_)
    for ours, names in MATERIAL.items():
        take(ours, names, material)

    if "own_settings" in schema.BY_KEY:                          # what the filament profile puts in place of the printer (extras/material_own)
        mine: dict = {}
        for ours, names in OWN.items():
            take(ours, names, mine)
        if mine:
            material["own_settings"] = json.dumps(mine, separators=(",", ":"), sort_keys=True)

    pattern = _first(source.get("sparse_infill_pattern", source.get("fill_pattern", "")))
    if pattern:
        if str(pattern) not in PATTERNS:
            notes.append(f"The infill pattern {pattern} does not exist here: gyroid instead")
        print_["infill_pattern"] = PATTERNS.get(str(pattern), "gyroid")
    for ours, names in (("top_pattern", ("top_surface_pattern", "top_fill_pattern")), ("bottom_pattern", ("bottom_surface_pattern", "bottom_fill_pattern"))):
        theirs = next((str(_first(source[n])) for n in names if n in source), "")
        if theirs in SURFACES:
            print_[ours] = SURFACES[theirs]
    if (seam := SEAMS.get(str(_first(source.get("seam_position"))))):
        print_["seam_position"] = seam
    if "wall_sequence" in source:
        print_["wall_order"] = "outer_first" if str(_first(source["wall_sequence"])).startswith("outer") else "inner_first"
    elif "external_perimeters_first" in source:
        print_["wall_order"] = "outer_first" if _first(source["external_perimeters_first"]) == 1 else "inner_first"
    if "ironing_type" in source:
        print_["ironing"] = str(_first(source["ironing_type"])) != "no ironing"
    elif "ironing" in source:
        print_["ironing"] = _first(source["ironing"]) == 1
    if "fuzzy_skin" in source:
        print_["fuzzy_skin"] = str(_first(source["fuzzy_skin"])) not in ("none", "0", "None")
    style = str(_first(source.get("support_type", source.get("support_material_style", ""))) or "")
    if style:
        print_["support_type"] = "tree" if style.startswith(("tree", "organic")) else "grid"
    if "bridge_flow" in source and isinstance(v := _first(source["bridge_flow"]), (int, float)) and 0.5 <= v <= 1.5:
        print_["bridge_flow"] = round(100.0 * v, 2)
    if (brim := str(_first(source.get("brim_type", "")) or "")) and brim != "outer_only":
        if brim == "auto_brim" and print_.get("brim_width"):
            notes.append("The automatic brim does not exist here: no brim")
        print_["brim_width"] = 0.0
    if print_.get("support_threshold") == 0:                      # their automatic value
        del print_["support_threshold"]

    bed = PLATES.get(str(_first(source.get("curr_bed_type")) or ""))
    first = next((k for k in (f"{bed}_initial_layer", "hot_plate_temp_initial_layer", "first_layer_bed_temperature") if k in source), None)
    other = next((k for k in (bed, "hot_plate_temp", "bed_temperature") if k in source), None)
    for ours, theirs in (("bed_temperature_first", first), ("bed_temperature", other)):
        if theirs:
            take(ours, (theirs,), material)
    if _first(source.get("enable_pressure_advance")) == 1:
        take("pressure_advance", ("pressure_advance",), material)
    if material.get("filament_density") == 0:
        del material["filament_density"]
    return print_, material, notes


def names_in(source: dict, stem: str) -> tuple[str, str]:
    from slicer.machine_file import _text
    own = _text(source.get("name"))
    return (_text(source.get("print_settings_id")) or own or stem, _text(source.get("filament_settings_id")).split(";")[0].strip('"') or own or stem)


def window(win):
    from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QLineEdit
    from slicer import profiles, schema
    from slicer.machine_file import MachineError
    from ui import dialogs
    from ui.widgets import Switch, label

    def open_file() -> None:
        name, _ = QFileDialog.getOpenFileName(win, "Choose a file of the other slicer", "", "G-code, 3MF, JSON, INI (*.gcode *.bgcode *.gco *.g *.3mf *.json *.ini)")
        if name:
            offer(Path(name))

    def offer(path: Path) -> None:
        try:
            source = read(path)
            print_, material, notes = translate(source)
        except (MachineError, OSError) as exc:
            dialogs.error(win, "Settings from another slicer", str(exc))
            return
        if not print_ and not material:
            dialogs.error(win, "Settings from another slicer", f"No setting was recognised in {path.name}")
            return
        base = str(source.get("inherits") or "")
        if path.suffix.lower() == ".json" and base:
            notes.insert(0, f"{path.name} is only the difference with the profile {base}, which is not in the file: the other values are those of this application. A sliced G-code holds everything.")
        dlg = dialogs.Dialog(win, "Settings from another slicer", "folder", width=560)
        rows = []
        titles = names_in(source, path.stem)
        for scope, title, values, wanted in ((schema.PROCESS, "Print settings", print_, titles[0]), (schema.FILAMENT, "Filament settings", material, titles[1])):
            if not values:
                continue
            now = win.ws.project.config[scope]
            changed = [k for k, v in values.items() if v != now[k]]
            line = QHBoxLayout()
            line.addWidget(label(title, "Strong"), 1)
            on = Switch(True)
            on.setAccessibleName(title)
            line.addWidget(on)
            dlg.body.addLayout(line)
            dlg.body.addWidget(label(f"{len(values)} read, {len(changed)} different from the current ones", "Muted"))
            field = QLineEdit(wanted)
            field.setAccessibleName("Name of the profile")
            dlg.body.addWidget(field)
            rows.append((scope, values, on, field))
        for text in (*notes, "Check the speeds and the flow with a first small print: the two slicers do not cut the same way."):
            dlg.body.addWidget(label(text, "Muted", wrap=True))
        dlg.add_button("cancel", "Cancel", "outlined")
        dlg.add_button("make", "Make the profiles", "filled", default=True)
        dlg.exec()
        if dlg.result_key != "make":
            return
        made = []
        for scope, values, on, field in rows:
            if not on.isChecked():
                continue
            title = field.text().strip()
            if not title or profiles.is_builtin(scope, title):
                dialogs.error(win, "Settings from another slicer", "A name is needed, other than those of the built-in profiles")
                return
            profiles.save(scope, title, {**schema.defaults(scope), **values})
            win.ws.set_preset(scope, title)
            made.append(title)
        if made:
            win.snackbar.show_message(f"Profiles made: {', '.join(made)}")
    win.prepare_page.add_tool("Settings from another slicer…", open_file, TIP)
    win.offer_settings = offer
