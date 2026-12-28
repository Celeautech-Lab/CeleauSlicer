"""Every slicing setting: the single source of defaults, labels, limits and help.

The interface, the profiles, the command line and the C++ engine all read this
table; the engine has no default of its own and refuses a missing key.
"""

from __future__ import annotations

from dataclasses import dataclass

import extras
from slicer.about import ABOUT

PRINTER, FILAMENT, PROCESS = "printer", "filament", "process"


@dataclass(frozen=True)
class Setting:
    key: str
    scope: str
    page: str
    group: str
    label: str
    default: object
    unit: str = ""
    lo: float = 0
    hi: float = 1e6
    choices: tuple = ()          # ((value, label), ...)
    tip: str = ""
    per_object: bool = False     # may be overridden on one object
    advanced: bool = False
    multiline: bool = False
    hidden: bool = False         # has its own window, not a line of the panel
    sent: bool = False           # text that the engine reads: numbers and separators, on one line

    @property
    def kind(self) -> str:
        if self.choices:
            return "choice"
        if isinstance(self.default, bool):
            return "bool"
        if isinstance(self.default, int):
            return "int"
        return "float" if isinstance(self.default, float) else "text"


def _s(scope, page, group, rows):
    return [Setting(r[0], scope, page, group, r[1], r[2], **{"tip": ABOUT.get(r[0], ""), **(r[3] if len(r) > 3 else {})}) for r in rows]


O, A = {"per_object": True}, {"advanced": True}
OA = {**O, **A}


def u(unit, lo=0, hi=1e6, **kw):
    return {"unit": unit, "lo": lo, "hi": hi, **kw}


SURFACES = (("zigzag", "Zigzag"), ("monotonic", "Zigzag, in order"), ("monotonic_lines", "Lines, in order"), ("aligned", "Aligned lines"), ("concentric", "Concentric"), ("hilbert", "Hilbert curve"),
            ("archimedean", "Spiral"), ("octagram", "Eight-pointed star"))
MAX_FILAMENTS = 16
FILAMENTS = "Multi"                      # page shown only when the series has several filaments
_OWN = "Number of a filament. 0 = the one of the object."
_AUTO = "0 = automatic, from the nozzle diameter."

