"""Ejection by the print head: the bed cools, then the nozzle comes down behind the parts and pushes them off the front.

Many small farms work this way, without any added hardware. It also uses the head as a ram: every value below has to be
tried on the machine, cold and without a part first. The text is a transition like the others: it can be read and changed.
"""

from __future__ import annotations

from dataclasses import dataclass

TITLE = "Ejection by the print head"
TIP = "Writes the transition that cools the bed, then pushes the parts off the front with the nozzle: a series without a belt nor any added hardware, on a Bambu Lab, a Prusa or a Klipper. Menu More. To try cold and without a part first."
ASKED = "Print farms: scripts for the A1, A1 mini and P1S shared by their users"
ORDER = 17
GROUP = "series"
PLUGIN = True

FRENCH = """
Ejection by the print head => Éjection par la tête d'impression
Writes the transition that cools the bed, then pushes the parts off the front with the nozzle: a series without a belt nor any added hardware, on a Bambu Lab, a Prusa or a Klipper. Menu More. To try cold and without a part first. => Écrit la transition qui refroidit le plateau, puis pousse les pièces vers l'avant avec la buse : une série sans tapis ni matériel ajouté, sur une Bambu Lab, une Prusa ou une Klipper. Menu Plus. À essayer d'abord à froid et sans pièce.
Eject with the print head… => Éjecter avec la tête…
The head is used as a ram. Try the text cold, without a part, a hand on the power switch, then with one small part. Nothing may stand in front of the bed: no clip, no door, and room for the parts to fall. It has never run on your machine. => La tête sert de bélier. Essayez le texte à froid, sans pièce, la main sur l'interrupteur, puis avec une seule petite pièce. Rien ne doit gêner devant le plateau : ni pince, ni porte, et de la place pour que les pièces tombent. Il n'a jamais tourné sur votre machine.
Height of the push => Hauteur de la poussée
Low, but above the leftovers of the skirt. The parts must be at least 2 mm higher. => Basse, mais au-dessus des restes de jupe. Les pièces doivent faire au moins 2 mm de plus.
Distance between two passes => Distance entre deux passages
The whole width of the bed is swept. Smaller than your narrowest part. => Toute la largeur du plateau est balayée. Plus petite que votre pièce la plus étroite.
Speed of the push => Vitesse de la poussée
Slow: a part that holds must stop the motor, not break something. => Lente : une pièce qui tient doit bloquer le moteur, pas casser quelque chose.
Extra wait once cold => Attente en plus une fois froid
Nozzle while it pushes => Buse pendant la poussée
Cool enough not to ooze nor melt the part. => Assez froide pour ne pas couler ni faire fondre la pièce.
Home X and Y afterwards => Refaire l'origine de X et Y après
In case the push made a motor lose steps. => Au cas où la poussée aurait fait perdre des pas à un moteur.
Use this transition => Utiliser cette transition
Copy => Copier
Copied => Copié
Ejection by the head: {0} => Éjection par la tête : {0}
the skirt is too thin to be pushed, it would stay under the next part: turn it off (Support tab) => la jupe est trop fine pour être poussée, elle resterait sous la pièce suivante : supprimez-la (onglet Support)
{0} is only {1} mm high, the nozzle pushes at {2} mm => {0} ne fait que {1} mm de haut, la buse pousse à {2} mm
no room behind {0}: the head comes down there, it needs {1} mm => pas de place derrière {0} : la tête descend là, il lui faut {1} mm
{0} is {1} mm wide, less than the {2} mm between two passes => {0} fait {1} mm de large, moins que les {2} mm entre deux passages
Enter numbers => Entrez des nombres
on a round bed, the passes near the edges would leave the bed: this ejection is not made for it => sur un plateau rond, les passages près des bords sortiraient du plateau : cette éjection n'est pas faite pour lui
To print in series without a belt => Pour imprimer en série sans tapis
"""


def suits(seen: dict) -> str | None:
    return "To print in series without a belt" if seen["series"] and not seen["config"]["eject_enable"] else None


PRESET = "Ejection by the head"
MARK = "; pushed off by the print head"

@dataclass
class Push:
    height: float = 2.0         # mm above the bed
    step: float = 20.0          # mm between two passes
    speed: float = 25.0         # mm/s
    wait: float = 0.0           # min, once the bed is cold
    nozzle: float = 140.0       # °C
    home: bool = True

