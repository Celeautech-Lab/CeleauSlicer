"""Scales of the printer: ejected parts, pellets, purge waste, spools. They are read on the printer by CeleauGuard, which goes on without this application."""

from __future__ import annotations

import re

TITLE = "Scales"
TIP = "As many scales as you want on a Klipper printer: ejected parts, pellets, purge waste, spool or anything else, each with its description, its warning and error limits, its curve. A series goes on only when the part is on the scale. Needs CeleauGuard on the printer. Adds the Scales page."
ASKED = "Own request: the mass says whether the part came off, and whether it is whole"
ORDER = 7
GROUP = "series"
PLUGIN = True

FRENCH = """
Scales => Balances
As many scales as you want on a Klipper printer: ejected parts, pellets, purge waste, spool or anything else, each with its description, its warning and error limits, its curve. A series goes on only when the part is on the scale. Needs CeleauGuard on the printer. Adds the Scales page. => Autant de balances que vous voulez sur une imprimante Klipper : pièces éjectées, granulés, chutes de purge, bobine ou autre, chacune avec sa description, ses limites d'avertissement et d'erreur, sa courbe. Une série ne continue que si la pièce est sur la balance. Demande CeleauGuard sur l'imprimante. Ajoute la page Balances.
CeleauGuard => CeleauGuard
The service that reads the scales, on the printer itself: it goes on when this computer is off. Its key is shown by its installer. => Le service qui lit les balances, sur l'imprimante elle-même : il continue quand cet ordinateur est éteint. Sa clé est affichée par son installateur.
Connect a Klipper printer on the Printer page first => Connectez d'abord une imprimante Klipper sur la page Imprimante
Key of CeleauGuard => Clé de CeleauGuard
Port => Port
Use => Utiliser
In service => En service
Type the key of CeleauGuard => Tapez la clé de CeleauGuard
CeleauGuard refuses this key => CeleauGuard refuse cette clé
No CeleauGuard at this address. Is it installed and running on the printer? => Pas de CeleauGuard à cette adresse. Est-il installé et lancé sur l'imprimante ?
This CeleauGuard is of another generation: update it, or CeleauSlicer => Ce CeleauGuard est d'une autre génération : mettez-le à jour, ou CeleauSlicer
The printer does not answer CeleauGuard: {0} => L'imprimante ne répond pas à CeleauGuard : {0}
The macro CELEAU_CHECK is not in printer.cfg: the scales are read, but a series does not wait for them => La macro CELEAU_CHECK n'est pas dans printer.cfg : les balances sont lues, mais une série ne les attend pas
Series under way => Série en cours
Each part is weighed before the next one. In doubt, the printer stays paused. => Chaque pièce est pesée avant la suivante. Dans le doute, l'imprimante reste en pause.
No series under way => Pas de série en cours
Good parts => Pièces bonnes
Doubtful parts => Pièces douteuses
Last part => Dernière pièce
{0} g expected => {0} g attendus
Weighing => Pesée en cours
Waiting for the camera => Attend la caméra
Stopped: look at the bed => Arrêtée : regardez le plateau
Weigh again => Peser de nouveau
The bed is empty, go on => Le plateau est vide, continuer
Go on with the series? => Continuer la série ?
The printer moves and prints at once on the bed. Go and look: a part left there can break the machine. => L'imprimante bouge et imprime tout de suite sur le plateau. Allez voir : une pièce oubliée peut casser la machine.
I looked, go on => J'ai regardé, continuer
The camera must agree too => La caméra doit être d'accord aussi
The plugin “Empty bed check” must then be on, and this application open: otherwise the printer stays paused. => Le plugin « Contrôle du plateau vide » doit alors être allumé, et cette application ouverte : sinon l'imprimante reste en pause.
Add a scale => Ajouter une balance
No scale yet. Describe its sensor in printer.cfg with a [load_cell name] section, then add it here. => Pas encore de balance. Décrivez son capteur dans printer.cfg avec une section [load_cell nom], puis ajoutez-la ici.
Every sensor of the printer is already used. Add a [load_cell name] section to printer.cfg for another one. => Tous les capteurs de l'imprimante sont déjà utilisés. Ajoutez une section [load_cell nom] à printer.cfg pour un autre.
New scale => Nouvelle balance
Settings of the scale => Réglages de la balance
Name => Nom
What it is for => À quoi elle sert
Description => Description
Free text: what is weighed, where the scale is… => Texte libre : ce qui est pesé, où est la balance…
Sensor => Capteur
Ejected parts => Pièces éjectées
Pellets => Granulés
Purge waste => Chutes de purge
Spool => Bobine
Something else => Autre chose
Capacity of the sensor => Capacité du capteur
Error under => Erreur sous
Warning under => Avertissement sous
Warning above => Avertissement au-dessus de
Error above => Erreur au-dessus de
Empty = no limit => Vide = pas de limite
Only after => Seulement après
How long a limit must be passed before anything is said => Combien de temps une limite doit être dépassée avant d'être signalée
On a warning => En cas d'avertissement
On an error => En cas d'erreur
Show => Afficher
Notify => Notifier
Pause the print => Mettre en pause
A pause needs a calibrated scale, tried with a real mass. Until then, it only notifies. => Une pause demande une balance étalonnée et essayée avec une vraie masse. Avant cela, elle notifie seulement.
Stuck after => Bloqué après
Minutes of extrusion without the hopper going down. 0 = not watched. => Minutes d'extrusion sans que la trémie descende. 0 = pas surveillé.
by less than => de moins de
Difference for a warning => Écart pour un avertissement
Difference that stops the series => Écart qui arrête la série
Distance between the mass of the part and the one of its G-code => Écart entre la masse de la pièce et celle de son G-code
“{0}” is not a number => « {0} » n'est pas un nombre
Save => Enregistrer
Delete this scale => Supprimer cette balance
Delete this scale? => Supprimer cette balance ?
{0}: its settings and its history are deleted from the printer. => {0} : ses réglages et son historique sont supprimés de l'imprimante.
Delete => Supprimer
Normal => Normal
Warning => Avertissement
Error => Erreur
No reading => Pas de lecture
Settings… => Réglages…
Tare => Tare
Zero with what is on it now: the empty bin or hopper => Zéro avec ce qui est posé dessus : le bac ou la trémie vide
Calibrate… => Étalonner…
Try… => Essayer…
Export… => Exporter…
{0}: zero set, it trembles by {1} g => {0} : zéro fait, elle tremble de {1} g
Not tried yet: it can neither pause a print nor let a series go on => Pas encore essayée : elle ne peut ni mettre en pause ni laisser continuer une série
{0} parts left before it is empty => {0} pièces avant qu'elle soit vide
{0} g lost for each part => {0} g perdus par pièce
{0} g lost for each part, {1} € => {0} g perdus par pièce, {1} €
Last 24 hours => 24 dernières heures
No history yet => Pas encore d'historique
Calibrate the scale => Étalonner la balance
1. Take everything off the sensor, except what always stays on it. => 1. Retirez tout du capteur, sauf ce qui y reste toujours.
2. Put a known mass on it, close to its capacity. => 2. Posez une masse connue, proche de sa capacité.
3. Save: Klipper writes it in printer.cfg and restarts. => 3. Enregistrez : Klipper l'écrit dans printer.cfg et redémarre.
Nothing is on it => Rien n'est posé
Known mass => Masse connue
This mass is on it => Cette masse est posée
Save and restart Klipper => Enregistrer et redémarrer Klipper
Done. Now set the zero with the empty bin, then try the scale. => Fait. Faites maintenant la tare avec le bac vide, puis essayez la balance.
Klipper is measuring… => Klipper mesure…
Try the scale => Essayer la balance
Put down a real part, or a mass that you know. If the mass is given, it is checked within 5 %. => Posez une vraie pièce, ou une masse que vous connaissez. Si sa masse est donnée, elle est contrôlée à 5 % près.
Mass, if you know it => Masse, si vous la connaissez
Start, then put it on the scale => Démarrer, puis la poser
Put it on the scale now… => Posez-la maintenant…
Seen: {0} g. The scale can now act on a print. => Vue : {0} g. La balance peut maintenant agir sur une impression.
Not good: {0} => Pas bon : {0}
Export the history => Exporter l'historique
{0} saved => {0} enregistré
{0} holds {1} g, this series needs about {2} g => {0} contient {1} g, cette série en demande environ {2} g
No part was weighed yet => Aucune pièce n'a encore été pesée
Part => Pièce
Export the parts… => Exporter les pièces…
Klipper does not answer => Klipper ne répond pas
no reading yet => pas encore de lecture
calibrate this scale => étalonnez cette balance
the sensor sends nothing => le capteur n'envoie rien
the sensor always gives the same number: check its wires => le capteur donne toujours le même nombre : vérifiez ses fils
the sensor makes errors: check its wires => le capteur fait des erreurs : vérifiez ses fils
the mass is far above what the scale can hold => la masse dépasse de loin ce que la balance peut porter
under {0} g => sous {0} g
above {0} g => au-dessus de {0} g
no longer goes down after {0} min of extrusion: pellets stuck, or an empty screw => ne descend plus après {0} min d'extrusion : granulés coincés, ou vis vide
a part of {0} g is too light for this scale => une pièce de {0} g est trop légère pour cette balance
nothing came onto the scale: the part may still be on the bed => rien n'est arrivé sur la balance : la pièce est peut-être encore sur le plateau
a part came, but its expected mass is not written in the file => une pièce est arrivée, mais sa masse attendue n'est pas dans le fichier
a part came, but it is too light for its mass to be judged => une pièce est arrivée, mais trop légère pour juger sa masse
{0} g instead of {1} g => {0} g au lieu de {1} g
{0} g instead of {1} g ({2} %) => {0} g au lieu de {1} g ({2} %)
no scale is set for the ejected parts => aucune balance n'est réglée pour les pièces éjectées
calibrate the scale of the parts, then try it with a real part => étalonnez la balance des pièces, puis essayez-la avec une vraie pièce
the bin was not on the scale before this part, or the service has just started => le bac n'était pas sur la balance avant cette pièce, ou le service vient de démarrer
the scale does not settle: something shakes it or touches it => la balance ne se stabilise pas : quelque chose la fait trembler ou la touche
Part {0}: {1}. The printer stays paused => Pièce {0} : {1}. L'imprimante reste en pause
{0}: back to normal => {0} : revenue à la normale
{0}: the calibration has changed, try the scale again => {0} : l'étalonnage a changé, essayez de nouveau la balance
{0}: new series => {0} : nouvelle série
nothing was put on the scale => rien n'a été posé sur la balance
more than 5 % from the real mass: calibrate the scale again => plus de 5 % d'écart avec la vraie masse : étalonnez de nouveau la balance
wait until the scale no longer moves => attendez que la balance ne bouge plus
wait for the end of the print => attendez la fin de l'impression
start the calibration first => commencez d'abord l'étalonnage
give a name to the scale => donnez un nom à la balance
another scale has this name => une autre balance a ce nom
this sensor is already used by another scale => ce capteur est déjà utilisé par une autre balance
one scale at most weighs the ejected parts => une seule balance pèse les pièces éjectées
the limits must be in order: low error, low warning, high warning, high error => les limites doivent être dans l'ordre : erreur basse, avertissement bas, avertissement haut, erreur haute
the warning must come before the error => l'avertissement doit venir avant l'erreur
this scale checks the print under way => cette balance contrôle l'impression en cours
this scale trembles by {0} g: try with {1} g or more => cette balance tremble de {0} g : essayez avec {1} g ou plus
this scale does not exist => cette balance n'existe pas
no part is waiting => aucune pièce n'attend
Not done => Pas fait
"""