SETTINGS: list[Setting] = [
    # ------------------------------------------------------------ quality
    *_s(PROCESS, "Quality", "Layers", [
        ("layer_height", "Layer height", 0.2, u("mm", .03, 15, tip="Usual range: 25 % to 75 % of the nozzle diameter. With one filament, each object may have its own.", **O)),
        ("first_layer_height", "First layer height", 0.2, u("mm", .05, 15)),
        ("adaptive_layers", "Adaptive layers", False, {"tip": "Thinner layers on gentle slopes, thicker ones on vertical walls.", **O}),
        ("adaptive_quality", "Adaptive step", 0.08, u("mm", .01, 5, tip="Highest stair step accepted on a slope.", **OA)),
        ("adaptive_min_height", "Adaptive minimum", 0.08, u("mm", .03, 15, **OA)),
        ("adaptive_max_height", "Adaptive maximum", 0.28, u("mm", .05, 15, **OA)),
    ]),
    *_s(PROCESS, "Quality", "Line width", [
        ("first_layer_width", "First layer", 0.0, u("mm", 0, 40, tip=_AUTO)),
        ("outer_wall_width", "Outer wall", 0.0, u("mm", 0, 40, tip=_AUTO, **O)),
        ("inner_wall_width", "Inner walls", 0.0, u("mm", 0, 40, tip=_AUTO, **O)),
        ("infill_width", "Sparse infill", 0.0, u("mm", 0, 40, tip=_AUTO, **O)),
        ("solid_infill_width", "Solid infill", 0.0, u("mm", 0, 40, tip=_AUTO, **OA)),
        ("top_surface_width", "Top surface", 0.0, u("mm", 0, 40, tip=_AUTO, **OA)),
        ("support_width", "Support", 0.0, u("mm", 0, 40, tip=_AUTO, **OA)),
    ]),
    *_s(PROCESS, "Quality", "Seam", [
        ("seam_position", "Seam position", "aligned", {"choices": (
            ("aligned", "Aligned"), ("nearest", "Nearest"), ("rear", "Rear"), ("random", "Random")), **O}),
    ]),
    *_s(PROCESS, "Quality", "Precision", [
        ("xy_compensation", "XY compensation", 0.0, u("mm", -1, 1, tip="Grows (+) or shrinks (-) every contour.", **O)),
        ("elephant_foot", "Elephant foot compensation", 0.1, u("mm", 0, 5, tip="Shrinks the first layer, squashed on the plate.", **O)),
        ("bridge_flow", "Bridge flow", 100.0, u("%", 50, 150, **OA)),
    ]),
    *_s(PROCESS, "Quality", "Ironing", [
        ("ironing", "Iron the top surfaces", False, O),
        ("ironing_spacing", "Ironing spacing", 0.1, u("mm", .03, 5, **OA)),
        ("ironing_flow", "Ironing flow", 12.0, u("%", 0, 50, **OA)),
    ]),
    # ------------------------------------------------------------ strength
    *_s(PROCESS, "Strength", "Walls", [
        ("wall_count", "Wall loops", 3, u("", 0, 100, **O)),
        ("wall_order", "Wall order", "inner_first", {"choices": (("inner_first", "Inner then outer"), ("outer_first", "Outer then inner")), **O}),
        ("thin_walls", "Print thin walls", True, {"tip": "Single line of variable width where two walls do not fit.", **O}),
        ("adaptive_walls", "Variable width walls", True, {"tip": "Facing walls share the thickness left between them instead of leaving a gap or overlapping.", **O}),
        ("gap_fill", "Fill the gaps between walls", True, O),
        ("avoid_crossing_walls", "Travel inside the part", True, {"tip": "Travels go around holes instead of crossing walls: less stringing, fewer retractions.", **O}),
        ("detect_overhangs", "Slow down on overhangs", True, O),
    ]),
    *_s(PROCESS, "Strength", "Top and bottom", [
        ("top_layers", "Top layers", 5, u("", 0, 1000, **O)),
        ("top_thickness", "Minimum top thickness", 0.8, u("mm", 0, 100, **O)),
        ("top_pattern", "Pattern of the top", "zigzag", {"choices": SURFACES, "tip": "In order: each line is drawn after its neighbour, always from the same side. The surface shines the same way everywhere.", **O}),
        ("bottom_pattern", "Pattern of the first layer", "zigzag", {"choices": SURFACES, **OA}),
        ("bottom_layers", "Bottom layers", 4, u("", 0, 1000, **O)),
        ("bottom_thickness", "Minimum bottom thickness", 0.0, u("mm", 0, 100, **O)),
    ]),
    *_s(PROCESS, "Strength", "Infill", [
        ("infill_density", "Infill density", 15.0, u("%", 0, 100, **O)),
        ("infill_pattern", "Infill pattern", "gyroid", {"choices": (
            ("gyroid", "Gyroid"), ("grid", "Grid"), ("triangles", "Triangles"), ("cubic", "Cubic"),
            ("rectilinear", "Rectilinear"), ("aligned", "Aligned lines"), ("stars", "Stars"), ("honeycomb", "Honeycomb"), ("adaptive_cubic", "Cubic, denser near the surfaces"),
            ("support_cubic", "Cubic, denser under the tops"), ("schwarz_p", "Schwarz P"), ("schwarz_d", "Schwarz D"), ("concentric", "Concentric"), ("hilbert", "Hilbert curve"),
            ("archimedean", "Spiral"), ("octagram", "Eight-pointed star")),
            "tip": "Both cubic patterns that get denser have the chosen density near the surfaces and up to four times less in the middle.", **O}),
        ("infill_angle", "Infill angle", 45.0, u("°", 0, 180, **OA)),
        ("infill_overlap", "Infill / wall overlap", 15.0, u("%", 0, 60, **OA)),
    ]),
    # ------------------------------------------------------------ support
    *_s(PROCESS, "Support", "Support", [
        ("support_enable", "Generate supports", False, O),
        ("support_type", "Type", "tree", {"choices": (("tree", "Tree"), ("grid", "Normal")), **O}),
        ("support_threshold", "Overhang angle", 40.0, u("°", 1, 89, tip="Slopes closer to horizontal than this angle are supported.", **O)),
        ("support_plate_only", "On build plate only", False, O),
        ("support_density", "Density (normal)", 15.0, u("%", 2, 100, **O)),
        ("support_z_gap", "Vertical gap", 0.2, u("mm", 0, 15, tip="Rounded up to whole layers.", **O)),
        ("support_xy_gap", "Horizontal gap", 0.6, u("mm", 0, 30, **OA)),
        ("support_interface_layers", "Interface layers", 2, u("", 0, 20, **OA)),
        ("support_interface_density", "Interface density", 80.0, u("%", 5, 100, **OA)),
        ("support_tip_distance", "Tree tip distance", 3.0, u("mm", .5, 20, **OA)),
        ("support_branch_diameter", "Tree branch max diameter", 5.0, u("mm", 1, 100, **OA)),
    ]),
    *_s(PROCESS, "Support", "Adhesion", [
        ("skirt_loops", "Skirt loops", 1, u("", 0, 50)),
        ("skirt_distance", "Skirt distance", 4.0, u("mm", 0, 100)),
        ("brim_width", "Brim width", 0.0, u("mm", 0, 100, tip="A brim holds better but is harder to eject and to clean.", **O)),
        ("brim_gap", "Brim gap", 0.1, u("mm", 0, 2, **OA)),
    ]),
    # ------------------------------------------------------------ speed
    *_s(PROCESS, "Speed", "Speeds", [
        ("first_layer_speed", "First layer", 25.0, u("mm/s", 1, 1000)),
        ("outer_wall_speed", "Outer wall", 50.0, u("mm/s", 1, 1000, **O)),
        ("inner_wall_speed", "Inner walls", 80.0, u("mm/s", 1, 1000, **O)),
        ("infill_speed", "Sparse infill", 100.0, u("mm/s", 1, 1000, **O)),
        ("solid_infill_speed", "Solid infill", 80.0, u("mm/s", 1, 1000, **O)),
        ("top_surface_speed", "Top surface", 45.0, u("mm/s", 1, 1000, **O)),
        ("bridge_speed", "Bridges", 25.0, u("mm/s", 1, 1000, **O)),
        ("overhang_speed", "Overhanging walls", 20.0, u("mm/s", 1, 1000, **O)),
        ("gap_fill_speed", "Gap fill", 35.0, u("mm/s", 1, 1000, **OA)),
        ("support_speed", "Support", 80.0, u("mm/s", 1, 1000, **O)),
        ("support_interface_speed", "Support interface", 50.0, u("mm/s", 1, 1000, **OA)),
        ("ironing_speed", "Ironing", 20.0, u("mm/s", 1, 1000, **OA)),
        ("travel_speed", "Travel", 150.0, u("mm/s", 1, 2000)),
        ("travel_speed_z", "Vertical travel", 10.0, u("mm/s", .5, 200, **A)),
    ]),
    *_s(PROCESS, "Speed", "Acceleration", [
        ("default_acceleration", "Default", 1500.0, u("mm/s²", 10, 100000)),
        ("outer_wall_acceleration", "Outer wall", 1000.0, u("mm/s²", 0, 100000, tip="0 = default acceleration.")),
        ("top_surface_acceleration", "Top surface", 1000.0, u("mm/s²", 0, 100000, tip="0 = default acceleration.", **A)),
        ("bridge_acceleration", "Bridges", 1000.0, u("mm/s²", 0, 100000, tip="0 = default acceleration.", **A)),
        ("first_layer_acceleration", "First layer", 500.0, u("mm/s²", 0, 100000, tip="0 = default acceleration.")),
        ("travel_acceleration", "Travel", 2000.0, u("mm/s²", 10, 100000)),
    ]),
    *_s(PROCESS, "Special", "Special modes", [
        ("spiral_vase", "Spiral vase", False, {"tip": "One continuous rising wall, without top or infill. One object only.", **O}),
        ("fuzzy_skin", "Fuzzy skin", False, O),
        ("fuzzy_skin_thickness", "Fuzzy skin thickness", 0.3, u("mm", 0, 2, **OA)),
        ("part_numbers", "Number every piece", False, {"tip": "Prints a different number in relief on the flat top of every piece of the series."}),
        ("part_number_size", "Height of the digits", 5.0, u("mm", 2, 50)),
        ("fuzzy_skin_distance", "Fuzzy skin point distance", 0.6, u("mm", .1, 5, **OA)),
    ]),
    # ------------------------------------------------------------ several filaments
    *_s(PROCESS, FILAMENTS, "Filament of each function", [
        ("wall_filament", "Walls", 0, u("", 0, MAX_FILAMENTS, tip=_OWN, **O)),
        ("infill_filament", "Sparse infill", 0, u("", 0, MAX_FILAMENTS, tip=_OWN, **O)),
        ("support_filament", "Support", 0, u("", 0, MAX_FILAMENTS, tip="Number of a filament. 0 = one already used in the layer, without an extra change.", **O)),
        ("support_interface_filament", "Support interface", 0, u("", 0, MAX_FILAMENTS, tip="Number of a filament, for example a soluble one. 0 = like the support.", **O)),
        ("paint_depth", "Depth of the painted colors", 0.0, u("mm", 0, 20, tip="0 = as deep as the walls, 0.8 mm at least. Deeper hides the color behind a translucent filament.", **O)),
    ]),
    *_s(PROCESS, FILAMENTS, "Purge", [
        ("tower_enable", "Purge tower", True, {"tip": "Every filament change is purged and primed on it. Without it, the first lines after a change are of mixed colors."}),
        ("tower_width", "Tower width", 35.0, u("mm", 10, 200)),
        ("tower_brim", "Tower brim", 3.0, u("mm", 0, 30)),
        ("tower_speed", "Tower speed", 80.0, u("mm/s", 1, 1000)),
        ("prime_volume", "Prime volume", 20.0, u("mm³", 0, 1000, tip="Least amount printed on the tower after every change.")),
        ("flush_multiplier", "Purge volumes", 100.0, u("%", 0, 400, tip="Scales every volume of the purge table.")),
        ("flush_into_infill", "Purge into the infill", False, {"tip": "Hides a part of the purge in the infill: less waste, but the mixed color may show through thin walls. Only between filaments of the same type."}),
        ("flush_into_support", "Purge into the supports", False, {"tip": "Only between filaments of the same type."}),
    ]),
    # ------------------------------------------------------------ filament
    *_s(FILAMENT, "Filament", "Material", [
        ("filament_type", "Type", "PLA"),
        ("filament_diameter", "Diameter", 1.75, u("mm", .5, 20)),
        ("filament_density", "Density", 1.24, u("g/cm³", .1, 20)),
        ("flow_ratio", "Flow ratio", 1.0, u("", .5, 1.5, tip="Calibrate it for each filament.", **O)),
        ("pressure_advance", "Pressure advance", 0.0, u("", 0, 5, tip="0 = the value of the printer is kept.")),
        ("max_volumetric_speed", "Max volumetric speed", 11.0, u("mm³/s", 0, 5000, tip="Every speed is lowered to stay under this flow. 0 = no limit.")),
    ]),
    *_s(FILAMENT, "Filament", "Temperatures", [
        ("nozzle_temperature_first", "Nozzle, first layer", 215, u("°C", 0, 500)),
        ("nozzle_temperature", "Nozzle", 210, u("°C", 0, 500)),
        ("bed_temperature_first", "Bed, first layer", 60, u("°C", 0, 200)),
        ("bed_temperature", "Bed", 60, u("°C", 0, 200)),
        ("release_temperature", "Release temperature", 30, u("°C", 0, 150, tip="Bed temperature at which the part comes off. Written by the {RELEASE_TEMP} variable of the transition.", **O)),
    ]),
    *_s(FILAMENT, "Filament", "Cooling", [
        ("fan_min", "Fan, normal layers", 60, u("%", 0, 100)),
        ("fan_max", "Fan, short layers", 100, u("%", 0, 100)),
        ("fan_bridge", "Fan, bridges and overhangs", 100, u("%", 0, 100)),
        ("fan_off_layers", "Layers without fan", 1, u("", 0, 1000)),
        ("fan_layer_time", "Full fan range below", 30.0, u("s", 0, 1000, **A)),
        ("slow_layer_time", "Minimum layer time", 8.0, u("s", 0, 1000, tip="Shorter layers are slowed down.")),
        ("min_print_speed", "Minimum speed", 10.0, u("mm/s", .1, 200, **A)),
    ]),
    # ------------------------------------------------------------ printer
    *_s(PRINTER, "Printer", "Machine", [
        ("bed_x", "Bed X", 220.0, u("mm", 10, 5000)),
        ("bed_y", "Bed Y", 220.0, u("mm", 10, 5000)),
        ("bed_z", "Height", 250.0, u("mm", 10, 5000)),
        ("eject_enable", "Parts are ejected automatically", False, {"tip": "Belt or other automatic ejection: turns on the ejection checks."}),
        ("eject_height", "Max part height for the ejection", 0.0, u("mm", 0, 5000, tip="0 = not checked.")),
        ("nozzle_diameter", "Nozzle diameter", 0.4, u("mm", .1, 25)),
        ("gcode_flavor", "Firmware", "klipper", {"choices": (("klipper", "Klipper"), ("marlin", "Marlin"), ("reprap", "RepRapFirmware (Duet)"), ("smoothie", "Smoothieware"), ("repetier", "Repetier")),
            "tip": "Changes the commands of the acceleration, of the pressure advance and of the pause. For Smoothieware and Repetier, the pressure advance of the filament is not written."}),
        ("square_corner_velocity", "Square corner velocity", 5.0, u("mm/s", .1, 100, tip="Used by the time estimate only.", **A)),
        ("object_labels", "Object labels (M486)", False, {"tip": "To cancel one object during a print, with a firmware that has it: Prusa, Marlin with CANCEL_OBJECTS, RepRapFirmware. Not for Klipper.", **A}),
        ("exclude_objects", "Klipper object labels", True, {"tip": "EXCLUDE_OBJECT commands: cancel one object during a print. Needs [exclude_object] in printer.cfg."}),
    ]),
    *_s(PRINTER, "Ejection", "Checks", [
        ("eject_slenderness", "Max height / base width", 3.0, u("", 0, 50, tip="Above it, the part may tip over. Starting value, to set from your tests. 0 = not checked.")),
        ("eject_max_contact", "Max contact area", 0.0, u("cm²", 0, 10000, tip="Largest area that comes off reliably, to measure on your machine. 0 = not checked.")),
    ]),
    *_s(PRINTER, "Ejection", "Sequence", [
        ("eject_lift", "Lift before the ejection", 10.0, u("mm", 0, 500, tip="Never goes above the top of the machine.")),
        ("eject_standby", "Nozzle while waiting", 150, u("°C", 0, 300, tip="Limits oozing during the cooling.")),
        ("eject_floor", "Lowest release temperature", 30, u("°C", 0, 100, tip="Safety floor: below the room temperature, the printer would wait for ever.")),
    ]),
    *_s(PRINTER, "Ejection", "Belt", [
        ("belt_stepper", "Stepper name", "belt", {"tip": "Name of the [manual_stepper] section in printer.cfg."}),
        ("belt_speed", "Speed", 20.0, u("mm/s", .1, 500)),
        ("belt_exit", "Distance to leave a hole", 8.0, u("mm", .1, 500)),
        ("belt_travel", "Longest advance to the next hole", 400.0, u("mm", 1, 10000, tip="Klipper stops the print when no hole is found within this distance.")),
        ("belt_steps", "Holes per ejection", 1, u("", 1, 50)),
    ]),
    *_s(PRINTER, "Printer", "Filament changes", [
        ("filament_system", "Who purges", "tower", {"choices": (
            ("tower", "The purge tower"), ("machine", "The machine (chute, bucket)"), ("nozzles", "Nobody: one nozzle per filament")),
            "tip": "The purge volumes are printed on the tower, or given to the machine as {flush_length}."}),
        ("change_time", "Time of a change", 90.0, u("s", 0, 3600, tip="Used by the time estimate only: measure it on your machine.")),
        ("standby_drop", "Idle nozzles, cooler by", 0, u("°C", 0, 300, tip="With one nozzle per filament. 0 = they stay hot.")),
    ]),
    *_s(PRINTER, "Printer", "Retraction", [
        ("retraction_length", "Length", 0.8, u("mm", 0, 100)),
        ("retraction_speed", "Retraction speed", 35.0, u("mm/s", 1, 200)),
        ("deretraction_speed", "Prime speed", 30.0, u("mm/s", 1, 200)),
        ("retraction_min_travel", "Minimum travel", 1.5, u("mm", 0, 50)),
        ("z_hop", "Z hop", 0.2, u("mm", 0, 30)),
        ("wipe_distance", "Wipe distance", 1.0, u("mm", 0, 100)),
    ]),
    *_s(PRINTER, "Printer", "G-code", [
        ("start_gcode", "Start G-code", "G28", {"multiline": True, "tip": "Settings can be used between braces, e.g. {nozzle_temperature_first}."}),
        ("end_gcode", "End G-code", "", {"multiline": True}),
        ("layer_gcode", "Before each layer", "", {"multiline": True, "advanced": True, "tip": "Variables: {layer_num} (from 1) and {layer_z}."}),
        ("change_gcode", "Filament change", "T{next_slot}", {"multiline": True, "tip": "Several filaments only. Variables: {next_slot} (from 0), {next_number} (from 1), {next_temperature}, {flush_length}, {flush_volume}, {layer_z}, {lift_z}, and the same with previous_."}),
        ("initial_gcode", "First filament of a part", "T{next_slot}", {"multiline": True, "tip": "Several filaments only: at the start of every part."}),
        ("pause_gcode", "Pause", "", {"multiline": True, "advanced": True, "tip": "Empty = PAUSE for Klipper, M226 for RepRapFirmware, M600 for Smoothieware, M0 for the others."}),
        ("gcode_language", "Language of these G-codes", "own", {"choices": (("own", "CeleauSlicer"), ("macro", "Bambu Studio, OrcaSlicer, PrusaSlicer")), **A,
            "tip": "Chosen by itself when the printer is read in a file of another slicer: {if …}, [name] and their variables then work."}),
        ("macro_values", "Values used by these G-codes", "", {"multiline": True, "advanced": True,
            "tip": "JSON: values of the other slicer that these G-codes ask for and that do not exist here."}),
        ("progress_report", "Progress sent to the printer", "none", {"choices": (("none", "Nothing"), ("percent", "Percent and time left (M73)"), ("layers", "Percent, time left and layer")), **A,
            "tip": "For screens that do not compute it. In a series, it covers all the parts of the file."}),
    ]),
    *_s(PRINTER, "Printer", "Identity", [
        ("bed_exclude", "Zone where nothing is printed", "", {"tip": "Corners in mm, for example 0x0,18x0,18x28,0x28. Empty = none.", **A}),
        ("plate_type", "Name of the bed plate", "", {"tip": "Read by the start G-code of some printers, for example Textured PEI Plate.", **A}),
        ("printer_model", "Model", "", {"tip": "Written in the file: a printer of another model is then refused before the print.", **A}),
        ("printer_model_id", "Code of the model", "", {"tip": "Bambu Lab only.", **A}),
    ]),
]

