"""What the head takes: a filament of any diameter, or pellets pushed by a screw."""

from __future__ import annotations

import math

TITLE = "Other filament diameters and pellet heads"
TIP = "Filament of 1.75 mm, 2.85 mm or any other diameter, or a screw fed with pellets, whose flow is counted in mm³ per unit of E. In the settings of the printer, with a calibration by weighing."
ASKED = "Own need; pellet printers in OrcaSlicer"
ORDER = 30
GROUP = "comfort"

LIKE_175 = 2.405                         # mm³ in 1 mm of filament of 1.75 mm
SETTINGS = (("printer", "Printer", "Feed", [
    ("feed", "The head takes", "filament", {"choices": (("filament", "Filament"), ("pellets", "Pellets, pushed by a screw"))}),
    ("feed_diameter", "Filament diameter", 0.0, {"unit": "mm", "lo": 0, "hi": 20,
     "tip": "Size the head was made for: 1.75, 2.85… A filament keeps its own measured diameter when it is within 10 % of it; otherwise this one is used. 0 = always the one of the filament."}),
    ("feed_volume", "Material per unit of E", LIKE_175, {"unit": "mm³", "lo": 0.01, "hi": 1000,
     "tip": "Pellets only: what the screw pushes when the firmware is told to extrude 1 mm. To measure with “Weigh what the head pushes…”. 2.405 = like a filament of 1.75 mm. 1 = the firmware counts in mm³."}),
]),)

