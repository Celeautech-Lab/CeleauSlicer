"""Features added one by one on top of the slicer, each of them easy to remove.

One feature = one module of this folder = one commit. ``tools/extras.py`` lists
them and removes them; rules in CONTRIBUTING.md.

Two kinds. What anyone expects from a slicer is always there. What only serves
some machines, some trades or some tastes has ``PLUGIN = True``: off until the
user turns it on in the Plugins page. The plugins written by other people are
not here: ``plugins.py`` adds them to the same list, through the much smaller
interface of ``celeau_plugin.py``.

A module declares ``TITLE``, ``TIP`` and ``ASKED`` (who asks for it, and
where), then only what it needs:

  ORDER            place in the list
  GROUP            one of GROUPS
  PLUGIN           True: off until the user turns it on
  suits(seen) -> text or None      with PLUGIN: why it would serve this user (seen: see suggested())
  SETTINGS         ((scope, page, group, rows), ...), rows as in slicer/schema.py
  FRENCH           its texts, in the format of ui/fr.py
  VOLUME           (kind, name): volume that gives the settings it carries to the parts it crosses
  carries(setting) -> bool     with VOLUME: the settings that such a volume can change
  ranges(config) -> [(z0, z1, {setting: value})]    settings of an object between two heights
  own(config) -> config            settings that a material or the printer puts in place of those of the process
  settled(config) -> config        settings that decide others, for a plate, a filament or an object
  rewrite(config, text) -> text    the whole G-code of a plate, once it is made
  written(path)                    a G-code file was saved, or is about to be sent; raises ValueError when it must not be used
  FILES                            a kind of file proposed when a G-code is saved
  lift(config) -> mm               height at which the objects start above the bed
  at_heights(config) -> [(z, G-code)]              before the first layer above a height
  SLOTS                            settings that hold the number of a filament of the model
  is_test(plate) -> bool           a plate whose settings are a test: the simple mode leaves it alone
  eject_risks(project, plate) -> [text]            why a part could stay on the bed, shown before a series
  prepare(mesh)                    changes what is given to the engine for one object (slicer.engine.MeshInput)
  corner(config) -> (x, y)         front left corner of the bed, in the coordinates of the G-code
  off_bed(config, points) -> bool  points, from that corner, that the printer cannot reach
  closed(config) -> [(x0, y0, x1, y1)]             the same as rectangles
  overlap(project, a, b) -> bool   (item, x, y) twice: do these parts, whose outlines without hollows cross, really touch?
  pack(project, plate) -> bool     arranges the copies that the usual way cannot place; False when they do not fit
  describe(dialog)                 lines added to the dialog that describes a printer
  problems(project, plate) -> [text]           shown before the slicing
  facts(project, plate, result) -> [text]      lines of the preview, result may be None
  window(win)      called once when the main window is ready: buttons, cards, pages

The settings table reads these modules first: they import the application inside
their functions only.

A plugin that is off builds no interface. A series that uses one of its settings
keeps it, the setting stays shown, and its warnings are still given.
"""

from __future__ import annotations

import importlib
import json
import os
import pkgutil
import tempfile
from pathlib import Path

ALL = {}
GROUPS = {"series": "Production in series", "quality": "Quality of the print", "strength": "Strength, supports and adhesion",
          "create": "Making and changing parts", "comfort": "Printers and everyday use", "user": "Installed by you"}
DEFAULT = False             # a plugin that was never turned on nor off; the tests of the plugins want them all


def _find() -> None:
    names = sorted(m.name for m in pkgutil.iter_modules(__path__))
    modules = [importlib.import_module(f"extras.{n}") for n in names if not n.startswith("_")]
    for m in sorted(modules, key=lambda m: getattr(m, "ORDER", 100)):
        ALL[m.__name__.rpartition(".")[2]] = m


def _folder() -> Path:
    import settings
    return settings.user_config_dir() / "extras"