NAME = "scales"
PORT = 7130
API = 1
EVERY_MS = 2000
ROLES = (("parts", "Ejected parts"), ("pellets", "Pellets"), ("purge", "Purge waste"), ("spool", "Spool"), ("other", "Something else"))
ACTIONS = (("show", "Show"), ("notify", "Notify"), ("pause", "Pause the print"))
LEVELS = {"ok": "Normal", "warning": "Warning", "error": "Error", "fault": "No reading"}
STATES = {"running": "Printing", "weighing": "Weighing", "camera": "Waiting for the camera", "stopped": "Stopped: look at the bed"}


class Guard:
    """The HTTP interface of CeleauGuard. Same rules as the printers: local network only, the key goes to no other host."""

    def __init__(self, host: str, port: int, key: str, timeout: float = 6.0):
        from printers import net
        self.net, self.http = net, net.Http(host, port, timeout, lambda: {"X-Api-Key": key})

    def ask(self, method: str, path: str, body: dict | None = None, timeout: float | None = None) -> dict:
        from printers import PrinterError
        status, _h, raw = self.http.ask(method, path, body, timeout=timeout)
        data = self.net.read_json(raw)
        if status == 401:
            raise PrinterError("CeleauGuard refuses this key")
        if not isinstance(data, dict):
            raise PrinterError("No CeleauGuard at this address. Is it installed and running on the printer?")
        if status >= 400:
            raise PrinterError(str(data.get("error") or status))
        return data

    def status(self) -> dict:
        from printers import PrinterError
        data = self.ask("GET", "/api/status")
        if data.get("api") != API:
            raise PrinterError("This CeleauGuard is of another generation: update it, or CeleauSlicer")
        return data


