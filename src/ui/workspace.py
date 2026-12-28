"""State shared by the pages: the open series, the selection, undo, slicing."""

from __future__ import annotations

import copy
import itertools
import re
import uuid
from dataclasses import replace
from pathlib import Path

import numpy as np
from PySide6.QtCore import QObject, QThread, Signal

import gcode_meta
import plugins
import settings
from slicer import engine, job, mesh_io, multi, profiles, schema, solids, split
from slicer.project import COLORS, KINDS, SCOPES, SUFFIX, Item, Plate, Project
from ui.i18n import tr

HISTORY = 60


class _SliceThread(QThread):
    progress = Signal(float)
    done = Signal(object, object, str)       # plate copy, SliceResult or None, error ("" = cancelled)

    def __init__(self, project: Project, plate: Plate, parent=None):
        super().__init__(parent)
        # Works on a frozen copy: the interface stays usable meanwhile.
        self.snapshot = project.snapshot()
        self.plate = copy.deepcopy(plate)
        self.stop = False

    def run(self) -> None:
        last = [0.0]

        def tick(f):
            if f - last[0] >= 0.01:
                last[0] = f
                self.progress.emit(f)
            return self.stop
        try:
            self.done.emit(self.plate, job.slice_plate(self.snapshot, self.plate, tick), "")
        except engine.Cancelled:
            self.done.emit(self.plate, None, "")
        except Exception as exc:  # noqa: BLE001 - shown to the user as is.
            self.done.emit(self.plate, None, str(exc) or type(exc).__name__)


