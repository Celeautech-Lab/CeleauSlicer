"""Tight arrangement: the real outline of the parts, turned if needed, so that more of them fit on a plate."""

from __future__ import annotations

import copy
import uuid

TITLE = "Tight arrangement"
TIP = "Puts the parts into the hollows of each other and turns them, from their real outline instead of a rectangle: more parts on each plate. Also fills the bed with copies, and helps the search of the fastest quantity. Menu More."
ASKED = "Bambu Studio #496 and #324, OrcaSlicer #545, #615 and #1904, Cura #16695 and #8898"
ORDER = 3
GROUP = "series"
PLUGIN = True

FRENCH = """
Tight arrangement => Rangement serré
Puts the parts into the hollows of each other and turns them, from their real outline instead of a rectangle: more parts on each plate. Also fills the bed with copies, and helps the search of the fastest quantity. Menu More. => Emboîte les pièces dans les creux les unes des autres et les tourne, d'après leur vrai contour et non un rectangle : plus de pièces par plateau. Remplit aussi le plateau de copies, et sert à la recherche de la quantité la plus rapide. Menu Plus.
Tight arrangement… => Rangement serré…
Distance between the parts => Distance entre les pièces
Turn the parts => Tourner les pièces
By quarters of a turn. Off if they must keep their direction, for the ejection for example. => Par quarts de tour. À désactiver si elles doivent garder leur sens, pour l'éjection par exemple.
Fill the bed => Remplir le plateau
As many copies as possible of the part of this plate. => Autant de copies que possible de la pièce de ce plateau.
Arrange => Ranger
Enter a number => Entrez un nombre
Add a part first => Ajoutez d'abord une pièce
Keep a single part on the plate to fill the bed => Gardez une seule pièce sur le plateau pour le remplir
This plate has volumes: the parts are not turned, and the bed is not filled => Ce plateau contient des volumes : les pièces ne sont pas tournées, et le plateau n'est pas rempli
{0} part(s) on the plate => {0} pièce(s) sur le plateau
{0} part(s) on the plate, {1} do not fit => {0} pièce(s) sur le plateau, {1} n'entrent pas
"""

MANY = 400


def dilate(a, radius: float):
    """The squares nearer than ``radius`` squares, with as much room around."""
    import numpy as np
    n = int(np.ceil(radius))
    out = np.zeros((a.shape[0] + 2 * n, a.shape[1] + 2 * n), bool)
    for dy in range(-n, n + 1):
        for dx in range(-n, n + 1):
            if dx * dx + dy * dy <= radius * radius + 1e-9:
                out[n + dy:n + dy + a.shape[0], n + dx:n + dx + a.shape[1]] |= a
    return out


def hits(still, moving):
    """How many squares are common when ``moving`` is put with its corner at each place; first place: -(shape of moving - 1)."""
    import numpy as np
    shape = [a + b - 1 for a, b in zip(still.shape, moving.shape)]
    fast = [2 ** int(np.ceil(np.log2(s))) for s in shape]
    f = np.fft.rfft2(still.astype(float), fast) * np.fft.rfft2(moving[::-1, ::-1].astype(float), fast)
    return np.rint(np.fft.irfft2(f, fast)[:shape[0], :shape[1]]).astype(np.int32)