# Settings of the features of src/extras. At their default value, they are written nowhere.
for _m in extras.ALL.values():
    for _place in getattr(_m, "SETTINGS", ()):
        SETTINGS += _s(*_place)
EXTRA_KEYS = extras.setting_keys()

BY_KEY = {s.key: s for s in SETTINGS}
# Decide the layers: one table for each object, or a common one with several filaments (the purge tower needs it).
LAYER_KEYS = tuple(k for k in ("layer_height", "adaptive_layers", "adaptive_quality", "adaptive_min_height", "adaptive_max_height", "exact_height", "layer_profile") if k in BY_KEY)
# Settings without any effect as long as the series has a single filament.
# Written in the files only when they are used: a file made without them does not change.
QUIET_KEYS = {"object_labels", "top_pattern", "bottom_pattern", "gcode_language", "progress_report", "bed_exclude", "plate_type", "printer_model", "printer_model_id"} | EXTRA_KEYS
MULTI_KEYS = {s.key for s in SETTINGS if s.page == FILAMENTS or s.group == "Filament changes" or s.key in ("change_gcode", "initial_gcode")}


def layer_span(c: dict) -> tuple[float, float]:
    """Thinnest and thickest layers that these settings allow."""
    drawn = [float(p.split(":")[1]) for p in c.get("layer_profile", "").split(";") if ":" in p]
    if drawn:
        return min(drawn), max(drawn)
    return (min(c["layer_height"], c["adaptive_min_height"]), max(c["layer_height"], c["adaptive_max_height"])) if c["adaptive_layers"] else (c["layer_height"],) * 2