class Workspace(QObject):
    changed = Signal()                       # models, plates or settings
    selection_changed = Signal()
    plate_changed = Signal()                 # another plate is current
    sliced = Signal(str)                     # plate id
    slicing = Signal(bool)
    progress = Signal(float)
    queue_done = Signal(bool)                # every requested plate is up to date
    file_changed = Signal()
    message = Signal(str)
    failed = Signal(str, str)
    opened = Signal()                        # another series is loaded
    too_large = Signal(str)                  # id of an object just added that the bed cannot take

    def __init__(self, parent=None):
        super().__init__(parent)
        self.results: dict[str, tuple] = {}  # plate id -> (key, SliceResult)
        self._thread: _SliceThread | None = None
        self._queue: list[str] = []
        self._queue_ok = True
        self.current_transition = None       # set by the window: () -> transition dict
        self.new()

    # ------------------------------------------------------------ project
    def new(self) -> None:
        self.cancel()
        project = Project()
        project.plates[0].name = f"{tr('Plate')} 1"
        for scope in SCOPES:
            wanted = settings.load_last_presets().get(scope)
            names = profiles.names(scope)
            if wanted in names:
                name = wanted
            else:                               # a printer is never guessed among several
                name = names[0] if names and (scope != "printer" or len(names) == 1) else ""
            project.presets[scope], project.config[scope] = name, profiles.get(scope, name)
        if self.current_transition is not None:
            project.transition = self.current_transition()
        self._open(project, None)

    def _open(self, project: Project, path: Path | None) -> None:
        self.project, self.path = project, path
        self.current, self.selection = 0, set()       # selection: {(item id, copy index)}
        self.slot = 0                                 # filament whose settings are being edited
        self.results.clear()
        self.opened.emit()
        self._history, self._future = [self._state()], []
        self._saved = self._history[0][0]
        self.file_changed.emit()
        self.plate_changed.emit()
        self.changed.emit()
        self.selection_changed.emit()

    def open(self, path: Path) -> None:
        project = Project.load(path)
        self.cancel()
        self._open(project, Path(path))

    def save(self, path: Path) -> None:
        path = Path(path)
        if path.suffix.lower() != SUFFIX:
            path = path.with_name(path.name + SUFFIX)
        lacks, self.project.lacks = self.project.lacks, [r for r in self.project.lacks if not plugins.without(r[0])]
        try:                                     # the user was told that saving does without them
            self.project.save(path)
        except BaseException:
            self.project.lacks = lacks
            raise
        self.path = path
        self._saved = self._state()[0]
        self.file_changed.emit()
        if self.project.lacks != lacks:
            self.changed.emit()

    def is_dirty(self) -> bool:
        return self._state()[0] != self._saved

    @property
    def title(self) -> str:
        return self.path.stem if self.path else "Untitled series"

    def set_transition(self, value: dict) -> None:
        if value != self.project.transition:
            self.project.transition = value
            self.file_changed.emit()

    def set_series(self, order: list[str], counts: dict[str, int], cycles: int, pause_every: int = 0) -> None:
        """Order, quantities and cycles edited on the series page."""
        p, here = self.project, self.plate.id
        rank = {k: n for n, k in enumerate(order)}
        plates = sorted(p.plates, key=lambda q: rank.get(q.id, len(rank)))
        same = [q.id for q in plates] == [q.id for q in p.plates]
        if same and cycles == p.cycles and pause_every == p.pause_every and all(q.count == counts.get(q.id, q.count) for q in plates):
            return
        p.plates, p.cycles, p.pause_every = plates, cycles, pause_every
        for q in plates:
            q.count = counts.get(q.id, q.count)
        self.current = next(n for n, q in enumerate(plates) if q.id == here)
        self.commit()

    # ------------------------------------------------------------ history
    def _state(self):
        p = self.project
        light = []
        for plate in p.plates:
            c = copy.copy(plate)
            c.items, c.overrides, c.pauses, c.stops, c.steps = copy.deepcopy(plate.items), dict(plate.overrides), dict(plate.pauses), copy.deepcopy(plate.stops), copy.deepcopy(plate.steps)
            light.append(c)
        key = repr([(q.id, q.name, q.count, q.overrides, q.pauses, q.stops, q.steps, q.items, q.tower) for q in light]) + repr(
            (p.config, p.presets, p.cycles, p.pause_every, p.transition, p.color, p.extra, p.flush))
        return key, light, copy.deepcopy(p.config), dict(p.presets), (p.cycles, p.pause_every), copy.deepcopy((p.color, p.extra, p.flush))

    def commit(self) -> None:
        """Call after every change of the project."""
        state = self._state()
        if state[0] != self._history[-1][0]:
            self._history.append(state)
            del self._history[:-HISTORY]
            self._future.clear()
        ids = {(i.id, k) for i in self.plate.items for k in range(len(i.copies))}
        if not self.selection <= ids:
            self.selection &= ids
            self.selection_changed.emit()
        self.changed.emit()
        self.file_changed.emit()

    def amend(self) -> None:
        """Like commit, as a part of the last change: undoing goes over both at once."""
        self._history[-1] = self._state()
        self.changed.emit()
        self.file_changed.emit()

    def _restore(self, state) -> None:
        old = {p.id: p for p in self.project.plates}
        _key, plates, config, presets, cycles, filaments = state
        self.project.color, self.project.extra, self.project.flush = copy.deepcopy(filaments)
        self.slot = min(self.slot, len(self.project.extra))
        self.project.plates = copy.deepcopy(plates)
        for p in self.project.plates:                 # a newer G-code may still be valid
            if p.id in old and not p.external:
                p.gcode, p.sliced_key = old[p.id].gcode, old[p.id].sliced_key
        self.project.config, self.project.presets = copy.deepcopy(config), dict(presets)
        self.project.cycles, self.project.pause_every = cycles
        self.current = min(self.current, len(self.project.plates) - 1)
        self.selection &= {(i.id, k) for i in self.plate.items for k in range(len(i.copies))}
        self.plate_changed.emit()
        self.changed.emit()
        self.selection_changed.emit()
        self.file_changed.emit()

    def undo(self) -> None:
        if len(self._history) > 1:
            self._future.append(self._history.pop())
            self._restore(self._history[-1])

    def redo(self) -> None:
        if self._future:
            self._history.append(self._future.pop())
            self._restore(self._history[-1])

    @property
    def can_undo(self) -> bool:
        return len(self._history) > 1

    @property
    def can_redo(self) -> bool:
        return bool(self._future)

    # ------------------------------------------------------------ plates
    @property
    def plate(self) -> Plate:
        return self.project.plates[self.current]

    def set_current(self, index: int) -> None:
        if 0 <= index < len(self.project.plates) and index != self.current:
            self.current, self.selection = index, set()
            self.plate_changed.emit()
            self.selection_changed.emit()

    def _free_name(self, stem: str) -> str:
        used = {p.name.lower() for p in self.project.plates}
        if stem.lower() not in used:
            return stem
        if numbered := re.fullmatch(r"(plate|plateau) (\d+)", stem, re.I):          # “Plate 1” gives “Plate 2”, not “Plate 1 2”
            return next(name for n in itertools.count(int(numbered[2]) + 1) if (name := f"{numbered[1]} {n}").lower() not in used)
        n = 2
        while f"{stem} {n}".lower() in used:
            n += 1
        return f"{stem} {n}"

    def add_plate(self, name: str | None = None) -> Plate:
        if name is None:
            n = len(self.project.plates) + 1
            word = tr("Plate")
            while f"{word} {n}".lower() in {p.name.lower() for p in self.project.plates}:
                n += 1
            name = f"{word} {n}"
        plate = Plate(self._free_name(name))
        self.project.plates.append(plate)
        self.current, self.selection = len(self.project.plates) - 1, set()
        self.commit()
        self.plate_changed.emit()
        self.selection_changed.emit()
        return plate

    def add_plates(self, new: list[Plate]) -> None:
        """Adds ready-made plates; an empty series is replaced by them."""
        plates = self.project.plates
        if len(plates) == 1 and not plates[0].items and not plates[0].external:
            plates.clear()
        self.current, self.selection = len(plates), set()
        for plate in new:
            name, plate.name = plate.name, ""
            plate.name = self._free_name(name)
            plates.append(plate)
        self.commit()
        self.plate_changed.emit()
        self.selection_changed.emit()

    def duplicate_plate(self) -> None:
        src = self.plate
        plate = copy.deepcopy(src)
        fresh = Plate(self._free_name(src.name))
        plate.id, plate.name, plate.sliced_key = fresh.id, fresh.name, None
        if not plate.external:
            plate.gcode = None
        for i in plate.items:
            i.id = Item("", "").id
        self.project.plates.insert(self.current + 1, plate)
        self.current, self.selection = self.current + 1, set()
        self.commit()
        self.plate_changed.emit()
        self.selection_changed.emit()

    def remove_plate(self) -> None:
        self.project.plates.pop(self.current)
        if not self.project.plates:
            self.project.plates.append(Plate(f"{tr('Plate')} 1"))
        self.current, self.selection = min(self.current, len(self.project.plates) - 1), set()
        self.commit()
        self.plate_changed.emit()
        self.selection_changed.emit()

    def rename_plate(self, name: str) -> None:
        name = " ".join(name.split())
        if name and name != self.plate.name:
            old, self.plate.name = self.plate.name, ""
            self.plate.name = self._free_name(name) if name.lower() != old.lower() else name
            self.commit()

    # ------------------------------------------------------------ models
    def add_models(self, paths: list[Path], ask=None) -> list[str]:
        """Imports the files on the current plate; returns the error messages.

        ``ask(path, models)`` may answer with other models (a STEP assembly made one part), and
        ``ask(path, model)`` for one model with colors says whether they become filaments."""
        errors, added = [], []
        if self.plate.external:
            self.add_plate()
        for path in paths:
            try:
                parts = mesh_io.read(path)
            except mesh_io.ModelError as exc:
                errors.append(str(exc))
                continue
            if ask is not None and len(parts) > 1:
                parts = ask(path, parts)
            for m in parts:
                p = m.triangles.reshape(-1, 3)
                item = Item(m.name, self.project.add_mesh(m.triangles), origin=[round(float(v), 4) for v in (p.min(0) + p.max(0)) / 2])
                item.bodies = [[n, c, 0] for n, c in m.bodies]
                if ask is not None and len(m.palette) > 1 and ask(path, m):
                    self._use_colors(item, m)
                self.plate.items.append(item)
                added.append(item)
        if added:
            first = len(self.plate.items) == len(added)
            if first and self.plate.name.lower().startswith(("plate ", "plateau ")) and len(added) == 1:
                own, self.plate.name = self.plate.name, ""
                self.plate.name = self._free_name(added[0].name) or own
            limits = split.room(self.project.plate_config(self.plate), 0.0)
            large = [i for i in added if not split.fits(self.project.size(i), limits)]
            if not self.project.arrange(self.plate) and not large:
                self.message.emit("Some objects do not fit on the bed")
            self.selection = {(i.id, 0) for i in added}
            self.commit()
            self.selection_changed.emit()
            for i in large:
                self.too_large.emit(i.id)
        return errors

    # ------------------------------------------------------------ filaments
    def _use_colors(self, item: Item, m) -> None:
        """Gives a filament to every color of an imported model."""
        slots = []
        for k, (_name, color) in enumerate(m.palette):
            have = self.project.filaments
            color = color or COLORS[k % len(COLORS)]
            far = [float(np.abs(multi.rgb(f["color"]) - multi.rgb(color)).max()) for f in have]
            best = int(np.argmin(far))
            if far[best] > 0.02 and len(have) < schema.MAX_FILAMENTS:
                if k == 0 and len(have) == 1 and not any(i.kind == "part" for p in self.project.plates for i in p.items):
                    self.project.color = color          # an empty series takes the first color as its own
                else:
                    self.project.extra.append({"preset": self.project.presets["filament"], "config": dict(self.project.config["filament"]), "color": color})
                    best = len(self.project.extra)
            slots.append(best)
        which = np.array(slots + [0])[m.colors]
        if m.bodies:                                    # a body of a single color takes its filament
            at, left = 0, np.zeros(len(which), bool)
            for b in item.bodies:
                own = which[at:at + b[1]]
                b[2] = int(np.bincount(own).argmax())
                left[at:at + b[1]] = own != b[2]
                at += b[1]
        else:
            item.slot = int(np.bincount(which).argmax())
            left = which != item.slot
        if left.any():
            item.faces = np.where(left, which + 1, 0).astype(np.uint8).tobytes()

    def add_filament(self, preset: str | None = None, color: str | None = None) -> bool:
        p = self.project
        if len(p.filaments) >= schema.MAX_FILAMENTS:
            return False
        name = preset or p.presets["filament"]
        config = profiles.get("filament", name) if name in profiles.names("filament") else dict(p.config["filament"])
        if color is None:
            taken = [multi.rgb(f["color"]) for f in p.filaments]
            color = max(COLORS, key=lambda c: min(float(np.linalg.norm(multi.rgb(c) - t)) for t in taken) - 0.001 * COLORS.index(c))
        p.extra.append({"preset": name, "config": config, "color": color})
        self.commit()
        return True

    def remove_filament(self, slot: int) -> None:
        if len(self.project.filaments) > 1:
            self.project.remove_filament(slot)
            self.slot = 0
            self.commit()

    def set_filament(self, slot: int, preset: str) -> None:
        if slot == 0:
            self.set_preset("filament", preset)
            return
        self.project.extra[slot - 1].update(preset=preset, config=profiles.get("filament", preset))
        self.commit()

    def set_color(self, slot: int, color: str) -> None:
        if slot == 0:
            self.project.color = color
        else:
            self.project.extra[slot - 1]["color"] = color
        self.commit()

    def set_flush(self, a: int, b: int, volume: float | None) -> None:
        """Purge volume between two filaments; None = estimated again."""
        if volume is None:
            self.project.flush.pop(f"{a}-{b}", None)
        else:
            self.project.flush[f"{a}-{b}"] = min(max(float(volume), 0.0), 2000.0)
        self.commit()

    def set_slot(self, slot: int) -> None:
        for item in self.selected_items():
            item.slot = slot
            item.bodies = [[n, c, slot] for n, c, _s in item.bodies]
        self.commit()

    def set_body_slot(self, item: Item, index: int, slot: int) -> None:
        item.bodies[index][2] = slot
        self.commit()

    def assemble(self, from_file: bool) -> None:
        items = [i for i in self.selected_items() if i.kind == "part"]
        if len(items) > 1:
            out = self.project.assemble(self.plate, items, from_file)
            self.selection = {(out.id, 0)}
            self.commit()
            self.selection_changed.emit()

    def split(self) -> None:
        items = [i for i in self.selected_items() if len(i.bodies) > 1]
        self.selection = {(n.id, 0) for i in items for n in self.project.split(self.plate, i)}
        self.commit()
        self.selection_changed.emit()

    def set_band(self, item: Item, z0: float, z1: float, slot: int) -> None:
        """Colors a height band; the older ones give way."""
        z0, z1 = round(min(z0, z1), 3), round(max(z0, z1), 3)
        out = []
        for a, b, s in item.bands:
            out += [[a, min(b, z0), s]] if a < z0 else []
            out += [[max(a, z1), b, s]] if b > z1 else []
        item.bands = sorted(out + [[z0, z1, slot]])
        self.commit()

    def clear_colors(self) -> None:
        for item in self.selected_items():
            self.project.clear_colors(item)
        self.commit()

    def move_tower(self, dx: float, dy: float) -> None:
        spot = multi.tower_spot(self.project, self.plate)
        if spot is not None:
            self.plate.tower = [round(spot[0] + dx, 2), round(spot[1] + dy, 2)]
            self.commit()

    def auto_tower(self) -> None:
        self.plate.tower = None
        self.commit()

    def add_gcode(self, name: str, text: str, count: int = 0) -> Plate:
        plate = Plate(self._free_name(name), external=True, gcode=text, count=count)
        plates = self.project.plates
        if len(plates) == 1 and not plates[0].items and not plates[0].external:
            plates.clear()
        plates.append(plate)
        self.current, self.selection = len(plates) - 1, set()
        return plate

    def item(self, item_id: str) -> Item | None:
        return next((i for i in self.plate.items if i.id == item_id), None)

    def selected_items(self) -> list[Item]:
        ids = {i for i, _ in self.selection}
        return [i for i in self.plate.items if i.id in ids]

    def select(self, selection) -> None:
        selection = set(selection)
        if selection != self.selection:
            self.selection = selection
            self.selection_changed.emit()

    def delete_selection(self) -> None:
        if not self.selection:
            return
        gone = self.selection | {(v.id, m) for v, m, part, k, _x, _y in self.project.attachments(self.plate) if (part.id, k) in self.selection}
        for item in list(self.plate.items):            # with the texts and volumes of the parts that leave
            item.copies = [c for k, c in enumerate(item.copies) if (item.id, k) not in gone]
            if not item.copies:
                self.plate.items.remove(item)
        self.selection = set()
        self.commit()
        self.selection_changed.emit()

    def set_copies(self, item: Item, count: int) -> None:
        n = len(item.copies)
        if count < 1 or count == n:
            return
        attached = self.project.attachments(self.plate)
        if count < n:
            self._drop([(v, m) for v, m, part, k, _x, _y in attached if part is item and k >= count])
            del item.copies[count:]
        else:                                           # an engraved text, a blocker… comes with each new copy
            last = [(v, m, x, y) for v, m, part, k, x, y in attached if part is item and k == n - 1]
            for k in range(n, count):
                item.copies.append(list(item.copies[n - 1]))
                for v, m, x, y in last:
                    v.copies.append(list(v.copies[m]))
                    attached.append((v, len(v.copies) - 1, item, k, x, y))
            if not self.project.arrange(self.plate, attached=attached):
                self.message.emit("Some copies do not fit on the bed")
        self.commit()

    def _drop(self, volumes: list[tuple[Item, int]]) -> None:
        """Removes copies of volumes, and the volumes that have none left."""
        for v, m in sorted(volumes, key=lambda t: -t[1]):
            del v.copies[m]
        self.plate.items = [i for i in self.plate.items if i.copies]

    def add_volume(self, shape: str, kind: str) -> Item:
        """Adds a cube, cylinder or sphere that acts on the selected part (or the first one)."""
        target = next((i for i in self.selected_items() if i.kind == "part"), None) or next(
            (i for i in self.plate.items if i.kind == "part"), None)
        size = float(min(self.project.size(target)) * 0.6) if target else 10.0
        at = list(target.copies[0]) if target else [self.project.config["printer"]["bed_x"] / 2, self.project.config["printer"]["bed_y"] / 2]
        title = dict(KINDS)[kind]
        item = Item(title, self.project.add_mesh(solids.primitive(shape)), copies=[at], kind=kind,
                    scale=[round(max(size, 1.0), 2)] * 3)
        if kind == "infill":
            item.overrides["infill_density"] = 50.0
        self.plate.items.append(item)
        self.selection = {(item.id, 0)}
        self.commit()
        self.selection_changed.emit()
        return item

    def set_kind(self, kind: str) -> None:
        for item in self.selected_items():
            item.kind = kind
            if kind == "part":
                item.z = 0.0
        self.commit()

    def cut(self, item: Item, z: float) -> bool:
        """Replaces an object by its two halves, both lying on the bed."""
        height = float(self.project.size(item)[2])
        if not 0.05 <= z <= height - 0.05:
            return False
        halves, whole, at, cuts = [], self.project.geometry(item), 0, []
        for name, count, slot in item.bodies or [[item.name, len(whole), item.slot]]:    # every body is closed on its own
            cuts.append((name, slot, engine.cut(whole[at:at + count], z)))
            at += count
        for k, name in enumerate(("lower", "upper")):
            left = [(n, s, c[k]) for n, s, c in cuts if len(c[k]) >= 4]
            if left:
                halves.append(Item(f"{item.name} {tr(name)}", self.project.add_mesh(np.concatenate([t for _n, _s, t in left])), copies=copy.deepcopy(item.copies),
                                   overrides=dict(item.overrides), slot=left[0][1], bodies=[[n, len(t), s] for n, s, t in left] if len(left) > 1 else []))
        self.replace_by(item, halves)
        return True

    def replace_by(self, item: Item, pieces: list[Item]) -> None:
        """Puts what an object was cut into in its place."""
        index = self.plate.items.index(item)
        if item.faces or item.colors or item.bands or item.paint:
            self.message.emit("The paint of the object is not kept by the cut")
        self.plate.items[index:index + 1] = pieces
        self.selection = {(i.id, 0) for i in pieces}
        if not self.project.arrange(self.plate):
            self.message.emit("Some objects do not fit on the bed")
        self.commit()
        self.selection_changed.emit()

    def spread(self, item: Item, pieces: list[Item], small: tuple = ()) -> int:
        """Replaces an object by its pieces, on as many plates as they need. Returns how many plates hold them.

        ``small``: pieces kept together, such as pins: with the others when one plate takes them all, else on their own."""
        first = self.plate
        first.items.remove(item)
        alone = not first.items
        plates = self._deal(first, pieces, small)
        for plate in plates[0 if alone else 1:]:       # says what it holds: “Lid 3/8”
            names, plate.name = [i.name for i in plate.items], ""
            plate.name = self._free_name(names[0] if len(names) == 1 else tr(f"{names[0]} and {len(names) - 1} more")) if names else self._free_name(tr("Plate"))
        self.selection = set()
        self.commit()
        self.plate_changed.emit()
        self.selection_changed.emit()
        return len(plates)

    def _deal(self, first: Plate, pieces: list[Item], small: tuple = ()) -> list[Plate]:
        """Puts the pieces on a plate, then on new ones after it. The first plate keeps what it holds."""
        plates, at = [first], self.project.plates.index(first)
        cfg = self.project.plate_config(first)
        room = cfg["bed_x"] * cfg["bed_y"]

        def area(i: Item) -> float:
            return float(np.prod(self.project.size(i)[:2]))

        def put(plate: Plate, piece: Item, most: int, all_: bool = False) -> int:
            """As many copies as the plate takes, up to ``most``; or all of them, or none."""
            asked = most
            free = room - sum(area(i) * len(i.copies) for i in plate.items if i.kind == "part")
            most, before = min(most, int(free / max(area(piece), 1e-6))), [(i, [list(c) for c in i.copies]) for i in plate.items]
            new = copy.deepcopy(piece)
            if plate is not first:                     # an identity for each object
                new.id = uuid.uuid4().hex[:len(piece.id)]
            low, high, trial = 0, most, most
            while low < high and (not all_ or trial == asked):
                new.copies = [list(piece.copies[k % len(piece.copies)]) for k in range(trial)]
                plate.items.append(new)
                if self.project.arrange(plate):
                    low = trial
                else:
                    high = trial - 1
                plate.items.remove(new)
                trial = (low + high + 1) // 2
            for i, copies in before:
                i.copies[:] = copies
            if low:
                new.copies = [list(piece.copies[k % len(piece.copies)]) for k in range(low)]
                plate.items.append(new)
                self.project.arrange(plate)
            return low
        for piece in sorted(pieces, key=lambda i: (any(i is s for s in small), -area(i))):
            left, together = len(piece.copies), any(piece is s for s in small)
            for plate in plates:
                if left:
                    left -= put(plate, piece, left, together)
            while left:
                plate = Plate(self._free_name(first.name), overrides=dict(first.overrides), count=first.count)
                self.project.plates.insert(at + len(plates), plate)
                plates.append(plate)
                done = put(plate, piece, left)
                if not done:                           # larger than the bed: alone, the warning says it
                    lone = copy.deepcopy(piece)
                    lone.id, lone.copies = uuid.uuid4().hex[:len(piece.id)], lone.copies[:1]
                    plate.items.append(lone)
                    self.project.arrange(plate)
                    done = 1
                left -= done
        return plates

    def set_pause(self, layer: int, text: str | None) -> None:
        """Custom G-code before a layer (1-based); None removes it."""
        if text is None:
            self.plate.pauses.pop(layer, None)
        else:
            self.plate.pauses[layer] = text
        self.commit()

    def set_stop(self, at: list, text: str | None) -> None:
        """Custom G-code after a move of a layer, ``at`` = [layer, rank of the move, x, y]; None removes it."""
        self.plate.stops = sorted([s for s in self.plate.stops if s[:2] != at[:2]] + ([[*at, text]] if text else []), key=lambda s: s[:2])
        self.commit()

    def arrange(self) -> None:
        if not self.project.arrange(self.plate) and not self._overflow():
            self.message.emit("Some objects do not fit on the bed")
        self.commit()

    def _overflow(self) -> bool:
        """What the plate cannot take goes on new plates after it. False when an object is larger than the bed."""
        plate, limits = self.plate, split.room(self.project.plate_config(self.plate), 0.0)
        if any(i.kind != "part" for i in plate.items) or plate.tower is not None or not all(split.fits(self.project.size(i), limits) for i in plate.items):
            return False
        items, plate.items = plate.items, []
        plates = self._deal(plate, items)
        self.selection = set()
        self.message.emit(f"The plate is full: {len(plates) - 1} more plate(s) made")
        self.plate_changed.emit()
        self.selection_changed.emit()
        return True

    # ------------------------------------------------------------ settings
    def set_preset(self, scope: str, name: str) -> None:
        self.project.presets[scope], self.project.config[scope] = name, profiles.get(scope, name)
        settings.save_last_presets(self.project.presets)
        self.commit()

    def modified(self, scope: str) -> list[str]:
        """Settings that differ from the selected profile."""
        name, config = self.preset_of(scope), self.config_of(scope)
        if name not in profiles.names(scope):
            return list(config)
        base = profiles.get(scope, name)
        return [k for k, v in config.items() if base[k] != v]

    def config_of(self, scope: str) -> dict:
        """Settings edited at the level of the series: the filament is the chosen one."""
        return self.project.filaments[self.slot]["config"] if scope == schema.FILAMENT else self.project.config[scope]

    def preset_of(self, scope: str) -> str:
        return self.project.filaments[self.slot]["preset"] if scope == schema.FILAMENT else self.project.presets[scope]

    def target(self, level: str) -> list[dict]:
        """Dictionaries edited at a level: series, plate or object."""
        if level == "plate":
            return [self.plate.overrides]
        if level == "object":
            return [i.overrides for i in self.selected_items()]
        return []

    def value(self, level: str, key: str):
        """(value, overridden here) as seen at a level."""
        scope = schema.BY_KEY[key].scope
        config = self.config_of(scope) if level == "series" else self.project.config[scope]
        items = self.selected_items() if level == "object" else []
        if items and scope == schema.FILAMENT:
            config = self.project.filaments[min(items[0].slot, len(self.project.extra))]["config"]
        value, own = config[key], False
        if level in ("plate", "object") and key in self.plate.overrides:
            value, own = self.plate.overrides[key], level == "plate"
        if level == "object":
            if items and key in items[0].overrides:
                value, own = items[0].overrides[key], True
        return value, own

    def set_value(self, level: str, key: str, value) -> None:
        value = schema.coerce(key, value)
        if level == "series":
            self.config_of(schema.BY_KEY[key].scope)[key] = value
        else:
            for d in self.target(level):
                d[key] = value
        self.commit()

    def reset_value(self, level: str, key: str) -> None:
        scope = schema.BY_KEY[key].scope
        if level == "series":
            name = self.preset_of(scope)
            base = profiles.get(scope, name) if name in profiles.names(scope) else schema.defaults(scope)
            self.config_of(scope)[key] = base[key]
        else:
            for d in self.target(level):
                d.pop(key, None)
        self.commit()

    # ------------------------------------------------------------ settings as a whole
    def own_settings(self, level: str) -> dict | None:
        """Of the plate, or of the first selected object; None without one."""
        if level == "plate":
            return self.project.own_settings(self.plate)
        items = self.selected_items()
        return self.project.own_settings(self.plate, items[0]) if items else None

    def give_settings(self, level: str, values: dict) -> bool:
        targets = [None] if level == "plate" else self.selected_items()
        for item in targets:
            self.project.give_settings(values, self.plate, item)
        if targets:
            self.commit()
        return bool(targets)

    def spread_settings(self, level: str, everywhere: bool) -> int | None:
        """Gives the settings of this object or plate to the others. Returns how many, None without a selected object."""
        values, n = self.own_settings(level), 0
        if values is None:
            return None
        source = self.selected_items()[0] if level == "object" else None
        for plate in self.project.plates if everywhere else [self.plate]:
            if plate.external:
                continue
            if level == "plate":
                if plate is not self.plate:
                    self.project.give_settings(values, plate)
                    n += 1
                continue
            for item in plate.items:
                if item is not source and item.kind == source.kind:
                    self.project.give_settings(values, plate, item)
                    n += 1
        if n:
            self.commit()
        return n

    def promote_plate(self) -> None:
        """The settings of this plate become those of the series; the other plates keep their own."""
        for k, v in self.plate.overrides.items():
            self.project.config[schema.BY_KEY[k].scope][k] = v
        self.plate.overrides = {}
        self.commit()

    @property
    def has_printer(self) -> bool:
        return bool(self.project.presets["printer"])

    # ------------------------------------------------------------ slicing
    @property
    def busy(self) -> bool:
        return self._thread is not None

    def outdated(self) -> list[Plate]:
        return [p for p in self.project.plates if (p.items or p.external) and not self.project.is_current(p)]

    def slice(self, plates: list[Plate]) -> None:
        if self.busy:
            return
        self._queue, self._queue_ok = [p.id for p in plates], True
        self._next()

    def _next(self) -> None:
        by_id = {p.id: p for p in self.project.plates}
        while self._queue and self._queue[0] not in by_id:
            self._queue.pop(0)
        if not self._queue:
            self.slicing.emit(False)
            self.queue_done.emit(self._queue_ok)
            return
        plate = by_id[self._queue.pop(0)]
        self._thread = _SliceThread(self.project, plate, self)
        self._thread.progress.connect(self.progress)
        self._thread.done.connect(self._finished)
        self.slicing.emit(True)
        self._thread.start()

    def _finished(self, done: Plate, result, error: str) -> None:
        thread, self._thread = self._thread, None
        if thread is not None:
            thread.wait()
            thread.deleteLater()
        plate = next((p for p in self.project.plates if p.id == done.id), None)
        if result is not None and plate is not None:
            plate.gcode, plate.sliced_key = done.gcode, done.sliced_key
            self.results[plate.id] = (plate.sliced_key, result)
            self.sliced.emit(plate.id)
            if result.damaged:
                self.message.emit(f"{', '.join(result.damaged)}: damaged mesh, repaired while slicing. Check the preview.")
            elif result.no_skirt and not result.tower:
                self.message.emit("No room for the skirt around the objects: nothing primes the nozzle before the part")
        else:
            self._queue, self._queue_ok = [], False
            if error:
                self.failed.emit(f"{done.name} was not sliced", error)
        self._next()

    def cancel(self) -> None:
        self._queue = []
        if self._thread is not None:
            self._thread.stop = True
            try:
                self._thread.done.disconnect(self._finished)
            except (RuntimeError, TypeError):
                pass
            self._thread.wait()
            self._thread = None
            self.slicing.emit(False)
            self.queue_done.emit(False)

    def duration(self, plate: Plate) -> float | None:
        """Estimate of a sliced plate, read in its G-code when it comes from a file."""
        if r := self.result(plate):
            return r.time_s
        found = re.search(r"^; estimated printing time .*$", (plate.gcode or "")[:4000], re.M)
        return gcode_meta.comment_estimates(found[0])[0] if found else None

    def result(self, plate: Plate):
        """SliceResult of the G-code held by the plate, or None (reopened or external)."""
        hit = self.results.get(plate.id)
        return hit[1] if hit and hit[0] == plate.sliced_key and plate.gcode is not None else None