class Bed:
    """Parts added one after the other, each at the free place where it touches the most, or at the lowest one."""

    def __init__(self, width: int, depth: int, shapes: list, gap: float, closed=None):
        import numpy as np
        self.w, self.d, self.shapes = width, depth, shapes
        self.margin = int(np.ceil(gap)) + 2
        grown = [dilate(s, gap) for s in shapes]
        around = [dilate(g, 1.5) for g in grown]                # one square more: what is there touches
        near = [a & ~np.pad(g, 2) for a, g in zip(around, grown)]
        self.off = [int(np.ceil(gap)) for _ in shapes]
        self.busy = [[hits(g, s) for s in shapes] for g in grown]
        self.warm = [[hits(n, s) for s in shapes] for n in near]
        self.block, self.touch = [], []
        for s in shapes:
            room = (depth - s.shape[0] + 1, width - s.shape[1] + 1)
            if min(room) <= 0:
                self.block.append(None)
                self.touch.append(None)
                continue
            b, t = np.zeros(room, np.int32), np.zeros(room, np.int32)
            if closed is not None and closed.any():
                b += hits(closed, s)[s.shape[0] - 1:s.shape[0] - 1 + room[0], s.shape[1] - 1:s.shape[1] - 1 + room[1]]
            t[0] += int(s[0].sum())
            t[-1] += int(s[-1].sum())
            t[:, 0] += int(s[:, 0].sum())
            t[:, -1] += int(s[:, -1].sum())
            self.block.append(b)
            self.touch.append(t)

    def add(self, kinds, low: bool = False) -> tuple[int, int, int] | None:
        """(kind, column, line) of the next part, chosen among several turns of it; None when there is no room."""
        import numpy as np
        best = None
        for k in kinds:
            if self.block[k] is None:
                continue
            free = self.block[k] == 0
            if not free.any():
                continue
            if low:                                 # discs settle in the hollows of the row before
                y, x = np.unravel_index(int(np.argmax(free)), free.shape)
                top = -int(y + self.shapes[k].shape[0]) * 100000 - int(x)
            else:
                score = np.where(free, self.touch[k], -1)
                top = int(score.max())
                y, x = np.unravel_index(int(np.argmax(score)), score.shape)          # the first one: nearest to the front
            if best is None or top > best[0]:
                best = (top, k, int(x), int(y))
        if best is None:
            return None
        _top, k, x, y = best
        for q, s in enumerate(self.shapes):
            if self.block[q] is None:
                continue
            for table, grid, off in ((self.busy[k][q], self.block[q], self.off[k]), (self.warm[k][q], self.touch[q], self.off[k] + 2)):
                # table[0, 0] is for a corner at (y - off - (h - 1), x - off - (w - 1))
                y0, x0 = y - off - (s.shape[0] - 1), x - off - (s.shape[1] - 1)
                a0, b0 = max(0, y0), max(0, x0)
                a1, b1 = min(grid.shape[0], y0 + table.shape[0]), min(grid.shape[1], x0 + table.shape[1])
                if a1 > a0 and b1 > b0:
                    grid[a0:a1, b0:b1] += table[a0 - y0:a1 - y0, b0 - x0:b1 - x0]
        return k, x, y


def family(item) -> tuple:
    """What two objects must share to be the same part, turned or not."""
    return (item.mesh, repr(item.base), tuple(item.rotation[:2]), tuple(item.scale), item.slot, repr(item.bodies), repr(sorted(item.overrides.items())),
            item.faces, repr(item.paint), repr(item.colors), repr(item.bands), item.name)