def amount(text: str, empty=None) -> float | None:
    """A mass typed with a point or a comma."""
    text = text.strip().replace(",", ".")
    if not text:
        return empty
    try:
        v = float(text)
    except ValueError:
        v = float("nan")
    if not abs(v) < 1e7:
        raise ValueError(f"“{text}” is not a number")
    return v


def needed(path) -> float | None:
    """Mass of a whole series, read in its CELEAU_CHECK lines; None when it has none."""
    total, found, tail = 0.0, False, b""
    with open(path, "rb") as handle:
        while chunk := handle.read(1 << 22):
            chunk = tail + chunk
            cut = chunk.rfind(b"\n") + 1
            for m in re.finditer(rb"^CELEAU_CHECK [^\n]*MASS=([\d.]+)", chunk[:cut], re.M):
                total, found = total + float(m[1]), True
            tail = chunk[cut:]
    return total if found else None


def table(rows: list[dict], columns: tuple[str, ...]) -> str:
    """CSV, with a real date first."""
    import csv
    import io
    from datetime import datetime
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(["date", *columns])
    for r in rows:
        cells = [r.get(c) for c in columns]
        cells = [f"'{c}" if isinstance(c, str) and c[:1] in "=+-@" else c for c in cells]          # never a formula
        w.writerow([datetime.fromtimestamp(r["t"]).isoformat(" ", "seconds"), *cells])
    return out.getvalue()