def keys(scope: str) -> list[str]:
    return [s.key for s in SETTINGS if s.scope == scope]


def defaults(scope: str | None = None) -> dict:
    return {s.key: s.default for s in SETTINGS if scope in (None, s.scope)}


def pause(printer: dict) -> str:
    """G-code that stops the print until the user resumes it."""
    return printer.get("pause_gcode", "").strip() or {"klipper": "PAUSE", "reprap": "M226", "smoothie": "M600"}.get(printer["gcode_flavor"], "M0")


def coerce(key: str, value):
    """Validate one value; raises ValueError with a readable message."""
    s = BY_KEY.get(key)
    if s is None:
        raise ValueError(f"unknown setting: {key}")
    if s.kind == "choice":
        if value not in [c[0] for c in s.choices]:
            raise ValueError(f"{s.label}: unknown choice {value!r}")
        return value
    if s.kind == "bool":
        if isinstance(value, str):
            low = value.strip().lower()
            if low not in ("0", "1", "true", "false", "yes", "no"):
                raise ValueError(f"{s.label}: expected yes or no")
            return low in ("1", "true", "yes")
        return bool(value)
    if s.kind == "text":
        return str(value)
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{s.label}: not a number") from None
    if not s.lo <= number <= s.hi:       # also rejects NaN
        raise ValueError(f"{s.label}: must be between {s.lo:g} and {s.hi:g} {s.unit}".rstrip())
    if s.kind == "int":
        if number != int(number):
            raise ValueError(f"{s.label}: must be a whole number")
        return int(number)
    return number