def arrange(project, plate, gap: float = 3.0, turn: bool = True, fill: bool = False) -> tuple[int, int]:
    """(copies on the plate, copies that do not fit). Those that do not fit stay out of the bed."""
    import numpy as np

    from slicer import engine
    from slicer.project import zones
    cfg = project.plate_config(plate)
    bx, by = cfg["bed_x"], cfg["bed_y"]
    parts = [i for i in plate.items if i.kind == "part"]
    fixed = len(parts) < len(plate.items)
    turn, fill = turn and not fixed, fill and not fixed
    brim = max([project.item_config(plate, i)["brim_width"] for i in parts] or [0])
    gap = max(gap, 2 * brim + 1 if brim else 0)
    families: dict[tuple, list] = {}
    for n, i in enumerate(parts):
        families.setdefault((*family(i), 0 if turn else i.rotation[2], n if fixed else 0), []).append(i)
    if fill and len(families) != 1:
        raise ValueError("Keep a single part on the plate to fill the bed")
    cell = max(0.5, max(bx, by) / 500)
    shapes, kinds = [], []                              # one shape per part and turn
    for same in families.values():
        mine = []
        for angle in (0, 90, 180, 270) if turn else (0,):
            trial = copy.copy(same[0])
            trial.id = uuid.uuid4().hex
            trial.rotation = [*same[0].rotation[:2], (same[0].rotation[2] + angle) % 360]
            tri = project.geometry(trial)
            project._geo.pop(trial.id, None)
            s, x, y = engine.shadow(tri, cell)
            if any(np.array_equal(s, shapes[k][0]) for k, _r in mine):
                continue                                # a square turned by a quarter is the same square
            mine.append((len(shapes), trial.rotation))
            shapes.append((s, x, y))
        kinds.append((same, mine))
    w, d = int(bx / cell + 1e-6), int(by / cell + 1e-6)
    closed = np.zeros((d, w), bool)
    for x0, y0, x1, y1 in zones(cfg, outside=True):
        closed[max(0, int(y0 / cell)):int(np.ceil(y1 / cell - 1e-9)), max(0, int(x0 / cell)):int(np.ceil(x1 / cell - 1e-9))] = True
    order = sorted(kinds, key=lambda q: -int(shapes[q[1][0][0]][0].sum()))

    def attempt(turns: int, low: bool):
        bed, placed, lost = Bed(w, d, [s for s, _x, _y in shapes], gap / cell + 1, closed), [], 0
        for n, (same, mine) in enumerate(order):
            for _ in range(MANY if fill else sum(len(i.copies) for i in same)):
                got = bed.add([k for k, _r in mine[:turns]], low)
                if got is None:
                    lost += 1
                    if fill:
                        lost = 0
                        break
                    continue
                placed.append((n, *got))
        return lost, -len(placed), placed
    # No rule is the best for every shape: all of them are tried.
    lost, _n, placed = min((attempt(t, low) for t in ((4, 2, 1) if turn else (1,)) for low in (False, True)), key=lambda a: a[:2])
    if not fill and not closed.any() and placed:        # in the middle of the bed
        x0, x1 = min(x for _n, _k, x, _y in placed), max(x + shapes[k][0].shape[1] for _n, k, x, _y in placed)
        y0, y1 = min(y for _n, _k, _x, y in placed), max(y + shapes[k][0].shape[0] for _n, k, _x, y in placed)
        dx, dy = (w - x0 - x1) / 2, (d - y0 - y1) / 2
    else:
        dx = dy = 0.0
    attached = project.attachments(plate) if fixed else []
    left = 0
    items = []
    for n, (same, mine) in enumerate(order):
        spots: dict[int, list] = {}
        for m, k, x, y in placed:
            if m == n:
                spots.setdefault(k, []).append([round((x + dx) * cell - shapes[k][1], 3), round((y + dy) * cell - shapes[k][2], 3)])
        count = sum(map(len, spots.values()))
        total = count if fill else sum(len(i.copies) for i in same)
        first = True
        for k, rotation in mine:
            if k not in spots:
                continue
            item = same[0] if first else copy.deepcopy(same[0])
            if not first:
                item.id = uuid.uuid4().hex[:12]
            first = False
            item.rotation, item.copies = list(rotation), spots[k]
            items.append(item)
        for _ in range(total - count):                  # next to the bed: seen, and said by the plate
            if first:
                items.append(same[0])
                same[0].copies, first = [], False
            items[-1].copies.append([round(-60.0 - 5 * left, 3), round(by / 2, 3)])
            left += 1
    if fixed:
        keep = {id(i): i for i in items}
        plate.items = [i for i in plate.items if i.kind != "part" or id(i) in keep]
        project.follow(attached)
    else:
        plate.items = items
    return len(placed), left


def pack(project, plate) -> bool:
    """For the fastest way to make a quantity: more copies than on a grid."""
    import extras
    kept = extras.load("nest")
    return arrange(project, plate, float(kept.get("gap", 3.0)), bool(kept.get("turn", True)))[1] == 0


