"""Round beds, and printers whose origin is not in the front left corner: deltas, FlashForge…"""

from __future__ import annotations

TITLE = "Round beds and other origins"
TIP = "Deltas, and machines whose 0, 0 is not in the front left corner of the bed, such as the FlashForge printers. In the settings of the printer, group Machine; read by itself in a file made for your printer."
ASKED = "Standard in every slicer. Without it, the G-code of a FlashForge Adventurer 5M would be half a bed away"
ORDER = 13
GROUP = "comfort"

_A = {"unit": "mm", "lo": -5000, "hi": 5000, "advanced": True}
SETTINGS = (("printer", "Printer", "Machine", [
    ("bed_round", "Round bed", False, {"tip": "Bed X and Bed Y are its diameter."}),
    ("bed_left", "X of the left edge of the bed", 0.0, {"tip": "In the coordinates of the printer. 0 for most of them; minus half the bed when 0, 0 is in the middle.", **_A}),
    ("bed_front", "Y of the front edge of the bed", 0.0, {"tip": "In the coordinates of the printer. 0 for most of them; minus half the bed when 0, 0 is in the middle.", **_A}),
]),)

FRENCH = """
Round beds and other origins => Plateaux ronds et autres origines
Deltas, and machines whose 0, 0 is not in the front left corner of the bed, such as the FlashForge printers. In the settings of the printer, group Machine; read by itself in a file made for your printer. => Deltas, et machines dont le 0, 0 n'est pas dans le coin avant gauche du plateau, comme les FlashForge. Dans les réglages de l'imprimante, groupe Machine ; lu tout seul dans un fichier fait pour votre imprimante.
Round bed => Plateau rond
Bed X and Bed Y are its diameter. => Plateau X et Plateau Y sont son diamètre.
X of the left edge of the bed => X du bord gauche du plateau
Y of the front edge of the bed => Y du bord avant du plateau
In the coordinates of the printer. 0 for most of them; minus half the bed when 0, 0 is in the middle. => Dans les coordonnées de l'imprimante. 0 pour la plupart ; moins la moitié du plateau quand le 0, 0 est au milieu.
Where is 0, 0 on the bed? => Où est le 0, 0 sur le plateau ?
In the front left corner => Dans le coin avant gauche
In the middle => Au milieu
In the middle for a delta and for most FlashForge printers. To check: after homing, send the head to X0 Y0 at Z50. => Au milieu pour une delta et pour la plupart des FlashForge. Pour vérifier : après la prise d'origine, envoyez la tête en X0 Y0 à Z50.
Round bed: the width and the depth must be the same => Plateau rond : la largeur et la profondeur doivent être égales
"""

STRIPS = 40


def corner(config: dict) -> tuple[float, float]:
    return float(config.get("bed_left", 0.0)), float(config.get("bed_front", 0.0))


def off_bed(config: dict, points) -> bool:
    """``points``: (n, 2), from the front left corner of the square around the bed."""
    if not config.get("bed_round"):
        return False
    import numpy as np
    r = np.array([config["bed_x"], config["bed_y"]], float) / 2
    return bool((np.hypot(*((np.asarray(points, float) - r) / r).T) > 1 + 1e-5).any())


def closed(config: dict) -> list[tuple[float, float, float, float]]:
    """What a round bed lacks of its square."""
    if not config.get("bed_round"):
        return []
    w, d, out = config["bed_x"], config["bed_y"], []
    for k in range(STRIPS):
        far = max(abs(2 * k / STRIPS - 1), abs(2 * (k + 1) / STRIPS - 1))          # the narrower side of the strip
        half = w / 2 * max(0.0, 1 - far * far) ** 0.5
        y0, y1 = d * k / STRIPS, d * (k + 1) / STRIPS
        out += [(0.0, y0, w / 2 - half, y1), (w / 2 + half, y0, w, y1)]
    return out


def problems(project, plate) -> list[str]:
    c = project.plate_config(plate)
    return ["Round bed: the width and the depth must be the same"] if c["bed_round"] and abs(c["bed_x"] - c["bed_y"]) > 0.01 else []


def describe(dlg) -> None:
    """Two questions more when a printer is described."""
    from PySide6.QtWidgets import QHBoxLayout
    from ui.widgets import Segmented, Switch, label
    dlg.more_rows.addWidget(label("Where is 0, 0 on the bed?", "Strong"))
    place = Segmented([("corner", "In the front left corner"), ("middle", "In the middle")], "corner")
    dlg.more_rows.addWidget(place)
    dlg.more_rows.addWidget(label("In the middle for a delta and for most FlashForge printers. To check: after homing, send the head to X0 Y0 at Z50.", "Muted", wrap=True))
    line = QHBoxLayout()
    line.addWidget(label("Round bed", "Strong"), 1)
    circle = Switch(False)
    circle.setAccessibleName("Round bed")
    line.addWidget(circle)
    dlg.more_rows.addLayout(line)
    circle.clicked.connect(lambda on: on and place._buttons["middle"].setChecked(True))
    read = {}

    def filled(values: dict) -> None:
        """A file was read: it may say more than the two choices."""
        read.clear()
        read.update({k: values.get(k, 0.0) for k in ("bed_left", "bed_front")})
        place._buttons["middle" if any(read.values()) else "corner"].setChecked(True)
        circle.setChecked(bool(values.get("bed_round")))

    def given(values: dict) -> dict:
        middle = place.value() == "middle"
        at = {"bed_left": -values["bed_x"] / 2, "bed_front": -values["bed_y"] / 2} if middle else {"bed_left": 0.0, "bed_front": 0.0}
        if read and middle == any(read.values()):
            at = dict(read)
        return {**at, "bed_round": circle.isChecked()}
    dlg.filled.append(filled)
    dlg.given.append(given)
    dlg.bed_place, dlg.bed_circle = place, circle