_WIDTH_RATIO = {"first_layer_width": 1.25, "outer_wall_width": 1.05, "inner_wall_width": 1.125,
                "infill_width": 1.125, "solid_infill_width": 1.05, "top_surface_width": 1.0, "support_width": 0.95}
WIDTHS = tuple(_WIDTH_RATIO)


def resolve(config: dict) -> dict:
    """Complete configuration, with the automatic line widths computed."""
    out = {**defaults(), **config}
    for key, ratio in _WIDTH_RATIO.items():
        if not out[key]:
            out[key] = round(out["nozzle_diameter"] * ratio, 4)
    return out


def to_engine(config: dict, **more) -> str:
    """``key=value`` lines for the engine (G-code templates are handled in Python)."""
    lines = []
    for key, value in resolve(config).items():
        s = BY_KEY.get(key)
        if s is None or s.multiline or s.kind == "text" and not s.sent:
            continue
        if isinstance(value, bool):
            value = "1" if value else "0"
        elif isinstance(value, (int, float)):
            value = f"{value:.6f}"
        lines.append(f"{key}={value}")
    lines += [f"{k}={v:.6f}" if isinstance(v, float) else f"{k}={int(v) if isinstance(v, bool) else v}" for k, v in more.items()]
    return "\n".join(lines) + "\n"
