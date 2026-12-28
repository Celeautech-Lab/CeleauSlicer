"""Printer, filament, process and object profiles: built-in ones, then the user's own."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

import settings
from slicer.schema import BY_KEY, FILAMENT, PRINTER, PROCESS, coerce, defaults, keys

_HEAT = ("M140 S{bed_temperature_first}\nM104 S150\nM190 S{bed_temperature_first}\n"
         "G28\nG90\nG1 Z10 F600\nM109 S{nozzle_temperature_first}")
_OFF_KLIPPER = "G91\nG1 Z5 F600\nG90\nTURN_OFF_HEATERS\nM107\nM84"
_OFF_MARLIN = "G91\nG1 Z5 F600\nG90\nM104 S0\nM140 S0\nM107\nM84"


def _material(kind: str, density: float, nozzle: int, bed: int, fan: tuple, flow: float, release: int) -> dict:
    return {"filament_type": kind, "filament_density": density, "nozzle_temperature_first": nozzle, "nozzle_temperature": nozzle,
            "bed_temperature_first": bed, "bed_temperature": bed, "fan_min": fan[0], "fan_max": fan[1], "fan_bridge": fan[2],
            "fan_off_layers": 3, "max_volumetric_speed": flow, "release_temperature": release}


OBJECT = "object"                        # settings of an object: only those that were changed

# What a material asks of the machine, by type.
ENCLOSURE, DRY, HARD, HOT = "An enclosure is recommended", "Dry the filament first", "Hardened nozzle required", "All-metal hotend required"
NEEDS = {
    "TPU": (DRY, "Direct extruder recommended"),
    "ABS": (ENCLOSURE,), "ASA": (ENCLOSURE,), "HIPS": (ENCLOSURE,),
    "PC": (HOT, ENCLOSURE, DRY), "PA": (HOT, ENCLOSURE, DRY),
    "PP": ("Sticks only to polypropylene tape or a dedicated glue",),
    "PVA": (DRY, "Dissolves in water: for supports, with a second extruder"),
    "PLA-CF": (HARD,), "PETG-CF": (HARD, DRY), "PET-CF": (HARD, HOT, DRY),
    "PA-CF": (HARD, HOT, ENCLOSURE, DRY), "PC-CF": (HARD, HOT, ENCLOSURE, DRY),
}


# Starting points, deliberately moderate; nothing here was tuned on a real machine.
BUILTIN = {
    OBJECT: {},
    PRINTER: {},            # no machine is preset: the user describes his own
    FILAMENT: {
        "Generic PLA": {},
        "Generic PETG": {"filament_type": "PETG", "filament_density": 1.27, "nozzle_temperature_first": 240,
                         "nozzle_temperature": 235, "bed_temperature_first": 75, "bed_temperature": 75,
                         "fan_min": 25, "fan_max": 60, "fan_off_layers": 3, "max_volumetric_speed": 8.0,
                         "release_temperature": 35},
        "Generic TPU": {"filament_type": "TPU", "filament_density": 1.21, "nozzle_temperature_first": 225,
                        "nozzle_temperature": 225, "bed_temperature_first": 45, "bed_temperature": 45,
                        "max_volumetric_speed": 3.0},
        "Generic ASA": {"filament_type": "ASA", "filament_density": 1.07, "nozzle_temperature_first": 255,
                        "nozzle_temperature": 250, "bed_temperature_first": 100, "bed_temperature": 100,
                        "fan_min": 0, "fan_max": 25, "fan_bridge": 40, "fan_off_layers": 3, "release_temperature": 45},
        "Generic ABS": {"filament_type": "ABS", "filament_density": 1.04, "nozzle_temperature_first": 250,
                        "nozzle_temperature": 245, "bed_temperature_first": 100, "bed_temperature": 100,
                        "fan_min": 0, "fan_max": 25, "fan_bridge": 40, "fan_off_layers": 3, "release_temperature": 45},
        "Generic HIPS": _material("HIPS", 1.04, 240, 100, fan=(0, 25, 40), flow=8.0, release=45),
        "Generic PC": _material("PC", 1.20, 270, 110, fan=(0, 20, 30), flow=6.0, release=50),
        "Generic PA (nylon)": _material("PA", 1.14, 255, 90, fan=(0, 30, 40), flow=6.0, release=45),
        "Generic PP": _material("PP", 0.89, 235, 85, fan=(20, 60, 100), flow=4.0, release=40),
        "Generic PVA (support)": _material("PVA", 1.23, 205, 60, fan=(60, 100, 100), flow=4.0, release=30),
        "Generic PLA-CF": _material("PLA-CF", 1.22, 220, 55, fan=(60, 100, 100), flow=8.0, release=30),
        "Generic PETG-CF": _material("PETG-CF", 1.25, 250, 80, fan=(20, 50, 100), flow=8.0, release=35),
        "Generic PET-CF": _material("PET-CF", 1.29, 275, 85, fan=(0, 30, 50), flow=6.0, release=45),
        "Generic PA-CF": _material("PA-CF", 1.09, 275, 95, fan=(0, 30, 40), flow=6.0, release=45),
        "Generic PC-CF": _material("PC-CF", 1.22, 285, 110, fan=(0, 20, 30), flow=6.0, release=50),
    },
    PROCESS: {
        "0.20 mm Standard": {},
        "0.12 mm Fine": {"layer_height": 0.12, "top_layers": 7, "bottom_layers": 6, "outer_wall_speed": 40.0},
        "0.28 mm Draft": {"layer_height": 0.28, "top_layers": 4, "bottom_layers": 3, "wall_count": 2},
        "0.20 mm Strong": {"wall_count": 5, "infill_density": 30.0, "infill_pattern": "cubic", "top_layers": 6, "bottom_layers": 5},
        "0.40 mm, 0.8 nozzle": {"layer_height": 0.4, "first_layer_height": 0.4, "wall_count": 2, "top_layers": 3,
                                "bottom_layers": 3, "outer_wall_speed": 35.0, "inner_wall_speed": 50.0},
    },
}


def printer(firmware: str, drive: str, **sizes) -> dict:
    """Settings of a printer described by its user. ``sizes``: bed_x, bed_y, bed_z, nozzle_diameter."""
    if firmware not in [c[0] for c in BY_KEY["gcode_flavor"].choices] or drive not in ("direct", "bowden"):
        raise ValueError("unknown firmware or extruder")
    values = {"gcode_flavor": firmware, "start_gcode": _HEAT, "end_gcode": _OFF_KLIPPER if firmware == "klipper" else _OFF_MARLIN,
              "retraction_length": 0.8 if drive == "direct" else 5.0}
    n = sizes.get("nozzle_diameter") or 0.4
    if n >= 1:                           # travels, hop and wipe follow the size of the lines
        values.update(retraction_min_travel=round(4 * n, 1), z_hop=round(0.25 * n, 2), wipe_distance=round(2.5 * n, 1))
    return {**values, **{k: coerce(k, v) for k, v in sizes.items()}}


def process_for(nozzle: float) -> str:
    """Name of a process profile whose layers suit this nozzle; made when there is none. Every size follows the nozzle."""
    if 0.35 <= nozzle <= 0.65:
        return next(iter(BUILTIN[PROCESS]))
    half = round(0.5 * nozzle, 2)
    name = f"{half:.2f} mm, {nozzle:g} nozzle"
    if name not in names(PROCESS):
        large = {"wall_count": 2, "top_layers": 3, "bottom_layers": 3, "top_thickness": 0.0, "support_z_gap": half, "support_xy_gap": round(1.5 * nozzle, 2),
                 "skirt_distance": round(10 * nozzle, 1), "ironing_spacing": round(0.25 * nozzle, 2), "elephant_foot": round(0.25 * nozzle, 2)} if nozzle > 0.65 else {}
        save(PROCESS, name, {"layer_height": half, "first_layer_height": max(half, 0.1), "adaptive_quality": round(0.2 * nozzle, 2), "adaptive_min_height": max(0.03, round(0.2 * nozzle, 2)),
                             "adaptive_max_height": round(0.7 * nozzle, 2), **large})
    return name


def _file() -> Path:
    return settings.user_config_dir() / "profiles.json"


def _load() -> dict:
    try:
        data = json.loads(_file().read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _store(data: dict) -> None:
    path = _file()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".profiles-", dir=path.parent)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=1, ensure_ascii=False)
    os.replace(tmp, path)


def clean(scope: str, values: dict) -> dict:
    """Keep the valid settings of ``scope`` only (files may be old or hand-edited)."""
    allowed, out = {k for k, q in BY_KEY.items() if q.per_object} if scope == OBJECT else set(keys(scope)), {}
    for key, value in (values or {}).items():
        if key in allowed:
            try:
                out[key] = coerce(key, value)
            except ValueError:
                pass
    return out


def names(scope: str) -> list[str]:
    user = _load().get(scope)
    return list(BUILTIN[scope]) + [n for n in (user if isinstance(user, dict) else {}) if n not in BUILTIN[scope]]


def is_builtin(scope: str, name: str) -> bool:
    return name in BUILTIN[scope]


def get(scope: str, name: str) -> dict:
    """Complete settings of a profile (defaults filled in)."""
    values = BUILTIN[scope].get(name)
    if values is None:
        user = _load().get(scope)
        values = clean(scope, user.get(name) if isinstance(user, dict) else None)
    return dict(values) if scope == OBJECT else {**defaults(scope), **values}


def save(scope: str, name: str, values: dict) -> None:
    name = name.strip()
    if not name:
        raise ValueError("a profile needs a name")
    if is_builtin(scope, name):
        raise ValueError("built-in profiles cannot be replaced: choose another name")
    data = _load()
    group = data.get(scope) if isinstance(data.get(scope), dict) else {}
    group[name] = clean(scope, values)
    data[scope] = group
    _store(data)


def delete(scope: str, name: str) -> None:
    data = _load()
    if isinstance(data.get(scope), dict) and data[scope].pop(name, None) is not None:
        _store(data)