FRENCH = """
Other filament diameters and pellet heads => Autres diamètres de filament et têtes à granulés
Filament of 1.75 mm, 2.85 mm or any other diameter, or a screw fed with pellets, whose flow is counted in mm³ per unit of E. In the settings of the printer, with a calibration by weighing. => Filament de 1,75 mm, de 2,85 mm ou de tout autre diamètre, ou vis alimentée en granulés, dont le débit se compte en mm³ par unité de E. Dans les réglages de l'imprimante, avec un étalonnage par pesée.
Feed => Alimentation
The head takes => La tête prend
Pellets, pushed by a screw => Des granulés, poussés par une vis
Filament diameter => Diamètre du filament
Size the head was made for: 1.75, 2.85… A filament keeps its own measured diameter when it is within 10 % of it; otherwise this one is used. 0 = always the one of the filament. => Taille pour laquelle la tête est faite : 1,75, 2,85… Un filament garde son propre diamètre mesuré s'il en est à moins de 10 % ; sinon celui-ci est utilisé. 0 = toujours celui du filament.
Material per unit of E => Matière par unité de E
Pellets only: what the screw pushes when the firmware is told to extrude 1 mm. To measure with “Weigh what the head pushes…”. 2.405 = like a filament of 1.75 mm. 1 = the firmware counts in mm³. => Granulés seulement : ce que la vis pousse quand on demande 1 mm au firmware. À mesurer avec « Peser ce que pousse la tête… ». 2,405 = comme un filament de 1,75 mm. 1 = le firmware compte en mm³.
What does the head take? => Que prend la tête ?
1.75 mm => 1,75 mm
2.85 mm => 2,85 mm
Another diameter => Autre diamètre
Pellets => Granulés
Diameter of the filament => Diamètre du filament
What the screw pushes for 1 mm of E. Keep 2.405 if you do not know: the firmware then counts as for a filament of 1.75 mm, and the first weighing corrects it. => Ce que la vis pousse pour 1 mm de E. Gardez 2,405 si vous ne savez pas : le firmware compte alors comme pour un filament de 1,75 mm, et la première pesée corrige.
Pellets: no retraction is set, because a screw does not pull the material back like a gear. Set it, and the early stop of the lines, with the test benches. => Granulés : aucune rétraction n'est réglée, car une vis ne tire pas la matière en arrière comme un engrenage. À régler avec les bancs d'essai, ainsi que l'arrêt anticipé des lignes.
Enter the diameter of the filament => Entrez le diamètre du filament
Enter the material per unit of E => Entrez la matière par unité de E
Pellets: {0} mm³ per unit of E, counted like a filament of {1} mm => Granulés : {0} mm³ par unité de E, comptés comme un filament de {1} mm
Filament of {0} mm, the one of the printer => Filament de {0} mm, celui de l'imprimante
Klipper: filament_diameter must be {0} in [extruder] => Klipper : filament_diameter doit valoir {0} dans [extruder]
Flow limited to {0} mm³/s by the material: made for usual filament heads, to raise to what your screw melts => Débit limité à {0} mm³/s par la matière : prévu pour les têtes à filament courantes, à monter à ce que votre vis fait fondre
{0}: its diameter of {1} mm is not the one of the printer ({2} mm), which is used => {0} : son diamètre de {1} mm n'est pas celui de l'imprimante ({2} mm), qui est utilisé
Weigh what the head pushes… => Peser ce que pousse la tête…
Compares what the head really pushes with what it was asked, from the weight of a test. => Compare ce que la tête pousse vraiment à ce qui lui a été demandé, d'après la pesée d'un essai.
Weigh what the head pushes => Peser ce que pousse la tête
Print the test file: the head pushes a first bit, pauses so that you take it away, then pushes the length asked in the air. Weigh that second part. => Imprimez le fichier d'essai : la tête pousse un premier bout, se met en pause pour que vous l'enleviez, puis pousse la longueur demandée dans le vide. Pesez cette deuxième partie.
Length asked (E) => Longueur demandée (E)
Flow of the test => Débit de l'essai
Density of the solid material => Masse volumique de la matière solide
Weighed => Masse pesée
The flow of a screw changes with its speed and its temperature: test near the flow of your prints, twice, and keep the average. => Le débit d'une vis change avec sa vitesse et sa température : essayez près du débit de vos impressions, deux fois, et gardez la moyenne.
Test near the flow of your prints: beyond what the head melts, the gear slips and the weight drops. => Essayez près du débit de vos impressions : au-delà de ce que la tête fait fondre, l'engrenage patine et la masse baisse.
1 unit of E pushes {0} mm³, {1} mm³ set now => 1 unité de E pousse {0} mm³, {1} mm³ réglés pour l'instant
The head pushes {0} % of what is asked. Klipper: multiply rotation_distance by {1}. Marlin: multiply the E steps per mm by {2}. => La tête pousse {0} % de ce qui est demandé. Klipper : multipliez rotation_distance par {1}. Marlin : multipliez les pas de E par mm par {2}.
More than 30 % away: check the length, the weight and the density first => Plus de 30 % d'écart : vérifiez d'abord la longueur, la masse et la masse volumique
About {0} g in {1} => Environ {0} g en {1}
Save the test file… => Enregistrer le fichier d'essai…
Save the test file => Enregistrer le fichier d'essai
Test file saved: {0} => Fichier d'essai enregistré : {0}
Use this value => Utiliser cette valeur
Material per unit of E: {0} mm³ => Matière par unité de E : {0} mm³
Fill in the four lines => Remplissez les quatre lignes
The weight must be above 0 => La masse doit être supérieure à 0
Enter numbers above 0 => Entrez des nombres supérieurs à 0
unit(s) => unité(s)
"""


def diameter(volume: float) -> float:
    """Filament whose unit of length holds this volume: all the rest of the slicer then counts as usual."""
    return math.sqrt(4 * volume / math.pi)


def area(d: float) -> float:
    return math.pi / 4 * d * d


def settled(config: dict) -> dict:
    own, made_for = config.get("filament_diameter", 1.75), config.get("feed_diameter", 0.0)
    if config.get("feed") == "pellets":
        return {**config, "filament_diameter": diameter(config.get("feed_volume", LIKE_175))}
    if made_for and abs(own - made_for) > 0.1 * made_for:
        return {**config, "filament_diameter": made_for}
    return config


