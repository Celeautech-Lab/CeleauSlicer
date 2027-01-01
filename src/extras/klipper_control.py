"""Everyday control of a Klipper printer, without leaving the application: heat, move, macros, console, files."""

from __future__ import annotations

import re

TITLE = "Klipper control"
TIP = "Temperatures with their curves, moves, fans, speed and flow, macros, console and files of a Klipper printer. Adds the Control page. Mainsail or Fluidd stay useful for the configuration and the updates."
ASKED = "Own request: what Mainsail does every day, inside the slicer"
ORDER = 14
GROUP = "comfort"
PLUGIN = True

FRENCH = """
Klipper control => Commande de Klipper
Temperatures with their curves, moves, fans, speed and flow, macros, console and files of a Klipper printer. Adds the Control page. Mainsail or Fluidd stay useful for the configuration and the updates. => Températures avec leurs courbes, déplacements, ventilateurs, vitesse et débit, macros, console et fichiers d'une imprimante Klipper. Ajoute la page Commande. Mainsail ou Fluidd restent utiles pour la configuration et les mises à jour.
A Klipper printer is connected => Une imprimante Klipper est connectée
Control => Commande
Connect a Klipper printer on the Printer page first => Connectez d'abord une imprimante Klipper sur la page Imprimante
Open Mainsail => Ouvrir Mainsail
The page served by the printer itself: Mainsail or Fluidd => La page servie par l'imprimante elle-même : Mainsail ou Fluidd
Restart Klipper => Redémarrer Klipper
After an emergency stop or an error => Après un arrêt d'urgence ou une erreur
Klipper restarts => Klipper redémarre
Klipper is stopped. Look at the machine, then restart it. => Klipper est arrêté. Regardez la machine, puis redémarrez-le.
Temperatures => Températures
Last 20 minutes => 20 dernières minutes
Set => Régler
Turn everything off => Tout éteindre
Target of {0} => Consigne de {0}
No temperature yet => Pas encore de température
Moves => Déplacements
Look at the machine: nothing checks that the way is free. Blocked during a print. => Regardez la machine : rien ne vérifie que la voie est libre. Bloqué pendant une impression.
Home all => Origine de tous les axes
Home {0} => Origine {0}
Motors off => Couper les moteurs
Step => Pas
Height during a print => Hauteur pendant l'impression
Moves the nozzle a little closer or further while it prints the first layer. Not kept after a restart. => Rapproche ou éloigne un peu la buse pendant la première couche. Oublié après un redémarrage.
Closer => Rapprocher
Further => Éloigner
Push {0} mm => Pousser {0} mm
Pull {0} mm => Retirer {0} mm
Position unknown: home the axes => Position inconnue : faites l'origine des axes
Speed, flow and fans => Vitesse, débit et ventilateurs
Speed => Vitesse
Flow => Débit
Part fan => Ventilateur de pièce
Macros => Macros
Parameters, if the macro takes some => Paramètres, si la macro en prend
Those of your printer.cfg. Names that start with _ are hidden. => Celles de votre printer.cfg. Les noms qui commencent par _ sont cachés.
No macro in this printer => Pas de macro dans cette imprimante
Console => Console
Type a G-code command, then Enter => Tapez une commande G-code, puis Entrée
Files of the printer => Fichiers de l'imprimante
Print it => Imprimer
Delete => Supprimer
Refresh => Actualiser
No file in the printer => Aucun fichier dans l'imprimante
Delete this file from the printer? => Supprimer ce fichier de l'imprimante ?
{0} is deleted for good. => {0} est supprimé définitivement.
{0} deleted => {0} supprimé
Start this file? => Lancer ce fichier ?
{0} starts at once: the printer heats and moves. Check that the bed is empty and clean, and that the right filament is loaded. => {0} démarre tout de suite : l'imprimante chauffe et bouge. Vérifiez que le plateau est vide et propre, et que le bon filament est chargé.
Run => Lancer
Send this during the print? => Envoyer ceci pendant l'impression ?
{0} A move or a heater turned off can ruin the part. Asked once for each print. => {0} Un déplacement ou une chauffe coupée peut rater la pièce. Demandé une fois par impression.
Send => Envoyer
{0}: done => {0} : fait
{0}: still running => {0} : en cours
This temperature is above what printer.cfg allows: {0} °C at most => Cette température dépasse ce que printer.cfg autorise : {0} °C au plus
{0} min ago => il y a {0} min
"""