def load(name: str) -> dict:
    """Data kept by a feature on this computer."""
    try:
        data = json.loads((_folder() / f"{name}.json").read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save(name: str, data: dict) -> None:
    folder = _folder()
    folder.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{name}-", dir=folder)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, folder / f"{name}.json")


def is_plugin(name: str) -> bool:
    return bool(getattr(ALL.get(name), "PLUGIN", False))


def on(name: str) -> bool:
    if not is_plugin(name):
        return name in ALL                      # part of the slicer
    if hasattr(ALL[name], "EXTERNAL"):
        return True                             # plugins.py only loads those that are on
    kept = load("_switches").get(name)
    return kept if isinstance(kept, bool) else getattr(ALL[name], "was_on", lambda: DEFAULT)()


def switch(name: str, value: bool) -> None:
    save("_switches", {**load("_switches"), name: bool(value)})


def active() -> list:
    return [m for name, m in ALL.items() if on(name)]


def suggested(seen: dict) -> dict[str, str]:
    """{plugin that is off: why it would serve}. ``seen``: config (of the plate), filaments (how many), links (kinds of the
    printers that are connected), camera, series (its pages are shown), used (settings that differ from their default)."""
    out = {}
    for name, m in ALL.items():
        if is_plugin(name) and not on(name):
            if setting_keys(name) & seen["used"]:
                out[name] = "The open series uses it"
            elif hasattr(m, "suits") and (why := m.suits(seen)):
                out[name] = why
    return out


def setting_keys(name: str | None = None) -> set[str]:
    """Settings brought by one feature, or by all of them."""
    return {row[0] for n, m in ALL.items() if name in (None, n) for *_place, rows in getattr(m, "SETTINGS", ()) for row in rows}


def ranges(config: dict) -> list[tuple[float, float, dict]]:
    """Part of the settings of the object: does not depend on the switches."""
    return [r for m in ALL.values() if hasattr(m, "ranges") for r in m.ranges(config)]


def own(config: dict) -> dict:
    """Before the settings of the plate and of the object, which win."""
    for m in ALL.values():
        if hasattr(m, "own"):
            config = m.own(config)
    return config


def own_keys(config: dict) -> list[str]:
    """Settings that the material of this configuration decides."""
    return [k for m in ALL.values() if hasattr(m, "own_keys") for k in m.own_keys(config)]


def settled(config: dict) -> dict:
    """Part of the settings as well: does not depend on the switches."""
    for m in ALL.values():
        if hasattr(m, "settled"):
            config = m.settled(config)
    return config


def rewrite(config: dict, text: str) -> str:
    for m in ALL.values():
        if hasattr(m, "rewrite"):
            text = m.rewrite(config, text)
    return text


def volumes(shown: bool = False) -> list[tuple[str, str]]:
    """Kinds of volumes brought by the features; ``shown``: only those of the features that are on."""
    return [m.VOLUME for m in (active() if shown else ALL.values()) if hasattr(m, "VOLUME")]


def carries(kind: str):
    """What tells the settings that a volume of this kind can change, or None for the other volumes and parts."""
    return next((m.carries for m in ALL.values() if hasattr(m, "VOLUME") and m.VOLUME[0] == kind), None)


def is_test(plate) -> bool:
    """A plate that tests the printer: its settings are not those of a part."""
    return bool(plate.bench) or any(m.is_test(plate) for m in ALL.values() if hasattr(m, "is_test"))


def slot_keys() -> list[str]:
    """Settings that hold the number of a filament of the model (0 = none)."""
    return [k for m in ALL.values() for k in getattr(m, "SLOTS", ())]


def marks() -> list[str]:
    """Plugins of other people that change the G-code, with their version."""
    return [m.MARK for m in ALL.values() if hasattr(m, "MARK")]


def at_heights(config: dict) -> list[tuple[float, str]]:
    """[(height, G-code)] before the first layer above it."""
    return [r for m in ALL.values() if hasattr(m, "at_heights") for r in m.at_heights(config)]


def lift(config: dict) -> float:
    return sum(m.lift(config) for m in ALL.values() if hasattr(m, "lift"))


def prepare(mesh) -> None:
    for m in ALL.values():
        if hasattr(m, "prepare"):
            m.prepare(mesh)


def corner(config: dict) -> tuple[float, float]:
    """The slicer counts from the front left corner of the bed, the G-code from the origin of the printer."""
    return next((m.corner(config) for m in ALL.values() if hasattr(m, "corner")), (0.0, 0.0))


def off_bed(config: dict, points) -> bool:
    return any(m.off_bed(config, points) for m in ALL.values() if hasattr(m, "off_bed"))


def pack(project, plate) -> bool:
    return any(m.pack(project, plate) for m in active() if hasattr(m, "pack"))


def overlap(project, a, b) -> bool:
    return all(m.overlap(project, a, b) for m in ALL.values() if hasattr(m, "overlap"))


def closed(config: dict) -> list[tuple[float, float, float, float]]:
    return [r for m in ALL.values() if hasattr(m, "closed") for r in m.closed(config)]


def collect(hook: str, *args) -> list[str]:
    """Texts given by the features, even by those that are off: they speak of settings in use. One that fails never stops the slicer."""
    out = []
    for m in ALL.values():
        if hasattr(m, hook):
            try:
                out += getattr(m, hook)(*args)
            except Exception as exc:  # noqa: BLE001 - named, so that it can be turned off
                out.append(f"{m.TITLE}: {exc}")
    return out


_find()
import plugins  # noqa: E402 - those of other people, once the list above is made

plugins.load_all()