def problems(project, plate) -> list[str]:
    machine, out = project.config["printer"], []
    made_for = machine.get("feed_diameter", 0.0)
    if machine.get("feed") != "pellets" and made_for:
        for s in sorted(project.used_slots(plate)) if project.extra else [0]:
            f = project.filaments[s]
            own = f["config"]["filament_diameter"]
            if own != 1.75 and abs(own - made_for) > 0.1 * made_for:          # 1.75: never filled in
                out.append(f"{f['preset']}: its diameter of {own:g} mm is not the one of the printer ({made_for:g} mm), which is used")
    return out


def facts(project, plate, result) -> list[str]:
    from slicer import profiles, schema
    if plate.external:
        return []
    c, out = project.plate_config(plate), []
    if c["feed"] == "pellets":
        out.append(f"Pellets: {c['feed_volume']:g} mm³ per unit of E, counted like a filament of {c['filament_diameter']:.4g} mm")
        usual = {schema.BY_KEY["max_volumetric_speed"].default, *(f["max_volumetric_speed"] for f in profiles.BUILTIN["filament"].values() if "max_volumetric_speed" in f)}
        if c["max_volumetric_speed"] in usual:
            out.append(f"Flow limited to {c['max_volumetric_speed']:g} mm³/s by the material: made for usual filament heads, to raise to what your screw melts")
    elif c["feed_diameter"] and c["filament_diameter"] != project.filaments[0]["config"]["filament_diameter"]:
        out.append(f"Filament of {c['filament_diameter']:g} mm, the one of the printer")
    if c["gcode_flavor"] == "klipper" and abs(c["filament_diameter"] - 1.75) > 0.1:
        out.append(f"Klipper: filament_diameter must be {c['filament_diameter']:.4g} in [extruder]")
    return out


# ---------------------------------------------------------------- calibration
def weighed(asked: float, grams: float, density: float) -> float:
    """mm³ really pushed for each unit of E asked."""
    if not (asked > 0 and grams > 0 and density > 0):
        raise ValueError("The weight must be above 0")
    return grams / density * 1000 / asked


def test_file(config: dict, asked: float, flow: float) -> str:
    """Pushes ``asked`` units of E in the air at ``flow`` mm³/s, after a first bit to take away."""
    from slicer import schema
    import extras
    unit = area(config["filament_diameter"])
    if not (asked > 0 and flow > 0):
        raise ValueError("Enter numbers above 0")
    speed, left, front = max(1.0, flow / unit * 60), *extras.corner(config)
    hot, high = config["nozzle_temperature"], min(120.0, 0.5 * config["bed_z"])

    def push(length: float) -> list[str]:
        """In bits: Klipper refuses more than 50 mm at once when nothing else moves."""
        whole, rest = divmod(round(length, 3), 40)
        return [f"G1 E40 F{speed:.0f}"] * int(whole) + ([f"G1 E{rest:.3f} F{speed:.0f}"] if rest > 1e-3 else [])
    return "\n".join([
        f"; {asked:g} mm of E at {flow:g} mm3/s, to weigh", "G21", "G90", "M83", "G28", f"G1 Z{high:.0f} F600",
        f"G1 X{left + config['bed_x'] / 2:.1f} Y{front + config['bed_y'] / 2:.1f} F3000", f"M104 S{hot}", f"M109 S{hot}", "G92 E0",
        *push(max(10.0, 0.1 * asked)), "M400", schema.pause(config), "G92 E0", *push(asked), "M400", "M104 S0", "M84"]) + "\n"


