"""Profiles and settings of the application in one file, to keep, to move to another computer or to share.

The file is plain JSON. It never holds the address, the keys, the access codes or the passwords of the printers, nor the
history of the prints. What is read is cleaned like any file from somewhere else: unknown settings are dropped.
"""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import app_info
import extras
import lab
import settings
from slicer import profiles, specimens, trials
from slicer.schema import FILAMENT, PRINTER, PROCESS

SUFFIX = ".celeauprofile"
FORMAT, VERSION = "celeau-profiles", 1
BIGGEST = 20_000_000
TRANSITION, MATERIAL, PLAN, OPTIONS = "transition", "material", "experiment", "options"
# In the order to show them.
KINDS = {PRINTER: "Printers", FILAMENT: "Filaments", PROCESS: "Print profiles", profiles.OBJECT: "Object profiles", TRANSITION: "Transitions",
         MATERIAL: "Measured materials", PLAN: "Experiments", OPTIONS: "Options"}
PROFILES = (PRINTER, FILAMENT, PROCESS, profiles.OBJECT)
_BAR = ("batch", "grp", "kind", "orientation", "number", "width", "thickness", "span", "walls", "infill", "pattern", "force", "slope", "modulus", "excluded")


class ShareError(ValueError):
    """The file cannot be used."""


@dataclass
class Entry:
    kind: str
    name: str
    values: dict = field(default_factory=dict)


# ---------------------------------------------------------------- what this computer holds
def mine(kind: str) -> list[Entry]:
    if kind in PROFILES:
        return [Entry(kind, n, _light(kind, profiles.get(kind, n))) for n in profiles.names(kind) if not profiles.is_builtin(kind, n)]
    if kind == TRANSITION:
        times = settings.load_durations()
        return [Entry(kind, n, {"gcode": g, "duration_s": times.get(n)}) for n, g in settings.load_presets()[0]]
    if kind == MATERIAL:
        return [Entry(kind, m["name"], {"created": m["created"], "conditions": m["conditions"], "bars": [{k: b[k] for k in _BAR} for b in lab.bars(m["id"])]})
                for m in (lab.materials() if lab.path().exists() else [])]
    if kind == PLAN:
        return [Entry(kind, e["name"], e["data"]) for e in (lab.experiments() if lab.path().exists() else [])]
    options = settings.load_options()
    return [Entry(OPTIONS, "Costs, modes and limits", {"options": options, "features": extras.load("_switches")})]


def everything() -> list[Entry]:
    return [e for kind in KINDS for e in mine(kind)]


def profile(kind: str, name: str, values: dict) -> Entry:
    """One profile as it is now, unsaved changes included."""
    return Entry(kind, name, _light(kind, profiles.clean(kind, values)))


def _light(kind: str, values: dict) -> dict:
    """Without the settings of the features that are not used: another version may not know them."""
    from slicer.schema import BY_KEY, QUIET_KEYS
    return {k: v for k, v in values.items() if kind == profiles.OBJECT or k not in QUIET_KEYS or v != BY_KEY[k].default}


# ---------------------------------------------------------------- file
def write(path: Path, entries: list[Entry]) -> Path:
    path = Path(path)
    if path.suffix.lower() != SUFFIX:
        path = path.with_name(path.name + SUFFIX)
    data = {"format": FORMAT, "version": VERSION, "application": f"{app_info.NAME} {app_info.VERSION}",
            "items": [{"kind": e.kind, "name": e.name, "values": e.values} for e in entries]}
    fd, tmp = tempfile.mkstemp(prefix=".celeau-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=1, ensure_ascii=False)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
    return path


def read(path: Path) -> list[Entry]:
    path = Path(path)
    try:
        if path.stat().st_size > BIGGEST:
            raise ShareError(f"{path.name} is too large to be a file of profiles")
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or data.get("format") != FORMAT:
            raise ShareError(f"{path.name} does not hold profiles of {app_info.NAME}")
        if int(data["version"]) > VERSION:
            raise ShareError(f"{path.name} was made by a newer version of {app_info.NAME}")
        out = [e for item in data["items"][:5000] if (e := _safe(item)) is not None]
    except ShareError:
        raise
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError) as exc:
        raise ShareError(f"{path.name} cannot be read: {exc}") from exc
    if not out:
        raise ShareError(f"{path.name} holds nothing that can be used here")
    return out


def _safe(item) -> Entry | None:
    """A damaged item does not take the others with it."""
    try:
        return _entry(item)
    except (ValueError, KeyError, TypeError, AttributeError, OverflowError):
        return None