EVERY_MS = 1500
KEPT = 20 * 60              # s of curves
STEPS = (0.1, 1, 10, 50)
OURS = {"CELEAU_CHECK"}     # only makes sense inside a series
LIVE = {"print_stats": ["state", "filename"], "gcode_move": ["speed_factor", "extrude_factor", "homing_origin"], "toolhead": ["position", "homed_axes"], "webhooks": ["state", "state_message"]}


def suits(seen: dict) -> str | None:
    return "A Klipper printer is connected" if "moonraker" in seen["links"] else None


# ------------------------------------------------------------------ what the printer has
def inventory(objects: list[str], heaters: dict, config: dict) -> dict:
    """{heaters, sensors, fans, macros, limits} from the names of the objects and the settings in use."""
    hot = [h for h in heaters.get("available_heaters") or [] if h in objects]
    settings = {k.lower(): v for k, v in (config.get("settings") or {}).items() if isinstance(v, dict)}
    macros = []
    for o in objects:
        name = o.partition(" ")[2]
        if o.startswith("gcode_macro ") and name and name[0] != "_" and name.upper() not in OURS and re.fullmatch(r"\w+", name) \
                and not settings.get(o.lower(), {}).get("rename_existing"):
            macros.append((name.upper(), str(settings.get(o.lower(), {}).get("description") or "")))
    return {"heaters": hot, "sensors": [s for s in heaters.get("available_sensors") or [] if s in objects and s not in hot],
            "fans": [o for o in objects if o == "fan" or o.startswith("fan_generic ")], "macros": sorted(macros),
            "limits": {h: settings.get(h.lower(), {}).get("max_temp") for h in hot}}


def short(name: str) -> str:
    """``heater_generic chamber`` -> chamber."""
    kind, _, own = name.partition(" ")
    return own or {"extruder": "Nozzle", "heater_bed": "Bed"}.get(kind, kind)


def word(name: str) -> str:
    """A name that goes into a command: nothing else gets in with it."""
    own = name.partition(" ")[2] or name
    if not re.fullmatch(r"[\w.-]+", own):
        raise ValueError(own)
    return own


def heat(name: str, target: float) -> str:
    return f"SET_HEATER_TEMPERATURE HEATER={word(name)} TARGET={target:g}"


def fan(name: str, percent: int) -> str:
    return f"M106 S{round(255 * percent / 100)}" if name == "fan" else f"SET_FAN_SPEED FAN={word(name)} SPEED={percent / 100:g}"


def jog(axis: str, distance: float) -> str:
    """A relative move that leaves the modes as they were."""
    return f"SAVE_GCODE_STATE NAME=celeau_jog\nG91\nG1 {axis}{distance:g} F{600 if axis == 'Z' else 6000}\nRESTORE_GCODE_STATE NAME=celeau_jog"


def push(length: float) -> str:
    return f"SAVE_GCODE_STATE NAME=celeau_push\nM83\nG1 E{length:g} F180\nRESTORE_GCODE_STATE NAME=celeau_push"


def nearer(distance: float) -> str:
    return f"SET_GCODE_OFFSET Z_ADJUST={distance:+.3f} MOVE=1"


def console(entries: list[dict], most: int = 300) -> list[str]:
    return [f"{'> ' if e.get('type') == 'command' else ''}{e.get('message', '')}" for e in entries[-most:] if isinstance(e, dict)]