def lanes(width: float, step: float, edge: float = 5.0) -> list[float]:
    """X of the passes, from the middle outwards."""
    room = width - 2 * edge
    n = max(1, int(room // max(1.0, step)) + 1)
    first = width / 2 - (n - 1) * step / 2
    return sorted((round(first + k * step, 1) for k in range(n)), key=lambda x: (abs(x - width / 2), x))

def transition(printer: dict, p: Push) -> str:
    """The G-code between two parts. The body before ends at the top of the part, the next one heats everything again."""
    import extras
    x, y, (left, near) = printer["bed_x"], printer["bed_y"], extras.corner(printer)
    klipper, bambu = printer["gcode_flavor"] == "klipper", printer["printer_model"].startswith("Bambu")
    back, front = near + y - 1.0, near + 1.0
    push, travel = round(p.speed * 60), 6000
    out = [f"{MARK} at Z{p.height:g}", "; generated by CeleauSlicer: try it cold and without a part first", "G91", "G1 Z10 F600", "G90", f"M104 S{p.nozzle:g}",
           f"G1 X{left + x / 2:g} Y{back:g} F{travel}", "M106 S255"]
    if klipper:
        out += ["M140 S0", "TEMPERATURE_WAIT SENSOR=heater_bed MAXIMUM={RELEASE_TEMP}"]
    else:
        # Marlin gives up when the bed cools slowly: asked several times. Bambu Lab waits with S, not with R.
        out += ["M140 S{RELEASE_TEMP}"] + [f"M190 {'S' if bambu else 'R'}{{RELEASE_TEMP}}"] * 10
    if p.wait > 0:
        out.append(f"G4 P{round(p.wait * 60000)}")
    out += ["M400", "M107", f"{'TEMPERATURE_WAIT SENSOR=extruder MAXIMUM=' if klipper else 'M109 S' if bambu else 'M109 R'}{p.nozzle + (5 if klipper else 0):g}"]
    first = True
    for lane in lanes(x, p.step):
        out.append(f"G1 X{left + lane:g} Y{back:g} F{travel}")
        if first:
            out.append(f"G1 Z{p.height:g} F600")
            first = False
        out += [f"G1 Y{front:g} F{push}", f"G1 Y{back:g} F{travel}"]
    out += ["G1 Z10 F600"]
    if p.home:
        out.append("G28 X Y")
    return "\n".join(out + ["G90", "G92 E0"])

def height_in(text: str) -> float | None:
    for line in text.splitlines():
        if line.startswith(MARK):
            try:
                return float(line.rsplit("Z", 1)[1])
            except ValueError:
                return None
    return None

def step_in(text: str) -> float:
    """Distance between the passes that the text really makes."""
    xs = sorted({float(t[1:]) for line in text.splitlines() if line.startswith("G1 X") for t in line.split()[1:] if t[0] == "X"})
    gaps = [b - a for a, b in zip(xs, xs[1:]) if b - a > 0.05]
    return max(gaps, default=0.0)

def checks(project, text: str) -> list[str]:
    """What would go wrong with the plates of this series."""
    z = height_in(text)
    if z is None:
        return []
    import extras
    out, step = [], step_in(text)
    if extras.closed(project.config["printer"]):
        out.append("on a round bed, the passes near the edges would leave the bed: this ejection is not made for it")
    for plate in project.plates:
        if not plate.count or plate.external:
            continue
        cfg = project.plate_config(plate)
        if cfg["skirt_loops"] > 0:
            out.append("the skirt is too thin to be pushed, it would stay under the next part: turn it off (Support tab)")
        room = cfg.get("head_radius") or 0.0
        for item in plate.items:
            if item.kind != "part":
                continue
            w, d, h = (float(v) for v in project.size(item))
            if h < z + 2:
                out.append(f"{item.name} is only {h:.1f} mm high, the nozzle pushes at {z:g} mm")
            if w < step:
                out.append(f"{item.name} is {w:.1f} mm wide, less than the {step:g} mm between two passes")
            need = max(3.0, room)
            if any(cfg["bed_y"] - 1.0 - (y + d / 2) < need for _x, y in item.copies):
                out.append(f"no room behind {item.name}: the head comes down there, it needs {need:g} mm")
    return list(dict.fromkeys(out))

def window(win):
    import extras
    import gcode_meta
    from dataclasses import asdict
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLineEdit, QPlainTextEdit, QVBoxLayout
    from ui import dialogs, theme
    from ui.widgets import SwitchRow, label
    ws = win.ws

    def open_() -> None:
        if not win.need_printer():
            return
        try:
            push = Push(**extras.load("push_off"))
        except TypeError:
            push = Push()
        printer = ws.project.config["printer"]
        dlg = dialogs.Dialog(win, "Ejection by the print head", "transition", width=900)
        dlg.body.addWidget(label("The head is used as a ram. Try the text cold, without a part, a hand on the power switch, then with one small part. Nothing may stand in front of the bed: "
                                 "no clip, no door, and room for the parts to fall. It has never run on your machine.", "Strong", wrap=True))
        row = QHBoxLayout()
        row.setSpacing(16)
        left = QVBoxLayout()
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(8)
        fields = {}
        for r, (key, title, unit, tip) in enumerate((
                ("height", "Height of the push", "mm", "Low, but above the leftovers of the skirt. The parts must be at least 2 mm higher."),
                ("step", "Distance between two passes", "mm", "The whole width of the bed is swept. Smaller than your narrowest part."),
                ("speed", "Speed of the push", "mm/s", "Slow: a part that holds must stop the motor, not break something."),
                ("wait", "Extra wait once cold", "min", ""), ("nozzle", "Nozzle while it pushes", "°C", "Cool enough not to ooze nor melt the part."))):
            name = label(title, "Strong", wrap=True)
            f = QLineEdit(f"{getattr(push, key):g}")
            f.setFixedWidth(80)
            f.setAlignment(Qt.AlignmentFlag.AlignRight)
            f.setAccessibleName(title)
            for w in (name, f):
                w.setToolTip(tip)
            grid.addWidget(name, r, 0)
            grid.addWidget(f, r, 1)
            grid.addWidget(label(unit, "CardSubtitle"), r, 2)
            fields[key] = f
        left.addLayout(grid)
        home = SwitchRow("Home X and Y afterwards", "In case the push made a motor lose steps.", push.home)
        left.addWidget(home)
        state = label("", "Muted", wrap=True)
        left.addWidget(state)
        left.addStretch(1)
        row.addLayout(left, 2)
        text = QPlainTextEdit()
        text.setReadOnly(True)
        text.setFont(theme.mono_font(12))
        text.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        text.setAccessibleName("Transition G-code")
        text.setMinimumHeight(380)
        row.addWidget(text, 3)
        dlg.body.addLayout(row, 1)
        limits = {"height": (0.4, 50.0), "step": (3.0, 200.0), "speed": (2.0, 100.0), "wait": (0.0, 120.0), "nozzle": (0.0, 200.0)}

        def read() -> Push:
            values = {k: min(max(float(f.text().replace(",", ".")), limits[k][0]), limits[k][1]) for k, f in fields.items()}
            return Push(home=home.isChecked(), **values)

        def refresh(*_a) -> None:
            try:
                text.setPlainText(transition(printer, read()))
            except ValueError:
                state.setText("Enter numbers")
                return
            state.setText("\n".join(f"Ejection by the head: {t}" for t in checks(ws.project, text.toPlainText())))
        for f in fields.values():
            f.editingFinished.connect(refresh)
        home.switch.toggled.connect(refresh)
        refresh()
        dlg.text, dlg.state, dlg.fields = text, state, fields
        dlg.add_button("cancel", "Cancel", "text")
        dlg.add_button("copy", "Copy", "outlined", closes=False, on_click=lambda: (QGuiApplication.clipboard().setText(text.toPlainText()), state.setText("Copied")))
        dlg.add_button("use", "Use this transition", "filled")
        dlg.exec()
        if dlg.result_key != "use":
            return
        try:
            push = read()
            extras.save("push_off", asdict(push))
        except (ValueError, OSError):
            return
        if win.transition_page.use_block(PRESET, transition(printer, push)):
            win.go(win.transition_page)
            win.sidebar.buttons[win.stack.indexOf(win.transition_page)].setChecked(True)
    win.prepare_page.add_tool("Eject with the print head…", open_, TIP, group="plate")
    win.push_assistant = open_
    before = win.sequence_page.more_warnings
    win.sequence_page.more_warnings = lambda: before() + [gcode_meta.CompatWarning("Ejection by the print head", f"Ejection by the head: {t}")
                                                          for t in checks(ws.project, win.current_transition()[1])]