def _entry(item: dict) -> Entry | None:
    kind, name, v = item.get("kind"), " ".join(str(item.get("name", "")).split())[:120], item.get("values")
    if kind not in KINDS or not name or not isinstance(v, dict):
        return None
    if kind in PROFILES:
        v = profiles.clean(kind, v)
        return Entry(kind, name, v) if v else None
    if kind == TRANSITION:
        time = v.get("duration_s")
        good = isinstance(time, (int, float)) and not isinstance(time, bool) and 0 < time < 1e6
        return Entry(kind, name, {"gcode": str(v.get("gcode", ""))[:100_000], "duration_s": float(time) if good else None})
    if kind == MATERIAL:
        bars = [row for b in v.get("bars", [])[:5000] if (row := _bar(b)) is not None]
        known = {k: a for k, a in dict(v.get("conditions") or {}).items() if k in lab.CONDITIONS + lab.MORE and isinstance(a, (int, float, str, bool))}
        return Entry(kind, name, {"created": str(v.get("created") or "")[:40], "conditions": known, "bars": bars})
    if kind == PLAN:
        return Entry(kind, name, trials.read(name, v).to_dict())
    options, raw = {}, v.get("options") if isinstance(v.get("options"), dict) else {}
    for k, a in raw.items():
        if k in settings.BOOL_OPTIONS and isinstance(a, bool) or k in settings.NUMBER_OPTIONS and (a is None or isinstance(a, (int, float)) and not isinstance(a, bool) and 0 < a < 1e9):
            options[k] = a
    if isinstance(raw.get("limits"), dict):
        options["limits"] = {k: raw["limits"].get(k) if isinstance(raw["limits"].get(k), (int, float)) else None for k in settings.LIMIT_KEYS}
    features = v.get("features") if isinstance(v.get("features"), dict) else {}
    return Entry(kind, name, {"options": options, "features": {k: a for k, a in features.items() if k in extras.ALL and isinstance(a, bool)}})


def _bar(b: dict) -> dict | None:
    """One test bar, None when it is not one of those that the lab knows."""
    group = specimens.BY_KEY.get(b.get("grp"))
    if group is None:
        return None
    row = {k: a if isinstance(a := b.get(k), (int, float)) and not isinstance(a, bool) and 0 <= a < 1e9 else None for k in _BAR}
    if not (row["width"] and row["thickness"] and row["walls"] is not None and row["infill"] is not None and row["number"] is not None):
        return None
    row.update(grp=group.key, kind=group.kind, orientation=group.orientation, pattern=str(b.get("pattern"))[:40], batch=int(row["batch"] or 1),
               number=int(row["number"]), walls=int(row["walls"]), excluded=int(bool(b.get("excluded"))))
    return row


# ---------------------------------------------------------------- import
def state(e: Entry) -> str:
    """"new", "same" (nothing to do) or "other": something else has this name here."""
    if e.kind in PROFILES:
        if e.name not in profiles.names(e.kind):
            return "new"
        return "same" if profiles.get(e.kind, e.name) == ({**profiles.defaults(e.kind), **e.values} if e.kind != profiles.OBJECT else e.values) else "other"
    here = next((m for m in mine(e.kind) if m.name == e.name or e.kind == OPTIONS), None)
    if here is None:
        return "new"
    if e.kind == TRANSITION and here.values["gcode"] == e.values["gcode"]:
        return "same"
    if e.kind == TRANSITION and here.values["gcode"] == settings.default_transition():
        return "new"                                     # the one that comes with the application, never changed
    return "same" if json.dumps(here.values, sort_keys=True, default=str) == json.dumps(e.values, sort_keys=True, default=str) else "other"


def _free(name: str, taken) -> str:
    n = 2
    while f"{name} ({n})" in taken:
        n += 1
    return f"{name} ({n})"


def install(entries: list[Entry], replace: bool = False) -> list[tuple[str, str]]:
    """Adds these entries. The same name with another content: a second one is made, unless ``replace``. Returns (kind, name) of
    what was written."""
    done = []
    for e in entries:
        what = state(e)
        if what == "same":
            continue
        name = e.name
        if e.kind in PROFILES:
            if what == "other" and (not replace or profiles.is_builtin(e.kind, name)):
                name = _free(name, profiles.names(e.kind))
            profiles.save(e.kind, name, e.values)
        elif e.kind == TRANSITION:
            presets, active = settings.load_presets()
            if what == "other" and not replace:
                name = _free(name, [n for n, _ in presets])
            presets = [(n, g) for n, g in presets if n != name] + [(name, e.values["gcode"])]
            settings.save_presets(presets, active if active in [n for n, _ in presets] else name, {name: e.values["duration_s"]})
        elif e.kind == MATERIAL:
            if what == "other":
                if replace:
                    lab.delete_material(next(m["id"] for m in lab.materials() if m["name"] == name))
                else:
                    name = _free(name, [m["name"] for m in lab.materials()])
            lab.restore_material(name, e.values["created"], e.values["conditions"], e.values["bars"])
        elif e.kind == PLAN:
            if what == "other":
                if replace:
                    lab.delete_experiment(next(m["id"] for m in lab.experiments() if m["name"] == name))
                else:
                    name = _free(name, [m["name"] for m in lab.experiments()])
            lab.save_experiment(name, e.values)
        else:
            settings.save_options(**e.values["options"])
            extras.save("_switches", {**extras.load("_switches"), **e.values["features"]})
        done.append((e.kind, name))
    return done