# ------------------------------------------------------------------ page
def window(win):
    import time
    from collections import deque
    from urllib.parse import quote

    from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
    from PySide6.QtGui import QPen, QColor
    from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLineEdit, QPlainTextEdit, QScrollArea, QVBoxLayout, QWidget

    from ui import dialogs, plots, theme
    from ui.i18n import fill, tr
    from ui.widgets import AppBar, Button, Card, Combo, NumberBox, Pill, Segmented, label
    pages = win.printer_page
    DASHES = (None, [5, 3], [1.5, 2.5], [8, 3, 1.5, 3])

    class Curves(plots.Plot):
        HEIGHT = 220

        def __init__(self):
            super().__init__()
            self.setFixedHeight(self.HEIGHT)
            self.setAccessibleName("Temperatures")
            self.series: list[tuple[str, list]] = []
            self.note = tr("No temperature yet")

        def show_series(self, series) -> None:
            self.series = [(n, pts) for n, pts in series if len(pts) > 1]
            self.note = "" if self.series else tr("No temperature yet")
            self.update()

        def draw(self, p) -> None:
            now = max(pts[-1][0] for _n, pts in self.series)
            lo, hi = plots.frame([v for _n, pts in self.series for _t, v in pts])
            lo, hi = max(0.0, min(lo, hi - 10)), hi
            box = QRectF(66, 10, max(50, self.width() - 66 - 136), self.height() - 40)
            self.rows(p, box, lo, hi)
            span = max(60.0, now - min(pts[0][0] for _n, pts in self.series))
            for m in plots.ticks(0, span / 60, 5):
                x = box.right() - m * 60 / span * box.width()
                self.text(p, x - 40, box.bottom() + 6, 80, 16, tr(f"{m:g} min ago") if m else "")
            ends = []
            for k, (name, pts) in enumerate(self.series):
                line = [QPointF(box.right() - (now - t) / span * box.width(), box.bottom() - (v - lo) / (hi - lo) * box.height()) for t, v in pts]
                pen = QPen(QColor(self.t.fg), 2)
                if DASHES[k % len(DASHES)]:
                    pen.setDashPattern(DASHES[k % len(DASHES)])
                p.setPen(pen)
                p.drawPolyline(line)
                ends.append([line[-1].y(), f"{tr(short(name))} {pts[-1][1]:.0f}"])
            last = -1e9
            for y, text in sorted(ends):                    # names at the end of the lines, never one over the other
                last = max(y, last + 16)
                self.text(p, box.right() + 8, last - 8, 128, 16, text, Qt.AlignmentFlag.AlignLeft, self.t.fg)

    class Page(QWidget):
        message = Signal(str)

        def __init__(self):
            super().__init__()
            self.driver = self.has = None
            self.live, self.curves = {}, {}
            self.waiting = self.asked = False
            self.files: list[dict] = []
            self.allowed = ""                               # print during which commands were accepted
            root = QVBoxLayout(self)
            root.setContentsMargins(0, 0, 0, 0)
            root.setSpacing(0)
            bar = AppBar("Control")
            self.pill = Pill("Not connected")
            bar.actions.addWidget(self.pill)
            self.web = Button("Open Mainsail", None, "outlined")
            self.web.setToolTip("The page served by the printer itself: Mainsail or Fluidd")
            self.web.clicked.connect(self.open_web)
            bar.actions.addWidget(self.web)
            self.stop = Button("Emergency stop", "warning", "filled")
            self.stop.clicked.connect(pages.emergency)
            bar.actions.addWidget(self.stop)
            root.addWidget(bar)
            inner = QWidget()
            self.col = QVBoxLayout(inner)
            self.col.setContentsMargins(24, 20, 24, 24)
            self.col.setSpacing(16)
            self.none = label("Connect a Klipper printer on the Printer page first", "Muted", wrap=True)
            self.col.addWidget(self.none)
            self.halted = Card("Klipper is stopped. Look at the machine, then restart it.", None, "warning")
            self.reason = label("", "Muted", wrap=True)
            self.halted.body.addWidget(self.reason)
            row = QHBoxLayout()
            again = Button("Restart Klipper", "restore", "filled")
            again.setToolTip("After an emergency stop or an error")
            again.clicked.connect(self.restart)
            row.addWidget(again)
            row.addStretch(1)
            self.halted.body.addLayout(row)
            self.col.addWidget(self.halted)
            self.body = QWidget()
            self.grid = QVBoxLayout(self.body)
            self.grid.setContentsMargins(0, 0, 0, 0)
            self.grid.setSpacing(16)
            self.col.addWidget(self.body)
            self.col.addStretch(1)
            area = QScrollArea()
            area.setWidgetResizable(True)
            area.setWidget(inner)
            root.addWidget(area, 1)
            self._cards()
            self.timer = QTimer(self)
            self.timer.setInterval(EVERY_MS)
            self.timer.timeout.connect(self.tick)
            self.timer.start()
            self.show_state()

        # -------------------------------------------------------- cards
        def _cards(self) -> None:
            heat_card = Card("Temperatures", "Last 20 minutes", "clock")
            self.plot = Curves()
            heat_card.body.addWidget(self.plot)
            self.heat_grid = QGridLayout()
            self.heat_grid.setHorizontalSpacing(12)
            self.heat_grid.setColumnStretch(0, 1)
            heat_card.body.addLayout(self.heat_grid)
            row = QHBoxLayout()
            off = Button("Turn everything off", None, "outlined")
            off.clicked.connect(lambda: self.send("TURN_OFF_HEATERS"))
            row.addWidget(off)
            row.addStretch(1)
            heat_card.body.addLayout(row)
            self.grid.addWidget(heat_card)

            two = QHBoxLayout()
            two.setSpacing(16)
            move = Card("Moves", "Look at the machine: nothing checks that the way is free. Blocked during a print.", "flat")
            self.where = label("", "Muted")
            move.body.addWidget(self.where)
            row = QHBoxLayout()
            row.addWidget(label("Step", "Muted"))
            self.step = Segmented([(str(v), f"{v:g} mm") for v in STEPS], "10")
            row.addWidget(self.step)
            move.body.addLayout(row)
            self.moves = []
            pad = QGridLayout()
            pad.setSpacing(8)
            for (r, c), (axis, sign) in {(0, 1): ("Y", 1), (1, 0): ("X", -1), (1, 2): ("X", 1), (2, 1): ("Y", -1), (0, 3): ("Z", 1), (2, 3): ("Z", -1)}.items():
                b = Button(f"{axis}{'+' if sign > 0 else '−'}", None, "outlined")
                b.setProperty("raw", True)
                b.setAccessibleName(f"{axis} {'+' if sign > 0 else '-'}")
                b.clicked.connect(lambda _=False, axis=axis, sign=sign: self.send(jog(axis, sign * float(self.step.value()))))
                pad.addWidget(b, r, c)
                self.moves.append(b)
            move.body.addLayout(pad)
            row = QHBoxLayout()
            row.setSpacing(8)
            for text, code in (("Home all", "G28"), ("Home X", "G28 X"), ("Home Y", "G28 Y"), ("Home Z", "G28 Z"), ("Motors off", "M84")):
                b = Button(text, None, "outlined" if code == "G28" else "text")
                b.clicked.connect(lambda _=False, code=code: self.send(code))
                row.addWidget(b)
                self.moves.append(b)
            row.addStretch(1)
            move.body.addLayout(row)
            two.addWidget(move, 1)

            other = Card("Speed, flow and fans", None, "sliders")
            self.fan_grid = QGridLayout()
            self.fan_grid.setHorizontalSpacing(12)
            self.fan_grid.setColumnStretch(0, 1)
            other.body.addLayout(self.fan_grid)
            other.body.addWidget(label("Height during a print", "Strong"))
            other.body.addWidget(label("Moves the nozzle a little closer or further while it prints the first layer. Not kept after a restart.", "Muted", wrap=True))
            row = QHBoxLayout()
            row.setSpacing(8)
            for text, d in (("Closer", -0.01), ("Further", 0.01)):
                b = Button(text, None, "outlined")
                b.clicked.connect(lambda _=False, d=d: self.send(nearer(d), ask=False))
                row.addWidget(b)
            self.offset = label("", "Muted")
            row.addWidget(self.offset, 1)
            other.body.addLayout(row)
            other.body.addWidget(label("Extruder", "Strong"))
            row = QHBoxLayout()
            row.setSpacing(8)
            for n in (-50, -5, 5, 50):
                b = Button(f"{'Push' if n > 0 else 'Pull'} {abs(n)} mm", None, "text")
                b.clicked.connect(lambda _=False, n=n: self.send(push(n)))
                row.addWidget(b)
                self.moves.append(b)
            row.addStretch(1)
            other.body.addLayout(row)
            other.body.addStretch(1)
            two.addWidget(other, 1)
            self.grid.addLayout(two)

            macros = Card("Macros", "Those of your printer.cfg. Names that start with _ are hidden.", "generate")
            row = QHBoxLayout()
            self.macro = Combo()
            self.macro.setProperty("raw", True)
            self.macro.setAccessibleName("Macros")
            self.macro.currentIndexChanged.connect(self._macro_about)
            row.addWidget(self.macro, 1)
            self.params = QLineEdit()
            self.params.setPlaceholderText("Parameters, if the macro takes some")
            self.params.setAccessibleName("Parameters, if the macro takes some")
            row.addWidget(self.params, 1)
            self.run_btn = Button("Run", None, "outlined")
            self.run_btn.clicked.connect(self.run_macro)
            row.addWidget(self.run_btn)
            macros.body.addLayout(row)
            self.about = label("", "Muted", wrap=True)
            self.about.setProperty("raw", True)
            macros.body.addWidget(self.about)
            self.grid.addWidget(macros)

            talk = Card("Console", None, "chat")
            self.log = QPlainTextEdit()
            self.log.setReadOnly(True)
            self.log.setFont(theme.mono_font(12))
            self.log.setFixedHeight(200)
            self.log.setAccessibleName("Console")
            talk.body.addWidget(self.log)
            self.line = QLineEdit()
            self.line.setFont(theme.mono_font(12))
            self.line.setPlaceholderText("Type a G-code command, then Enter")
            self.line.setAccessibleName("Type a G-code command, then Enter")
            self.line.returnPressed.connect(self._typed)
            talk.body.addWidget(self.line)
            self.grid.addWidget(talk)

            files = Card("Files of the printer", None, "storage")
            refresh = Button("Refresh", "restore", "text")
            refresh.clicked.connect(self.list_files)
            files.trailing.addWidget(refresh)
            self.file_rows = QVBoxLayout()
            self.file_rows.setSpacing(4)
            files.body.addLayout(self.file_rows)
            self.grid.addWidget(files)

        @staticmethod
        def _clear(box) -> None:
            while box.count():
                w = box.takeAt(0).widget()
                if w is not None:
                    w.hide()
                    w.deleteLater()

        # -------------------------------------------------------- connection
        @property
        def session(self):
            s = pages.now
            return s if s is not None and s.connected and s.link.kind == "moonraker" else None

        @property
        def printing(self) -> bool:
            s = self.session
            return s is not None and s.ready and s.state.state in ("printing", "paused")

        def showEvent(self, event) -> None:  # noqa: N802
            super().showEvent(event)
            self.tick()

        def tick(self) -> None:
            s = self.session
            if s is None or s.driver is not self.driver:
                self.driver, self.has, self.live, self.curves, self.waiting, self.files = s.driver if s else None, None, {}, {}, False, []
                self._clear(self.file_rows)
                self.show_state()
            if s is None or not self.isVisible() or self.waiting:
                return
            self.waiting, driver, has = True, s.driver, self.has

            def work(_tick):
                new = has
                if new is None:
                    names = driver.objects()
                    found = driver.query({"heaters": None, "configfile": ["settings"]})
                    new = inventory(names, found.get("heaters") or {}, found.get("configfile") or {})
                    new["past"] = driver.call("GET", "/server/temperature_store")
                wanted = {**LIVE, **{h: ["temperature", "target"] for h in new["heaters"]}, **{x: ["temperature"] for x in new["sensors"]}, **{f: ["speed"] for f in new["fans"]}}
                info = driver.call("GET", "/printer/info")
                live = driver.query(wanted) if info.get("state") == "ready" else {}
                said = driver.call("GET", "/server/gcode_store?count=300")
                return new, live, info, said

            def then(answer, error) -> None:
                if driver is not self.driver:
                    return
                self.waiting = False
                if error is not None:
                    self.live = {}
                    if has is None:                         # Klipper is stopped: nothing could be asked, its state still can
                        self._only_state(s, driver)
                    return
                first, (self.has, self.live, self.info, said) = self.has is None, answer
                if first:
                    self._past(self.has.pop("past", None))
                    self._rows()
                    self.list_files()
                self._keep()
                self.show_console((said or {}).get("gcode_store") or [])
                self.show_state()
            s.run(work, then)

        def _only_state(self, s, driver) -> None:
            def then(info, error) -> None:
                if driver is self.driver and error is None:
                    self.info = info
                    self.show_state()
            s.run(lambda _tick: driver.call("GET", "/printer/info"), then)

        info: dict = {}

        def _past(self, data) -> None:
            now = time.time()
            for name in (*self.has["heaters"], *self.has["sensors"]):
                got = ((data or {}).get(name) or {}).get("temperatures") or []
                self.curves[name] = deque((now - (len(got) - k), float(v)) for k, v in list(enumerate(got))[::5] if v is not None)

        def _keep(self) -> None:
            now = time.time()
            for name, q in self.curves.items():
                v = (self.live.get(name) or {}).get("temperature")
                if v is not None:
                    q.append((now, float(v)))
                while q and now - q[0][0] > KEPT:
                    q.popleft()

        # -------------------------------------------------------- what depends on the printer
        def _number(self, top: float, unit: str, name: str) -> NumberBox:
            box = NumberBox()
            box.setRange(0, top)
            box.setDecimals(0)
            box.setSuffix(unit)
            box.setFixedWidth(96)
            box.setAccessibleName(name)
            return box

        def _rows(self) -> None:
            self._clear(self.heat_grid)
            self._clear(self.fan_grid)
            self.temps, self.targets, self.shown = {}, {}, {}
            for r, name in enumerate((*self.has["heaters"], *self.has["sensors"])):
                self.heat_grid.addWidget(label(short(name), "Strong"), r, 0)
                self.temps[name] = label("—")
                self.heat_grid.addWidget(self.temps[name], r, 1)
                if name not in self.has["heaters"]:
                    continue
                box = self.targets[name] = self._number(500, " °C", f"Target of {short(name)}")
                box.setValue((self.live.get(name) or {}).get("target") or 0)      # never 0 by surprise
                go = Button("Set", None, "outlined")
                go.clicked.connect(lambda _=False, name=name: self.set_heat(name))
                box.lineEdit().returnPressed.connect(lambda name=name: self.set_heat(name))
                self.heat_grid.addWidget(box, r, 2)
                self.heat_grid.addWidget(go, r, 3)
            lines = [("Speed", "speed_factor", 300, lambda v: f"M220 S{v:.0f}"), ("Flow", "extrude_factor", 200, lambda v: f"M221 S{v:.0f}")]
            lines += [("Part fan" if f == "fan" else short(f), f, 100, lambda v, f=f: fan(f, round(v))) for f in self.has["fans"]]
            for r, (title, key, top, code) in enumerate(lines):
                self.fan_grid.addWidget(label(title, "Strong"), r, 0)
                self.shown[key] = label("—", "Muted")
                self.fan_grid.addWidget(self.shown[key], r, 1)
                box = self._number(top, " %", title)
                if key.endswith("factor"):
                    box.setMinimum(10)
                    box.setValue(100 * ((self.live.get("gcode_move") or {}).get(key) or 1))
                else:
                    box.setValue(100 * ((self.live.get(key) or {}).get("speed") or 0))
                go = Button("Set", None, "outlined")
                act = (lambda _=False, box=box, code=code: (box.interpretText(), self.send(code(box.value()), ask=False)))
                go.clicked.connect(act)
                self.fan_grid.addWidget(box, r, 2)
                self.fan_grid.addWidget(go, r, 3)
            self.macro.clear()
            for name, about in self.has["macros"]:
                self.macro.addItem(name, about)
            self._macro_about()

        def _macro_about(self, *_a) -> None:
            self.about.setText(str(self.macro.currentData() or "") if self.macro.count() else tr("No macro in this printer"))
            self.run_btn.setEnabled(self.macro.count() > 0)

        # -------------------------------------------------------- state
        def show_state(self) -> None:
            s = self.session
            state = str(self.info.get("state") or "") if s else ""
            halted = s is not None and state in ("shutdown", "error")
            self.none.setVisible(s is None)
            self.halted.setVisible(halted)
            self.reason.setText(str(self.info.get("state_message") or "") if halted else "")
            self.body.setVisible(s is not None and self.has is not None and not halted)
            self.stop.setVisible(s is not None)
            self.web.setVisible(s is not None)
            self.pill.set_state(s.link.name if s else "Not connected", s is not None and not halted)
            if self.has is None or s is None:
                return
            for name, lab in self.temps.items():
                v = self.live.get(name) or {}
                t, goal = v.get("temperature"), v.get("target")
                lab.setText("—" if t is None else f"{t:.1f} °C" + (f" / {goal:.0f}" if goal else ""))
            self.plot.show_series([(n, list(q)) for n, q in self.curves.items()])
            g, head = self.live.get("gcode_move") or {}, self.live.get("toolhead") or {}
            for key, lab in self.shown.items():
                v = g.get(key) if key.endswith("factor") else (self.live.get(key) or {}).get("speed")
                lab.setText("—" if v is None else f"{100 * v:.0f} %")
            homed, at = str(head.get("homed_axes") or ""), head.get("position") or []
            self.where.setText("  ".join(f"{a.upper()} {p:.2f}" for a, p in zip("xyz", at)) if len(homed) == 3 and len(at) >= 3 else "Position unknown: home the axes")
            z = (g.get("homing_origin") or [0, 0, 0])[2]
            self.offset.setText(f"{z:+.3f} mm")
            free = s.ready and not self.printing
            for b in self.moves:
                b.setEnabled(free)
            for b in getattr(self, "starts", []):
                b.setEnabled(free)

        def show_console(self, entries: list[dict]) -> None:
            text = "\n".join(console(entries))
            if text != self.log.toPlainText():
                bar = self.log.verticalScrollBar()
                low = bar.value() >= bar.maximum() - 4
                self.log.setPlainText(text)
                if low:
                    bar.setValue(bar.maximum())

        # -------------------------------------------------------- orders
        def send(self, code: str, name: str = "", ask: bool = True) -> None:
            s = self.session
            if s is None:
                return
            if ask and self.printing and self.allowed != s.state.file:
                if dialogs.ask(win, "Send this during the print?", fill("{0} A move or a heater turned off can ruin the part. Asked once for each print.", code.splitlines()[0] + "."),
                               [("no", "Cancel", "outlined"), ("yes", "Send", "filled")], "warning") != "yes":
                    return
                self.allowed = s.state.file
            driver, name = s.driver, name or code.splitlines()[0]

            def then(done, error) -> None:
                if error is not None:
                    dialogs.error(win, "The printer did not obey", str(error))
                else:
                    self.message.emit(fill("{0}: done" if done else "{0}: still running", name))
                self.tick()
            s.run(lambda _tick: driver.script(code), then)

        def set_heat(self, name: str) -> None:
            box, top = self.targets[name], self.has["limits"].get(name)
            box.interpretText()
            if top and box.value() > float(top):
                self.message.emit(f"This temperature is above what printer.cfg allows: {float(top):g} °C at most")
                return
            self.send(heat(name, box.value()))

        def run_macro(self) -> None:
            name, params = self.macro.currentText(), " ".join(self.params.text().split())
            if name:
                self.send(f"{name} {params}".strip())

        def _typed(self) -> None:
            code = self.line.text().strip()
            if code:
                self.line.clear()
                self.send(code, ask=code.split()[0].upper() not in ("M112", "STATUS", "HELP", "M105", "M114"))

        def restart(self) -> None:
            s = self.session
            if s is None:
                return
            driver = s.driver

            def then(_r, error) -> None:
                self.has = None
                self.message.emit("Klipper restarts") if error is None else dialogs.error(win, "The printer did not obey", str(error))
            s.run(lambda _tick: driver.call("POST", "/printer/firmware_restart"), then)

        def open_web(self) -> None:
            if self.session is not None:
                host = self.session.driver.host
                dialogs.open_url(f"http://[{host}]/" if ":" in host else f"http://{host}/")

        # -------------------------------------------------------- files
        def list_files(self) -> None:
            s = self.session
            if s is None:
                return
            driver = s.driver

            def then(found, error) -> None:
                if driver is self.driver and error is None:
                    self.files = sorted((f for f in found or [] if isinstance(f, dict) and f.get("path")), key=lambda f: -(f.get("modified") or 0))[:50]
                    self._show_files()
            s.run(lambda _tick: driver.call("GET", "/server/files/list?root=gcodes"), then)

        def _show_files(self) -> None:
            self._clear(self.file_rows)
            self.starts = []
            for f in self.files:
                box = QWidget()
                row = QHBoxLayout(box)
                row.setContentsMargins(0, 0, 0, 0)
                name = label("")
                name.setProperty("raw", True)
                name.setText(f["path"])
                row.addWidget(name, 1)
                row.addWidget(label(f"{(f.get('size') or 0) / 1e6:.1f} MB", "Muted"))
                go = Button("Print it", None, "text")
                go.clicked.connect(lambda _=False, p=f["path"]: self.start(p))
                row.addWidget(go)
                self.starts.append(go)
                drop = Button("", "trash", "text")
                drop.setToolTip("Delete")
                drop.setAccessibleName("Delete")
                drop.clicked.connect(lambda _=False, p=f["path"]: self.delete(p))
                row.addWidget(drop)
                self.file_rows.addWidget(box)
            if not self.files:
                self.file_rows.addWidget(label("No file in the printer", "Muted"))
            self.show_state()

        def start(self, path: str) -> None:
            s = self.session
            if s is None or not s.free or dialogs.ask(win, "Start this file?", fill("{0} starts at once: the printer heats and moves. Check that the bed is empty and clean, and that the right filament is loaded.", path),
                                                      [("no", "Cancel", "outlined"), ("yes", "Run", "filled")], "warning") != "yes":
                return
            driver = s.driver
            s.run(lambda _tick: driver.start(path), lambda _r, error: dialogs.error(win, "The printer did not obey", str(error)) if error is not None else self.message.emit(f"{path} started"))

        def delete(self, path: str) -> None:
            s = self.session
            if s is None or dialogs.ask(win, "Delete this file from the printer?", fill("{0} is deleted for good.", path), [("no", "Cancel", "outlined"), ("yes", "Delete", "filled")], "warning") != "yes":
                return
            driver = s.driver

            def then(_r, error) -> None:
                if error is not None:
                    dialogs.error(win, "The printer did not obey", str(error))
                else:
                    self.message.emit(f"{path} deleted")
                self.list_files()
            s.run(lambda _tick: driver.call("DELETE", f"/server/files/gcodes/{quote(path)}"), then)

    page = Page()
    win.add_page(page, "Control", "sliders")
    win.control_page = page
    return page