def describe(dlg) -> None:
    """What the head takes, when a printer is described."""
    from PySide6.QtWidgets import QHBoxLayout, QWidget
    from ui.planning_page import number_field, parse_number
    from ui.widgets import Segmented, label
    dlg.more_rows.addWidget(label("What does the head take?", "Strong"))
    kind = Segmented([("1.75", "1.75 mm"), ("2.85", "2.85 mm"), ("other", "Another diameter"), ("pellets", "Pellets")], "1.75")
    dlg.more_rows.addWidget(kind)
    rows, fields = {}, {}
    for key, text, unit, value, tip in (
            ("other", "Diameter of the filament", "mm", None, ""),
            ("pellets", "Material per unit of E", "mm³", LIKE_175,
             "What the screw pushes for 1 mm of E. Keep 2.405 if you do not know: the firmware then counts as for a filament of 1.75 mm, and the first weighing corrects it.")):
        line = QWidget()
        row = QHBoxLayout(line)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(label(text, "Strong"), 1)
        fields[key] = number_field(value, "")
        fields[key].setAccessibleName(text)
        row.addWidget(fields[key])
        row.addWidget(label(unit, "Muted"))
        dlg.more_rows.addWidget(line)
        rows[key] = [line]
        if tip:
            for t in (tip, "Pellets: no retraction is set, because a screw does not pull the material back like a gear. Set it, and the early stop of the lines, with the test benches."):
                rows[key].append(label(t, "Muted", wrap=True))
                dlg.more_rows.addWidget(rows[key][-1])
    read = []

    def show(_key=None) -> None:
        for key, parts in rows.items():
            for w in parts:
                w.setVisible(kind.value() == key)
        if kind.value() == "pellets":
            dlg.drive._buttons["direct"].setChecked(True)
    kind.changed.connect(show)

    def filled(values: dict) -> None:
        read.append(True)
        d = values.get("feed_diameter", 1.75)
        key = "pellets" if values.get("feed") == "pellets" else next((k for k in ("1.75", "2.85") if abs(d - float(k)) < 0.1 * float(k)), "other")
        kind._buttons[key].setChecked(True)
        if key == "pellets":
            fields[key].setText(f"{values['feed_volume']:g}")
        elif key == "other":
            fields[key].setText(f"{d:g}")
        show()

    def given(_values: dict) -> dict:
        from slicer import schema
        key = kind.value()
        if key == "pellets":
            try:
                volume = schema.coerce("feed_volume", parse_number(fields[key].text()))
            except ValueError:
                raise ValueError("Enter the material per unit of E") from None
            return {"feed": "pellets", "feed_volume": volume, "feed_diameter": 0.0, **({} if read else {"retraction_length": 0.0})}
        try:
            d = schema.coerce("feed_diameter", float(key) if key != "other" else parse_number(fields[key].text()))
            if d < 0.5:
                raise ValueError
        except ValueError:
            raise ValueError("Enter the diameter of the filament") from None
        return {"feed": "filament", "feed_diameter": d}
    dlg.filled.append(filled)
    dlg.given.append(given)
    dlg.fed, dlg.fed_fields = kind, fields
    show()