def overlap(project, a, b) -> bool:
    """On the real outlines, to a fifth of a millimetre."""
    import numpy as np

    from slicer import engine
    cell, got = 0.2, []
    for item, x, y in (a, b):
        tri = project.geometry(item)
        known = _seen.get(item.id)
        if known is None or known[0] is not tri:
            if len(_seen) > 200:
                _seen.clear()
            known = _seen[item.id] = (tri, engine.shadow(tri, cell, whole=False))
        s, x0, y0 = known[1]
        got.append((s, int(round((x + x0) / cell)), int(round((y + y0) / cell))))
    (p, px, py), (q, qx, qy) = got
    x0, y0 = max(px, qx), max(py, qy)
    x1, y1 = min(px + p.shape[1], qx + q.shape[1]), min(py + p.shape[0], qy + q.shape[0])
    if x1 <= x0 or y1 <= y0:
        return False
    return bool(np.logical_and(p[y0 - py:y1 - py, x0 - px:x1 - px], q[y0 - qy:y1 - qy, x0 - qx:x1 - qx]).any())


_seen: dict = {}


def window(win):
    import extras
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication, QHBoxLayout, QLineEdit
    from ui import dialogs
    from ui.widgets import SwitchRow, label
    ws = win.ws

    def open_() -> None:
        parts = [i for i in ws.plate.items if i.kind == "part"]
        if not parts:
            win.snackbar.show_message("Add a part first")
            return
        kept = extras.load("nest")
        dlg = dialogs.Dialog(win, "Tight arrangement", "grid", width=480)
        row = QHBoxLayout()
        row.addWidget(label("Distance between the parts", "Strong"), 1)
        gap = QLineEdit(f"{kept.get('gap', 3.0):g}")
        gap.setFixedWidth(80)
        gap.setAlignment(Qt.AlignmentFlag.AlignRight)
        gap.setAccessibleName("Distance between the parts")
        row.addWidget(gap)
        row.addWidget(label("mm", "CardSubtitle"))
        dlg.body.addLayout(row)
        turn = SwitchRow("Turn the parts", "By quarters of a turn. Off if they must keep their direction, for the ejection for example.", kept.get("turn", True))
        fill = SwitchRow("Fill the bed", "As many copies as possible of the part of this plate.", False)
        dlg.body.addWidget(turn)
        dlg.body.addWidget(fill)
        if len(parts) < len(ws.plate.items):
            dlg.body.addWidget(label("This plate has volumes: the parts are not turned, and the bed is not filled", "Muted", wrap=True))
        error = label("", "Strong", wrap=True)
        dlg.body.addWidget(error)
        dlg.add_button("cancel", "Cancel", "outlined")
        dlg.add_button("go", "Arrange", "filled")
        dlg.gap, dlg.turn, dlg.fill, dlg.error = gap, turn, fill, error
        while True:
            dlg.exec()
            if dlg.result_key != "go":
                return
            dlg.result_key = None
            try:
                space = min(200.0, max(0.5, float(gap.text().replace(",", "."))))
            except ValueError:
                error.setText("Enter a number")
                continue
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            try:
                n, left = arrange(ws.project, ws.plate, space, turn.isChecked(), fill.isChecked())
                break
            except ValueError as exc:
                error.setText(str(exc))
            finally:
                QApplication.restoreOverrideCursor()
        try:
            extras.save("nest", {"gap": space, "turn": turn.isChecked()})
        except OSError:
            pass                        # only the choices offered next time
        ws.selection = set()
        ws.commit()
        ws.plate_changed.emit()
        ws.selection_changed.emit()
        win.snackbar.show_message(f"{n} part(s) on the plate, {left} do not fit" if left else f"{n} part(s) on the plate")
    win.prepare_page.add_tool("Tight arrangement…", open_, TIP, group="plate")
    win.nest = open_
