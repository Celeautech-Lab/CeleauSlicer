"""A part larger than the bed: turned, shrunk, or cut into pieces that are put together with pins."""

from __future__ import annotations

TITLE = "Parts larger than the bed"
TIP = "When a part does not fit on the bed, offers to turn it, to shrink it, or to cut it into pieces with pins that center them. Also in the menu More."
ASKED = "Own need"
ORDER = 6
GROUP = "create"

FRENCH = """
Parts larger than the bed => Pièces plus grandes que le plateau
When a part does not fit on the bed, offers to turn it, to shrink it, or to cut it into pieces with pins that center them. Also in the menu More. => Quand une pièce ne rentre pas sur le plateau, propose de la tourner, de la réduire, ou de la découper en morceaux avec des plots de centrage. Aussi dans le menu Plus.
Cut to fit the bed… => Découper pour le plateau…
{0} is too large for the bed => {0} est trop grand pour le plateau
{0} × {1} × {2} mm, and the bed takes {3} × {4} × {5} mm. => {0} × {1} × {2} mm, et le plateau accepte {3} × {4} × {5} mm.
It fits once turned by {0}°. => Elle rentre une fois tournée de {0}°.
Turn it => La tourner
Turn by {0}° => Tourner de {0}°
Shrink to {0} % => Réduire à {0} %
Cut into {0} pieces => Découper en {0} morceaux
Pieces along X => Morceaux en X
Pieces along Y => Morceaux en Y
Pieces along Z => Morceaux en Z
Centering => Centrage
Loose pins => Plots séparés
Pins on the pieces => Plots sur les pièces
Holes for metal pins => Trous pour goupilles métal
Diameter of the pins => Diamètre des plots
Clearance on each side => Jeu de chaque côté
Computing… => Calcul en cours…
{0} pieces, {1} pins => {0} morceaux, {1} plots
{0} pieces, no pin => {0} morceaux, sans plot
{0} cut(s) too narrow for a pin: glue them flat => {0} coupe(s) trop étroite(s) pour un plot : à coller à plat
Each plane goes where the pins hold best. Glue the pieces: the pins only center them. => Chaque plan va là où les plots tiennent le mieux. Collez les morceaux : les plots ne font que les centrer.
{0} pieces on {1} plates => {0} morceaux sur {1} plateaux
Leave it => Laisser
This part fits on the bed already => Cette pièce rentre déjà sur le plateau
dowel => goujon
"""
KINDS = (("dowel", "Loose pins"), ("plug", "Pins on the pieces"), ("holes", "Holes for metal pins"), ("none", "None"))