def window(win):
    import time
    from datetime import datetime
    from pathlib import Path

    import extras
    import settings
    from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
    from PySide6.QtWidgets import QFileDialog, QGridLayout, QHBoxLayout, QLineEdit, QPlainTextEdit, QScrollArea, QSystemTrayIcon, QVBoxLayout, QWidget

    from ui import dialogs, plots
    from ui.i18n import fill, tr
    from ui.widgets import AppBar, Button, Card, Combo, MetricTile, Pill, SwitchRow, label
    pages, data = win.printer_page, extras.load(NAME)
    tray = QSystemTrayIcon(win.windowIcon(), win) if QSystemTrayIcon.isSystemTrayAvailable() else None

    def tell(text: str) -> None:
        win.snackbar.show_message(text)
        if tray is not None:
            tray.show()
            tray.showMessage("CeleauSlicer", tr(text), win.windowIcon(), 60_000)

    class Curve(plots.Plot):
        HEIGHT = 150

        def __init__(self):
            super().__init__()
            self.setFixedHeight(self.HEIGHT)
            self.points, self.limits = [], []
            self.note = tr("No history yet")
            self.setAccessibleName("Last 24 hours")

        def show_points(self, points, limits) -> None:
            self.points, self.limits = points, [v for v in limits if v is not None]
            self.note = "" if len(points) > 1 else tr("No history yet")
            self.update()

        def draw(self, p) -> None:
            values = [g for _t, g in self.points]
            lo, hi = plots.frame(values)
            near = [v for v in self.limits if lo - (hi - lo) < v < hi + (hi - lo)]
            lo, hi = plots.frame([*values, *near])
            first, last = self.points[0][0], self.points[-1][0]
            box = QRectF(66, 8, max(50, self.width() - 66 - 16), self.height() - 34)
            self.rows(p, box, lo, hi)

            def y(v):
                return box.bottom() - (v - lo) / (hi - lo) * box.height()
            for v in near:
                self.curve(p, [QPointF(box.left(), y(v)), QPointF(box.right(), y(v))], dashed=True, ink=self.t.muted)
            line = [QPointF(box.left() + (t - first) / max(1.0, last - first) * box.width(), y(g)) for t, g in self.points]
            self.curve(p, line)
            for t, align, x in ((first, Qt.AlignmentFlag.AlignLeft, box.left()), (last, Qt.AlignmentFlag.AlignRight, box.right() - 120)):
                self.text(p, x, box.bottom() + 5, 120, 16, datetime.fromtimestamp(t).strftime("%d/%m %H:%M"), align)

    class ScaleCard(Card):
        def __init__(self, page, s: dict):
            super().__init__("", None, "scale", help="feature:scales")
            self.page, self.ident = page, s["id"]
            for lab in (self.title_label, self.subtitle_label):
                lab.setProperty("raw", True)
            self.pill = Pill("")
            self.trailing.addWidget(self.pill)
            row = QHBoxLayout()
            row.setSpacing(16)
            self.tile = MetricTile("scale", "")
            self.tile.setMinimumWidth(190)
            row.addWidget(self.tile)
            self.curve = Curve()
            row.addWidget(self.curve, 1)
            self.body.addLayout(row)
            self.note = label("", "Muted", wrap=True)
            self.body.addWidget(self.note)
            row = QHBoxLayout()
            row.setSpacing(8)
            self.tare = Button("Tare", None, "outlined")
            self.tare.setToolTip("Zero with what is on it now: the empty bin or hopper")
            self.tare.clicked.connect(lambda: page.tare(self.ident))
            self.calibrate = Button("Calibrate…", None, "outlined")
            self.calibrate.clicked.connect(lambda: page.calibrate(self.ident))
            self.attempt = Button("Try…", None, "outlined")
            self.attempt.clicked.connect(lambda: page.attempt(self.ident))
            edit = Button("Settings…", "edit", "text")
            edit.clicked.connect(lambda: page.edit(self.ident))
            out = Button("Export…", "save", "text")
            out.clicked.connect(lambda: page.export(self.ident))
            for b in (self.tare, self.calibrate, self.attempt, edit, out):
                row.addWidget(b)
            row.addStretch(1)
            self.body.addLayout(row)

        def show_scale(self, s: dict) -> None:
            self.title_label.setText(s["name"])
            self.subtitle_label.setText(s["note"])
            self.subtitle_label.setVisible(bool(s["note"]))
            self.pill.set_state(LEVELS.get(s["level"], s["level"]), s["level"] == "ok")
            m = s["mass"]
            self.tile.set_value("—" if m is None else f"{m / 1000:.2f} kg" if abs(m) >= 1000 else f"{m:.1f} g", dict(ROLES).get(s["role"]))
            lines = [s["why"]] if s["why"] else []
            if s.get("parts_left") is not None:
                lines.append(f"{s['parts_left']} parts left before it is empty")
            if s.get("per_part") is not None:
                price = settings.load_options().get("filament_price_per_kg") or 0
                lines.append(f"{s['per_part']:g} g lost for each part" + (f", {s['per_part'] * price / 1000:.3f} €" if price else ""))
            if not s["proved"]:
                lines.append("Not tried yet: it can neither pause a print nor let a series go on")
            self.note.setText("\n".join(tr(x) for x in lines))
            self.note.setVisible(bool(lines))

    class Editor(dialogs.Dialog):
        """Everything about a scale, except what it measures itself."""

        def __init__(self, parent, cells: list[str], s: dict | None):
            super().__init__(parent, "Settings of the scale" if s else "New scale", "scale", width=800, help="feature:scales")
            s = s or {"name": "", "note": "", "role": "parts", "cell": cells[0], "capacity_g": 1000, "error_low": None, "warn_low": None, "warn_high": None, "error_high": None,
                      "hold_s": 10, "on_warning": "notify", "on_error": "notify", "stall_min": 0, "stall_g": 2, "warn_pct": 5, "error_pct": 12}
            self.values = None
            grid = self.grid = QGridLayout()
            grid.setHorizontalSpacing(12)
            grid.setVerticalSpacing(8)
            grid.setColumnStretch(1, 1)
            grid.setColumnStretch(3, 1)
            self.fields: dict[str, object] = {}
            self._line(0, "name", "Name", s["name"], wide=True)
            self.role = self._choice(1, 0, "What it is for", ROLES, s["role"])
            self.cell = self._choice(1, 2, "Sensor", [(c, c.partition(" ")[2] or c) for c in cells], s["cell"], raw=True)
            grid.addWidget(label("Description"), 2, 0, Qt.AlignmentFlag.AlignTop)
            self.note = QPlainTextEdit(s["note"])
            self.note.setPlaceholderText("Free text: what is weighed, where the scale is…")
            self.note.setAccessibleName("Description")
            self.note.setFixedHeight(60)
            grid.addWidget(self.note, 2, 1, 1, 3)
            self._line(3, "capacity_g", "Capacity of the sensor", s["capacity_g"], "g")
            self._line(3, "hold_s", "Only after", s["hold_s"], "s", col=2, tip="How long a limit must be passed before anything is said")
            for r, c, key, text in ((4, 0, "error_low", "Error under"), (4, 2, "warn_low", "Warning under"), (5, 0, "warn_high", "Warning above"), (5, 2, "error_high", "Error above")):
                self._line(r, key, text, s[key], "g", col=c, tip="Empty = no limit")
            self.on_warning = self._choice(6, 0, "On a warning", ACTIONS, s["on_warning"])
            self.on_error = self._choice(6, 2, "On an error", ACTIONS, s["on_error"])
            self.only = {"pellets": [*self._line(7, "stall_min", "Stuck after", s["stall_min"], "min", tip="Minutes of extrusion without the hopper going down. 0 = not watched."),
                                     *self._line(7, "stall_g", "by less than", s["stall_g"], "g", col=2)],
                         "parts": [*self._line(8, "warn_pct", "Difference for a warning", s["warn_pct"], "%", tip="Distance between the mass of the part and the one of its G-code"),
                                   *self._line(8, "error_pct", "Difference that stops the series", s["error_pct"], "%", col=2, tip="Distance between the mass of the part and the one of its G-code")]}
            self.body.addLayout(grid)
            self.body.addWidget(label("A pause needs a calibrated scale, tried with a real mass. Until then, it only notifies.", "Muted", wrap=True))
            self.wrong = label("", "Strong", wrap=True)
            self.wrong.hide()
            self.body.addWidget(self.wrong)
            self.role.currentIndexChanged.connect(self._role)
            self._role()
            self.add_button("cancel", "Cancel", "outlined")
            self.add_button("save", "Save", "filled", default=True, closes=False, on_click=self.save)

        def _line(self, row, key, text, value, unit="", col=0, tip="", wide=False) -> list:
            name = label(text)
            box = QLineEdit("" if value is None else value if isinstance(value, str) else f"{value:g}" if abs(value) < 1e5 else f"{value:.0f}")
            box.setAccessibleName(text)
            for w in (name, box):
                if tip:
                    w.setToolTip(tip)
            self.grid.addWidget(name, row, col)
            self.fields[key] = box
            if not unit:
                self.grid.addWidget(box, row, col + 1, 1, 3 if wide else 1)
                return [name, box]
            holder = QWidget()
            line = QHBoxLayout(holder)
            line.setContentsMargins(0, 0, 0, 0)
            line.addWidget(box, 1)
            line.addWidget(label(unit, "Muted"))
            self.grid.addWidget(holder, row, col + 1)
            return [name, holder]

        def _choice(self, row, col, text, options, current, raw=False) -> Combo:
            self.grid.addWidget(label(text), row, col)
            box = Combo()
            box.setProperty("raw", raw)
            box.setAccessibleName(text)
            for key, name in options:
                box.addItem(name, key)
            box.setCurrentIndex(max(0, box.findData(current)))
            self.grid.addWidget(box, row, col + 1)
            return box

        def _role(self) -> None:
            for role, widgets in self.only.items():
                for w in widgets:
                    w.setVisible(self.role.currentData() == role)

        def say(self, text: str) -> None:
            self.wrong.setText(text)
            self.wrong.setVisible(bool(text))

        def save(self) -> None:
            try:
                v = {k: amount(box.text(), None if k in ("error_low", "warn_low", "warn_high", "error_high") else 0.0) for k, box in self.fields.items() if k != "name"}
            except ValueError as exc:
                self.say(str(exc))
                return
            self.values = {**v, "name": self.fields["name"].text(), "note": self.note.toPlainText(), "role": self.role.currentData(), "cell": self.cell.currentData(),
                           "on_warning": self.on_warning.currentData(), "on_error": self.on_error.currentData()}
            self.send(self.values, self._saved)

        def _saved(self, _r, error) -> None:
            if error is not None:
                self.say(str(error))
            else:
                self.result_key = "save"
                self.accept()

        send = staticmethod(lambda _values, _then: None)

    class Page(QWidget):
        message = Signal(str)

        def __init__(self):
            super().__init__()
            self.status: dict | None = None
            self.error = ""
            self.driver = self.guard = None
            self.waiting = False
            self.last_event: int | None = None
            self.drawn = 0.0
            self.cards: dict[str, ScaleCard] = {}
            root = QVBoxLayout(self)
            root.setContentsMargins(0, 0, 0, 0)
            root.setSpacing(0)
            bar = AppBar("Scales")
            self.pill = Pill("Not connected")
            bar.actions.addWidget(self.pill)
            self.add = Button("Add a scale", "plus", "filled")
            self.add.clicked.connect(lambda: self.edit(""))
            bar.actions.addWidget(self.add)
            root.addWidget(bar)
            inner = QWidget()
            col = QVBoxLayout(inner)
            col.setContentsMargins(24, 20, 24, 24)
            col.setSpacing(16)
            link = Card("CeleauGuard", "The service that reads the scales, on the printer itself: it goes on when this computer is off. Its key is shown by its installer.", "printer", help="feature:scales")
            row = QHBoxLayout()
            row.setSpacing(8)
            row.addWidget(label("Key of CeleauGuard"))
            self.key = QLineEdit()
            self.key.setEchoMode(QLineEdit.EchoMode.PasswordEchoOnEdit)
            self.key.setAccessibleName("Key of CeleauGuard")
            row.addWidget(self.key, 1)
            row.addWidget(label("Port"))
            self.port = QLineEdit(str(PORT))
            self.port.setFixedWidth(72)
            self.port.setAccessibleName("Port")
            row.addWidget(self.port)
            use = Button("Use", None, "outlined")
            use.clicked.connect(self.use_key)
            self.key.returnPressed.connect(self.use_key)
            row.addWidget(use)
            link.body.addLayout(row)
            self.about = label("", "Muted", wrap=True)
            link.body.addWidget(self.about)
            col.addWidget(link)

            self.series = Card("Series under way", "Each part is weighed before the next one. In doubt, the printer stays paused.", "sequence", help="feature:scales")
            self.series_pill = Pill("")
            self.series.trailing.addWidget(self.series_pill)
            row = QHBoxLayout()
            row.setSpacing(12)
            self.part, self.good, self.bad, self.mass = (MetricTile(i, t) for i, t in (("sequence", "Part"), ("check", "Good parts"), ("warning", "Doubtful parts"), ("scale", "Last part")))
            for t in (self.part, self.good, self.bad, self.mass):
                row.addWidget(t, 1)
            self.series.body.addLayout(row)
            self.said = label("", "Strong", wrap=True)
            self.series.body.addWidget(self.said)
            row = QHBoxLayout()
            row.setSpacing(8)
            self.again = Button("Weigh again", "restore", "outlined")
            self.again.clicked.connect(lambda: self.order("POST", "/api/series/again"))
            self.go_on = Button("The bed is empty, go on", None, "outlined")
            self.go_on.clicked.connect(self.accept_part)
            self.parts_btn = Button("Export the parts…", "save", "text")
            self.parts_btn.clicked.connect(self.export_parts)
            for b in (self.again, self.go_on, self.parts_btn):
                row.addWidget(b)
            row.addStretch(1)
            self.series.body.addLayout(row)
            self.camera = SwitchRow("The camera must agree too", "The plugin “Empty bed check” must then be on, and this application open: otherwise the printer stays paused.", False)
            self.camera.switch.clicked.connect(lambda: self.order("PUT", "/api/gate", {"camera": self.camera.isChecked()}))
            self.series.body.addWidget(self.camera)
            col.addWidget(self.series)
            self.list = QVBoxLayout()
            self.list.setSpacing(16)
            col.addLayout(self.list)
            self.empty = label("", "Muted", wrap=True)
            col.addWidget(self.empty)
            col.addStretch(1)
            area = QScrollArea()
            area.setWidgetResizable(True)
            area.setWidget(inner)
            root.addWidget(area, 1)
            self.timer = QTimer(self)
            self.timer.setInterval(EVERY_MS)
            self.timer.timeout.connect(self.tick)
            self.timer.start()
            self.show_all()

        # -------------------------------------------------------- connection
        @property
        def session(self):
            s = pages.now
            return s if s is not None and s.connected and s.link.kind == "moonraker" else None

        def showEvent(self, event) -> None:  # noqa: N802
            super().showEvent(event)
            self.drawn = 0.0
            self.tick()

        def use_key(self) -> None:
            s = self.session
            if s is None:
                self.message.emit("Connect a Klipper printer on the Printer page first")
                return
            port = self.port.text().strip()
            data[s.link.id] = {"key": self.key.text().strip(), "port": int(port) if port.isdigit() and 0 < int(port) < 65536 else PORT}
            try:
                extras.save(NAME, data)
            except OSError as exc:
                self.message.emit(str(exc))
            self.driver = None
            self.tick()

        def tick(self) -> None:
            s = self.session
            if s is None or s.driver is not self.driver:
                kept = data.get(s.link.id, {}) if s else {}
                self.driver, self.status, self.error, self.waiting, self.last_event, self.drawn = s.driver if s else None, None, "", False, None, 0.0
                self.guard = Guard(s.driver.host, int(kept.get("port") or PORT), str(kept["key"])) if kept.get("key") else None
                if not self.key.hasFocus():
                    self.key.setText(kept.get("key", ""))
                    self.port.setText(str(kept.get("port") or PORT))
                self.show_all()
            if s is None or self.guard is None or self.waiting:
                return
            self.waiting, guard = True, self.guard

            def then(status, error) -> None:
                if guard is not self.guard:
                    return
                self.waiting, self.error = False, "" if error is None else str(error)
                self.status = status
                if status is not None:
                    self._news(status.get("events") or [])
                self.show_all()
                if status is not None and self.isVisible() and time.time() - self.drawn > 30:
                    self.drawn = time.time()
                    for ident in list(self.cards):
                        self._history(ident)
            s.run(lambda _tick: guard.status(), then)

        def _news(self, events: list[dict]) -> None:
            """What happened since the last look is said once; what is older than this connection is not."""
            new = [e for e in events if self.last_event is not None and e["id"] > self.last_event]
            self.last_event = max([e["id"] for e in events] or [self.last_event or 0])
            for e in new[-3:]:
                tell(str(e["text"]))

        def _history(self, ident: str) -> None:
            s, guard = self.session, self.guard

            def then(found, error) -> None:
                if error is None and ident in self.cards:
                    scale = self.scale(ident) or {}
                    self.cards[ident].curve.show_points(found.get("masses") or [], [scale.get(k) for k in ("error_low", "warn_low", "warn_high", "error_high")])
            if s is not None and guard is not None:
                s.run(lambda _tick: guard.ask("GET", f"/api/scales/{ident}/history?hours=24"), then)

        # -------------------------------------------------------- what is shown
        def scale(self, ident: str) -> dict | None:
            return next((s for s in (self.status or {}).get("scales") or [] if s["id"] == ident), None)

        def free_cells(self, ident: str = "") -> list[str]:
            used = {s["cell"] for s in self.status["scales"] if s["id"] != ident}
            own = self.scale(ident)
            cells = [c for c in self.status["cells"] if c not in used]
            return cells if own is None or own["cell"] in cells else [own["cell"], *cells]

        def show_all(self) -> None:
            st = self.status
            self.pill.set_state("In service" if st else "Not connected", st is not None)
            self.add.setEnabled(st is not None)
            self.series.setVisible(st is not None)
            self.empty.setVisible(st is not None and not st["scales"])
            self.about.setText("Connect a Klipper printer on the Printer page first" if self.session is None else "Type the key of CeleauGuard" if self.guard is None
                               else self.error if self.error else "" if st is None else f"The printer does not answer CeleauGuard: {st['link']}" if st["link"]
                               else "The macro CELEAU_CHECK is not in printer.cfg: the scales are read, but a series does not wait for them" if not st["macro"] else "In service")
            scales = st["scales"] if st else []
            if [s["id"] for s in scales] != list(self.cards):
                while self.list.count():
                    w = self.list.takeAt(0).widget()
                    w.hide()
                    w.deleteLater()
                self.cards = {s["id"]: ScaleCard(self, s) for s in scales}
                for c in self.cards.values():
                    self.list.addWidget(c)
                self.drawn = 0.0
            for s in scales:
                self.cards[s["id"]].show_scale(s)
            if st is None:
                return
            self.empty.setText("No scale yet. Describe its sensor in printer.cfg with a [load_cell name] section, then add it here.")
            q = st["series"]
            on = q["state"] != "idle"
            self.series_pill.set_state(STATES.get(q["state"], "No series under way"), q["state"] in ("running", "weighing"))
            self.part.set_value(f"{q['part']}/{q['count']}" if on and q["part"] else "—")
            self.good.set_value(str(q["good"]))
            self.bad.set_value(str(q["doubtful"]))
            self.mass.set_value("—" if q["measured"] is None else f"{q['measured']:.1f} g", f"{q['expected']:.1f} g expected" if q["expected"] else None)
            self.said.setText(q["text"])
            self.said.setVisible(bool(q["text"]))
            self.again.setVisible(q["state"] == "stopped")
            self.go_on.setVisible(q["state"] in ("stopped", "camera"))
            if not self.camera.switch.isDown():
                self.camera.switch.setChecked(bool(st["gate"]["camera"]))

        # -------------------------------------------------------- orders
        def order(self, method: str, path: str, body: dict | None = None, then=None, timeout: float | None = None) -> None:
            s, guard = self.session, self.guard
            if s is None or guard is None:
                return

            def end(found, error) -> None:
                if then is not None:
                    then(found, error)
                elif error is not None:
                    dialogs.error(win, "Not done", str(error))
                self.tick()
            s.run(lambda _tick: guard.ask(method, path, body if body is not None else {} if method != "GET" else None, timeout), end)

        def accept_part(self) -> None:
            if dialogs.ask(win, "Go on with the series?", "The printer moves and prints at once on the bed. Go and look: a part left there can break the machine.",
                           [("no", "Cancel", "filled"), ("yes", "I looked, go on", "outlined")], "warning") == "yes":
                self.order("POST", "/api/series/accept")

        def edit(self, ident: str) -> None:
            if self.status is None:
                return
            cells, s = self.free_cells(ident), self.scale(ident)
            if not cells:
                dialogs.info(win, "New scale", "Every sensor of the printer is already used. Add a [load_cell name] section to printer.cfg for another one." if self.status["scales"]
                             else "No scale yet. Describe its sensor in printer.cfg with a [load_cell name] section, then add it here.")
                return
            dlg = Editor(win, cells, s)
            dlg.send = lambda values, then: self.order("PUT" if s else "POST", f"/api/scales/{ident}" if s else "/api/scales", values, then)
            if s:
                dlg.add_button("delete", "Delete this scale", "text", left=True)
            dlg.exec()
            self.drawn = 0.0
            if dlg.result_key == "delete" and dialogs.ask(win, "Delete this scale?", fill("{0}: its settings and its history are deleted from the printer.", s["name"]),
                                                          [("no", "Cancel", "outlined"), ("yes", "Delete", "filled")], "warning") == "yes":
                self.order("DELETE", f"/api/scales/{ident}")

        def tare(self, ident: str) -> None:
            def then(s, error) -> None:
                if error is not None:
                    dialogs.error(win, "Not done", str(error))
                else:
                    self.message.emit(fill("{0}: zero set, it trembles by {1} g", s["name"], f"{s['resolution_g']:g}"))
            self.order("POST", f"/api/scales/{ident}/tare", None, then)

        def calibrate(self, ident: str) -> None:
            dlg = dialogs.Dialog(win, "Calibrate the scale", "scale", width=520, help="feature:scales")
            said = label("", "Strong", wrap=True)
            path, steps = f"/api/scales/{ident}/calibrate", []

            def step(text: str, button: Button, body, after: str = "", box=None) -> None:
                dlg.body.addWidget(label(text, wrap=True))
                row = QHBoxLayout()
                if box is not None:
                    row.addWidget(box)
                    row.addWidget(label("g", "Muted"))
                row.addWidget(button)
                row.addStretch(1)
                dlg.body.addLayout(row)
                button.setAutoDefault(False)
                button.setEnabled(not steps)
                steps.append(button)
                mine = len(steps)

                def press() -> None:
                    try:
                        what = body()
                    except ValueError as exc:
                        said.setText(str(exc))
                        return
                    button.setEnabled(False)
                    said.setText("Klipper is measuring…")

                    def then(_r, error) -> None:
                        if error is not None:
                            said.setText(str(error))
                            button.setEnabled(True)
                            return
                        said.setText(after)
                        dlg.step = mine
                        if mine < len(steps):
                            steps[mine].setEnabled(True)
                    self.order("POST", path, what, then, 70)
                button.clicked.connect(press)
            mass = QLineEdit("")
            mass.setFixedWidth(110)
            mass.setPlaceholderText("Known mass")
            mass.setAccessibleName("Known mass")
            dlg.step = 0
            step("1. Take everything off the sensor, except what always stays on it.", Button("Nothing is on it", None, "outlined"), lambda: {"step": "start"})
            step("2. Put a known mass on it, close to its capacity.", Button("This mass is on it", None, "outlined"), lambda: {"step": "weigh", "grams": amount(mass.text(), 0.0)}, box=mass)
            step("3. Save: Klipper writes it in printer.cfg and restarts.", Button("Save and restart Klipper", None, "filled"), lambda: {"step": "save"},
                 "Done. Now set the zero with the empty bin, then try the scale.")
            dlg.body.addWidget(said)
            dlg.add_button("close", "Close", "outlined")
            dlg.steps, dlg.mass, dlg.said = steps, mass, said
            dlg.exec()
            if 0 < dlg.step < 3 or dlg.step == 0 and not steps[0].isEnabled():
                self.order("POST", path, {"step": "abort"}, lambda _r, _e: None)

        def attempt(self, ident: str) -> None:
            dlg = dialogs.Dialog(win, "Try the scale", "scale", width=480, help="feature:scales")
            dlg.body.addWidget(label("Put down a real part, or a mass that you know. If the mass is given, it is checked within 5 %.", "Muted", wrap=True))
            row = QHBoxLayout()
            mass = QLineEdit()
            mass.setPlaceholderText("Mass, if you know it")
            mass.setAccessibleName("Mass, if you know it")
            row.addWidget(mass, 1)
            row.addWidget(label("g", "Muted"))
            dlg.body.addLayout(row)
            start = Button("Start, then put it on the scale", None, "filled")
            start.setAutoDefault(False)
            dlg.body.addWidget(start)
            said = label("", "Strong", wrap=True)
            dlg.body.addWidget(said)
            dlg.add_button("close", "Close", "outlined")
            watch = QTimer(dlg)
            watch.setInterval(500)

            def look() -> None:
                t = (self.status or {}).get("trial") or {}
                if t.get("scale") == ident and t["state"] != "waiting" and not dlg.stale:
                    watch.stop()
                    start.setEnabled(True)
                    said.setText(f"Seen: {t['measured']:g} g. The scale can now act on a print." if t["state"] == "good" else f"Not good: {t['text']}")
                elif t.get("state") == "waiting":
                    dlg.stale = False

            def begin() -> None:
                try:
                    grams = amount(mass.text())
                except ValueError as exc:
                    said.setText(str(exc))
                    return
                start.setEnabled(False)
                dlg.stale = True                    # the result of an earlier trial may still be there

                def then(_r, error) -> None:
                    if error is not None:
                        said.setText(str(error))
                        start.setEnabled(True)
                    else:
                        said.setText("Put it on the scale now…")
                        watch.start()
                self.order("POST", f"/api/scales/{ident}/trial", {"grams": grams}, then)
            watch.timeout.connect(look)
            start.clicked.connect(begin)
            dlg.mass, dlg.start, dlg.said, dlg.stale = mass, start, said, True
            dlg.exec()
            watch.stop()

        # -------------------------------------------------------- exports
        def _write(self, name: str, text: str) -> None:
            path, _ = QFileDialog.getSaveFileName(win, "Export the history", str(Path.home() / f"{name}.csv"), "CSV (*.csv)")
            if path:
                try:
                    Path(path).write_text(text, encoding="utf-8-sig", newline="")
                    self.message.emit(f"{Path(path).name} saved")
                except OSError as exc:
                    dialogs.error(win, "Not saved", str(exc))

        def export(self, ident: str) -> None:
            from printers.net import safe_name
            s = self.scale(ident)

            def then(found, error) -> None:
                if error is not None:
                    dialogs.error(win, "Not done", str(error))
                elif s is not None:
                    self._write(safe_name(s["name"]), table([{"t": t, "mass_g": g} for t, g in found.get("masses") or []], ("mass_g",)))
            self.order("GET", f"/api/scales/{ident}/history?hours=1440", None, then)

        def export_parts(self) -> None:
            def then(found, error) -> None:
                if error is not None:
                    dialogs.error(win, "Not done", str(error))
                elif not found.get("parts"):
                    self.message.emit("No part was weighed yet")
                else:
                    self._write("parts", table(found["parts"], ("file", "part", "count", "expected", "measured", "result", "by", "note", "fed", "purge")))
            self.order("GET", "/api/parts?most=5000", None, then)

        def masses(self, then) -> bool:
            """Masses of the last series, for “Weigh the parts”. False without a scale."""
            if self.status is None:
                return False

            def end(found, error) -> None:
                rows = [p for p in (found or {}).get("parts") or [] if p["result"] in ("ok", "warning", "light", "heavy") and p["measured"]]
                last = [p for p in rows if p["file"] == rows[-1]["file"]] if rows else []
                then([p["measured"] for p in last], error)
            self.order("GET", "/api/parts?most=500", None, end)
            return True

    page = Page()
    win.add_page(page, "Scales", "scale")
    win.scales_page = page

    old_doubts = pages._doubts

    def doubts(s, slots, file=None) -> list[str]:
        """Not enough pellets for the whole series: said before the start, and nobody starts it alone."""
        out = old_doubts(s, slots, file)
        path = file or pages.file
        if s is page.session and page.status and path:
            hoppers = [x for x in page.status["scales"] if x["role"] == "pellets" and x["mass"] is not None]
            if hoppers:
                try:
                    need = needed(path)
                except OSError:
                    need = None
                held = sum(max(0.0, x["mass"] - max(0.0, x["error_low"] or 0.0)) for x in hoppers)
                if need is not None and need > held:
                    out.append(fill("{0} holds {1} g, this series needs about {2} g", ", ".join(x["name"] for x in hoppers), f"{held:.0f}", f"{need:.0f}"))
        return out
    pages._doubts = doubts
    return page