def window(win) -> None:
    from pathlib import Path

    from PySide6.QtWidgets import QFileDialog, QGridLayout

    import gcode_meta
    from ui import dialogs
    from ui.i18n import tr
    from ui.planning_page import number_field, parse_number
    from ui.widgets import label
    ws = win.ws

    def open_() -> None:
        c = settled({**ws.project.config["printer"], **ws.project.filaments[0]["config"]})
        screw, unit = c["feed"] == "pellets", area(c["filament_diameter"])
        dlg = dialogs.Dialog(win, "Weigh what the head pushes", "bench", width=580)
        dlg.body.addWidget(label("Print the test file: the head pushes a first bit, pauses so that you take it away, then pushes the length asked in the air. Weigh that second part.", "Muted", wrap=True))
        grid, fields = QGridLayout(), {}
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(8)
        flow = (c["max_volumetric_speed"] or 11.0) * 0.6
        for r, (key, text, value, sign) in enumerate((("asked", "Length asked (E)", float(f"{min(20000, max(4000, 300 * flow)) / unit:.2g}"), "mm"), ("flow", "Flow of the test", round(flow, 1), "mm³/s"),
                                                      ("density", "Density of the solid material", c["filament_density"], "g/cm³"), ("grams", "Weighed", None, "g"))):
            fields[key] = number_field(value, "")
            fields[key].setAccessibleName(text)
            grid.addWidget(label(text, "Strong"), r, 0)
            grid.addWidget(fields[key], r, 1)
            grid.addWidget(label(sign, "Muted"), r, 2)
        grid.setColumnStretch(0, 1)
        dlg.body.addLayout(grid)
        dlg.body.addWidget(label("The flow of a screw changes with its speed and its temperature: test near the flow of your prints, twice, and keep the average." if screw else
                                 "Test near the flow of your prints: beyond what the head melts, the gear slips and the weight drops.", "Muted", wrap=True))
        answer = label("", "Strong", wrap=True)
        dlg.body.addWidget(answer)

        def number(key: str) -> float:
            try:
                v = parse_number(fields[key].text())
            except ValueError:
                v = None
            if not v or not 0 < v < 1e9:
                raise ValueError("Enter numbers above 0")
            return v

        def save() -> None:
            try:
                text = test_file({**ws.project.config["process"], **c}, number("asked"), number("flow"))
            except ValueError as exc:
                answer.setText(str(exc))
                return
            name, _ = QFileDialog.getSaveFileName(dlg, "Save the test file", str(Path.home() / "flow-test.gcode"), "G-code (*.gcode)")
            if name:
                try:
                    Path(name).write_text(text, encoding="utf-8", newline="\n")
                    answer.setText(f"Test file saved: {Path(name).name}")
                except OSError as exc:
                    answer.setText(str(exc))
        dlg.add_button("close", "Close", "outlined")
        dlg.add_button("file", "Save the test file…", "outlined", closes=False, on_click=save)
        use = dlg.add_button("use", "Use this value", "filled", "check") if screw else None

        def count() -> None:
            found = None
            if fields["grams"].text().strip():
                try:
                    found = weighed(number("asked"), number("grams"), number("density"))
                    share = found / unit
                    lines = [f"1 unit of E pushes {found:.4g} mm³, {c['feed_volume']:g} mm³ set now" if screw else
                             f"The head pushes {100 * share:.1f} % of what is asked. Klipper: multiply rotation_distance by {share:.4f}. Marlin: multiply the E steps per mm by {1 / share:.4f}."]
                    if not screw and not 0.7 <= share <= 1.3:
                        lines.append("More than 30 % away: check the length, the weight and the density first")
                    answer.setText("\n".join(tr(t) for t in lines))
                except ValueError as exc:
                    answer.setText(str(exc))
            else:
                try:
                    volume = number("asked") * unit
                    answer.setText(f"About {volume * number('density') / 1000:.1f} g in {gcode_meta.format_duration(1.1 * volume / number('flow'))}")
                except ValueError as exc:
                    answer.setText(str(exc))
            if use is not None:
                use.setEnabled(found is not None and 0.01 <= found <= 1000)
            dlg.found = found
        for f in fields.values():
            f.textChanged.connect(count)
        dlg.fields, dlg.answer, dlg.save_file = fields, answer, save
        count()
        dlg.exec()
        if use is not None and dlg.result_key == "use" and dlg.found:
            ws.set_value("series", "feed_volume", round(dlg.found, 4))
            win.snackbar.show_message(f"Material per unit of E: {dlg.found:.4g} mm³")
    entry = win.prepare_page.add_tool("Weigh what the head pushes…", open_, "Compares what the head really pushes with what it was asked, from the weight of a test.")

    def suits() -> None:                        # an ordinary filament has the calibration of its flow ratio
        c = settled({**ws.project.config["printer"], **ws.project.filaments[0]["config"]})
        entry.setVisible(c["feed"] == "pellets" or abs(c["filament_diameter"] - 1.75) > 0.1)
    ws.changed.connect(suits)
    suits()
    win.weigh_flow = open_