def window(win) -> None:
    import math

    import numpy as np
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QVBoxLayout

    from slicer import joints, split
    from slicer.project import Item
    from ui import dialogs
    from ui.i18n import tr
    from ui.tasks import Task
    from ui.viewport import PlateView
    from ui.widgets import Combo, NumberBox, label
    ws = win.ws

    class Fit(dialogs.Dialog):
        def __init__(self, item, limits):
            super().__init__(win, f"{item.name} is too large for the bed", "layers", width=820)
            self.item, self.limits = item, limits
            self.tri, self.size = np.asarray(ws.project.geometry(item)), ws.project.size(item)
            self.body.addWidget(label("{} × {} × {} mm, and the bed takes {} × {} × {} mm.".format(*(f"{v:.0f}" for v in (*self.size, *limits))), "Muted", wrap=True))
            self.angle = split.turned(self.tri, limits)
            if self.angle:
                self.body.addWidget(label(f"It fits once turned by {self.angle:g}°.", "Strong"))
            row, side, grid = QHBoxLayout(), QVBoxLayout(), QGridLayout()
            self.view = PlateView()
            self.view.setMinimumSize(430, 380)
            self.bed = 2.2 * max(self.size[:2])
            self.view.set_bed(self.bed, self.bed, 2 * self.size[2])
            row.addWidget(self.view, 1)
            row.addLayout(side)
            self.body.addLayout(row)

            def add(text, w):
                n = grid.rowCount()
                w.setAccessibleName(text)
                grid.addWidget(label(text), n, 0)
                grid.addWidget(w, n, 1)
            self.ranks = []
            for text, n in zip(("Pieces along X", "Pieces along Y", "Pieces along Z"), split.counts(self.size, limits)):
                s = NumberBox()
                s.setDecimals(0)
                s.setRange(n, max(n, 12))
                s.setValue(n)
                s.valueChanged.connect(self.later)
                add(text, s)
                self.ranks.append(s)
            self.kind = Combo()
            for value, text in KINDS:
                self.kind.addItem(text, value)
            self.kind.currentIndexChanged.connect(self.later)
            add("Centering", self.kind)
            self.pin, self.gap = NumberBox(), NumberBox()
            for w, text, value, lo, hi, step in ((self.pin, "Diameter of the pins", min(10, max(4, round(float(min(self.size)) / 6))), 2, 60, 1), (self.gap, "Clearance on each side", 0.2, 0, 2, 0.05)):
                w.setRange(lo, hi)
                w.setDecimals(2)
                w.setSingleStep(step)
                w.setSuffix(" mm")
                w.setValue(value)
                w.valueChanged.connect(self.later)
                add(text, w)
            side.addLayout(grid)
            self.said = label("", "Strong", wrap=True)
            side.addWidget(self.said)
            self.also = label("", "Muted", wrap=True)
            side.addWidget(self.also)
            side.addStretch(1)
            self.body.addWidget(label("Each plane goes where the pins hold best. Glue the pieces: the pins only center them.", "Muted", wrap=True))
            self.add_button("leave", "Leave it", "text")
            self.scale = math.floor(1000 * split.shrink(self.size, limits)) / 10
            self.add_button("shrink", f"Shrink to {self.scale:g} %", "outlined")
            if self.angle:
                self.add_button("turn", f"Turn by {self.angle:g}°", "outlined")
            self.ok = self.add_button("cut", "Cut into 2 pieces", "filled")
            self.plan, self.task, self.again = None, None, False
            self.timer = QTimer(self)
            self.timer.setSingleShot(True)
            self.timer.setInterval(200)
            self.timer.timeout.connect(self.compute)
            self.draw()
            self.compute()

        def later(self, *_):
            self.ok.setEnabled(False)
            self.timer.start()

        def compute(self):
            self.ok.setEnabled(False)
            self.said.setText("Computing…")
            self.ok.setText(tr(f"Cut into {math.prod(round(s.value()) for s in self.ranks)} pieces"))
            if self.task is not None:
                self.again = True
                return
            kind, pin = self.kind.currentData(), self.pin.value()
            args = (self.tri, self.limits, kind, pin, 1.4 * pin, self.gap.value(), tuple(round(s.value()) for s in self.ranks))
            self.task = Task(lambda _tick: split.split(args[0], split.plan(*args)), self)
            self.task.done.connect(self.ready)
            self.task.start()

        def ready(self, plan, error):
            task, self.task = self.task, None
            task.wait()
            task.deleteLater()
            if self.again:
                self.again = False
                self.compute()
                return
            self.plan = plan if error is None else None
            if error is not None:
                self.said.setText(str(error))
                return
            n = len(plan.pieces)
            self.said.setText(f"{n} pieces, {plan.pins} pins" if plan.pins else f"{n} pieces, no pin")
            self.also.setText(f"{plan.bare} cut(s) too narrow for a pin: glue them flat" if plan.bare and plan.kind != "none" else "")
            self.ok.setText(tr(f"Cut into {n} pieces"))
            self.ok.setEnabled(n > 1)
            self.draw()

        def draw(self):
            c, shown = self.bed / 2, [("whole", 0, self.tri, 0, 0, 0.0, "part")]
            if self.plan is not None and self.plan.pieces:
                away = 0.12 * float(max(self.size))
                middle = (np.max([r for r, _t in self.plan.pieces], 0)) / 2
                shown = [(str(k), 0, t, *((np.array(r) - middle) * away + [0, 0, middle[2] * away]), "part") for k, (r, t) in enumerate(self.plan.pieces)]
            self.view.set_objects([(i, k, t, c + x, c + y, z, kind) for i, k, t, x, y, z, kind in shown], set())
            self.view.fit(*self.view.extents())

        def done(self, code):
            self.timer.stop()
            if self.task is not None:                     # its result is not awaited any more
                self.task.done.disconnect(self.ready)
                self.task.wait()
                self.task = None
            super().done(code)

    def fit(item) -> None:
        limits = split.room(ws.project.plate_config(ws.plate))
        if split.fits(ws.project.size(item), split.room(ws.project.plate_config(ws.plate), 0.0)) and split.fits(ws.project.size(item), limits):
            win.snackbar.show_message("This part fits on the bed already")
            return
        dlg = Fit(item, limits)
        dlg.exec()
        key, plan = dlg.result_key, dlg.plan
        if key == "shrink":
            item.scale = [s * dlg.scale / 100 for s in item.scale]
        elif key == "turn":
            item.rotation[2] = (item.rotation[2] + dlg.angle + 180) % 360 - 180
        elif key == "cut" and plan is not None:
            slot = item.slot if not item.bodies else item.bodies[0][2]
            made = [Item(f"{item.name} {k}/{len(plan.pieces)}", ws.project.add_mesh(t), copies=[[0.0, 0.0] for _ in item.copies], overrides=dict(item.overrides), slot=slot, use=item.use, auto=dict(item.auto))
                    for k, (_rank, t) in enumerate(plan.pieces, 1)]
            if plan.kind == "dowel" and plan.pins:
                made.append(Item(f"{item.name} {tr('dowel')}", ws.project.add_mesh(joints.rod("round", plan.size, plan.depth)), copies=[[0.0, 0.0] for _ in range(plan.pins * len(item.copies))], slot=slot, use=item.use))
            plates = ws.spread(item, made, tuple(made[len(plan.pieces):]))
            win.prepare_page.view.home()
            win.snackbar.show_message(f"{len(plan.pieces)} pieces on {plates} plates")
            return
        else:
            return
        ws.arrange()
        win.prepare_page.view.home()

    def chosen() -> None:
        items = [i for i in ws.selected_items() if i.kind == "part"] or [i for i in ws.plate.items if i.kind == "part"]
        large = [i for i in items if not split.fits(ws.project.size(i), split.room(ws.project.plate_config(ws.plate)))]
        if not items:
            win.snackbar.show_message("Select one object first")
        else:
            fit((large or items)[0])

    def by_id(ident: str) -> None:
        item = next((i for i in ws.plate.items if i.id == ident), None)
        if item is not None:
            fit(item)
    ws.too_large.connect(lambda ident: QTimer.singleShot(0, win, lambda: by_id(ident)))
    win.prepare_page.simple.fit_wanted.connect(by_id)
    win.prepare_page.add_tool("Cut to fit the bed…", chosen, TIP, group="part")
    win.fit_bed, win.fit_dialog = fit, Fit
