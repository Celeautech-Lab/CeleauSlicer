"""Goes on with a print that stopped before its end, from a measured height."""

from __future__ import annotations

import re

TITLE = "Resume a failed print"
TIP = "From the height already printed, measured with a caliper: makes a G-code that goes on in place, or a plate with only the missing top, to glue. Menu More."
ASKED = "Own idea; power losses and filament run-outs are in every forum"
ORDER = 20
GROUP = "series"

FRENCH = """
Resume a failed print => Reprendre une impression ratée
From the height already printed, measured with a caliper: makes a G-code that goes on in place, or a plate with only the missing top, to glue. Menu More. => À partir de la hauteur déjà imprimée, mesurée au pied à coulisse : fait un G-code qui continue sur place, ou un plateau avec seulement le haut manquant, à coller. Menu Plus.
Resume a failed print… => Reprendre une impression ratée…
Height already printed => Hauteur déjà imprimée
Print the missing top, to glue => Imprimer le haut manquant, à coller
Go on in place: the printer still knows its position => Continuer sur place : l'imprimante connaît encore sa position
Go on in place: the position is lost (power cut) => Continuer sur place : la position est perdue (coupure de courant)
The safest way: the top is printed on its cut, on a free bed. => La façon la plus sûre : le haut est imprimé sur sa coupe, sur un plateau libre.
Only if the motors were never released nor the printer restarted since. The part must still hold firmly on the bed. => Seulement si les moteurs n'ont jamais été relâchés ni l'imprimante redémarrée depuis. La pièce doit encore tenir fermement au plateau.
Clean the nozzle, bring it by hand over the part until it just touches the top, then start the file: it takes this position as {0} mm, goes up, and homes X and Y only. If G28 X Y also moves Z down on your printer, do not use it. => Nettoyez la buse, amenez-la à la main au-dessus de la pièce jusqu'à effleurer le sommet, puis lancez le fichier : il prend cette position pour {0} mm, remonte, et ne fait l'origine que de X et Y. Si G28 X Y fait aussi descendre Z sur votre imprimante, ne l'utilisez pas.
Klipper needs enable_force_move in the section force_move of printer.cfg for that. => Klipper demande pour cela enable_force_move dans la section force_move de printer.cfg.
This printer homes at the top: the file homes it normally. => Cette imprimante fait ses origines en haut : le fichier les fait normalement.
Never tried yet on a real printer: stay next to it, ready to cut the power. => Jamais encore essayé sur une vraie imprimante : restez à côté, prêt à couper le courant.
Starts with layer {0} of {1}, from {2} to {3} mm. => Commence à la couche {0} sur {1}, de {2} à {3} mm.
Nothing is left to print above this height => Il ne reste rien à imprimer au-dessus de cette hauteur
In place, only with a single filament and one object after the other switched off => Sur place, seulement avec un seul filament et sans l'option « l'un après l'autre »
In place, not with Bambu Lab printers => Sur place, pas avec les imprimantes Bambu Lab
Save the G-code… => Enregistrer le G-code…
Make the plate => Faire le plateau
{0} top => {0} haut
top => haut
Save the rest of the print => Enregistrer la suite de l'impression
"""
AXIS = re.compile(r"([XYZEF])(-?\d*\.?\d+)")
KEPT = ("SET_PRESSURE_ADVANCE", "M900", "M572", "SET_VELOCITY_LIMIT", "M204", "M205", "M201", "M202", "M203")


def layers(gcode: str) -> list[tuple[int, float, float]]:
    """[(line, bottom, top)] of the layers of a complete G-code."""
    out, at = [], None
    for k, line in enumerate(gcode.splitlines()):
        if line == ";LAYER_CHANGE":
            at = [k, 0.0]
        elif at and line.startswith(";Z:"):
            at[1] = float(line[3:])
        elif at and line.startswith(";HEIGHT:"):
            out.append((at[0], round(at[1] - float(line[8:]), 4), at[1]))
            at = None
    return out


def first_layer(rows: list[tuple[int, float, float]], height: float) -> int | None:
    """Rank of the layer to print on this height; the caliper does not measure the exact layer."""
    for k, (_line, low, high) in enumerate(rows):
        if low >= height - (high - low) / 2:
            return k
    return None


def rest(gcode: str, height: float, config: dict, lost: bool) -> str:
    """The same G-code from the layer that comes on this height. ``lost``: the nozzle touches the top when the file starts."""
    import extras
    from slicer import schema  # noqa: F401
    lines, rows = gcode.splitlines(), layers(gcode)
    k = first_layer(rows, height)
    if k is None or k == 0:
        raise ValueError("Nothing is left to print above this height")
    begin = next(n for n, line in enumerate(lines) if line.startswith("; BODYSTART"))
    start, low, high = rows[k]
    keep, define, fan, hot, bed = {}, [], "M107", config["nozzle_temperature"], config["bed_temperature"]
    x = y = None
    pulled = float(config["retraction_length"])                    # the file starts with the filament retracted
    for line in lines[begin:start]:
        word = line.split(" ", 1)[0]
        if word in ("G0", "G1", "G2", "G3"):
            v = {a: float(b) for a, b in AXIS.findall(line)}
            x, y = v.get("X", x), v.get("Y", y)
            if "E" in v and (v["E"] < 0 or pulled > 0):
                pulled = max(0.0, pulled - v["E"])
        elif word in ("M106", "M107"):
            fan = line
        elif word in ("M104", "M109") and "S" in line:
            hot = float(line.split("S", 1)[1].split()[0])
        elif word in ("M140", "M190") and "S" in line:
            bed = float(line.split("S", 1)[1].split()[0])
        elif word in KEPT:
            keep[re.sub(r"[-\d.]+", "", line)] = line
        elif line.startswith("EXCLUDE_OBJECT_DEFINE"):
            define.append(line)
    top_home = bool(extras.closed(config))                         # round bed: a delta, whose origin is at the top
    speed = f"F{config['travel_speed'] * 60:.0f}"
    pull, out_speed = float(config["retraction_length"]), f"F{config['retraction_speed'] * 60:.0f}"
    head = [line for line in lines[:next((n for n, t in enumerate(lines) if t.startswith("; thumbnail")), begin)] if line.startswith(";") and "estimated printing time" not in line and "layers count" not in line]
    out = [*head, f"; resumed at {low:g} mm, layer {k + 1} of {len(rows)}", f"M140 S{bed:g}", f"M190 S{bed:g}", "G21", "G90", "M83"]
    if lost and top_home:
        out += ["G28"]
    elif lost:
        out += [f"SET_KINEMATIC_POSITION Z={low:.3f}" if config["gcode_flavor"] == "klipper" else f"G92 Z{low:.3f}", "G91", "G1 Z5 F300", "G90", "G28 X Y"]
    else:
        out += ["G91", "G1 Z5 F300", "G90"]
    up = f"{low + 5:.3f}"
    out += [f"M109 S{hot:g}", "G92 E0", f"G1 E{pull + 15:g} F120", f"G1 E-{pull:g} {out_speed}" if pull else "G92 E0", *define, *keep.values(), fan]
    if x is not None and y is not None:
        out += [f"G0 X{x:g} Y{y:g} {speed}"]
    if lost and top_home:
        out += [f"G0 Z{up} F600"]
    out += [f"G0 Z{high:.3f} F600", *([f"G1 E{pull - pulled:g} {out_speed}"] if pull > pulled else []), "; BODYSTART"]
    return "\n".join(out + lines[start:]) + "\n"


def window(win) -> None:
    import copy
    from pathlib import Path

    from PySide6.QtWidgets import QButtonGroup, QFileDialog, QRadioButton

    from slicer import engine
    from slicer.project import Item
    from ui import dialogs
    from ui.i18n import tr
    from ui.widgets import NumberBox, label
    ws = win.ws

    def run() -> None:
        plate = ws.plate
        parts = [i for i in plate.items if i.kind == "part"]
        if plate.gcode is None or not parts:
            win.snackbar.show_message("Slice the plate first")
            return
        c, rows = ws.project.plate_config(plate), layers(plate.gcode)
        tallest = max(float(ws.project.size(i)[2]) for i in parts)
        dlg = dialogs.Dialog(win, "Resume a failed print", "clock", width=560)
        dlg.body.addWidget(label("Height already printed", "Strong"))
        field = NumberBox()
        field.setRange(0.1, max(0.2, tallest))
        field.setDecimals(2)
        field.setSuffix(" mm")
        field.setValue(round(tallest / 2, 2))
        field.setAccessibleName("Height already printed")
        dlg.body.addWidget(field)
        why = "In place, not with Bambu Lab printers" if c["printer_model_id"] else (
            "In place, only with a single filament and one object after the other switched off" if len(ws.project.used_slots(plate)) > 1 or c.get("one_by_one") and sum(len(i.copies) for i in parts) > 1 else "")
        group, ways = QButtonGroup(dlg), {}
        for key, text in (("glue", "Print the missing top, to glue"), ("knows", "Go on in place: the printer still knows its position"), ("lost", "Go on in place: the position is lost (power cut)")):
            b = QRadioButton(text)
            b.setEnabled(key == "glue" or not why)
            group.addButton(b)
            dlg.body.addWidget(b)
            ways[key] = b
        ways["glue"].setChecked(True)
        said, more = label("", "Strong", wrap=True), label("", "Muted", wrap=True)
        dlg.body.addWidget(said)
        dlg.body.addWidget(more)
        dlg.add_button("cancel", "Cancel", "outlined")
        ok = dlg.add_button("ok", "Make the plate", "filled")

        def way() -> str:
            return next(k for k, b in ways.items() if b.isChecked())

        def look(*_a) -> None:
            import extras
            z, k, w = field.value(), first_layer(rows, field.value()), way()
            if w == "glue":
                said.setText("" if z < tallest - 0.05 else "Nothing is left to print above this height")
                lines = ["The safest way: the top is printed on its cut, on a free bed.", why]
            else:
                said.setText("Nothing is left to print above this height" if not k else f"Starts with layer {k + 1} of {len(rows)}, from {rows[k][1]:g} to {rows[k][2]:g} mm.")
                lines = ["Only if the motors were never released nor the printer restarted since. The part must still hold firmly on the bed."] if w == "knows" else (
                    ["This printer homes at the top: the file homes it normally."] if extras.closed(c) else
                    [f"Clean the nozzle, bring it by hand over the part until it just touches the top, then start the file: it takes this position as {rows[k][1] if k else z:g} mm, goes up, and homes X and Y only. "
                     "If G28 X Y also moves Z down on your printer, do not use it.", "Klipper needs enable_force_move in the section force_move of printer.cfg for that." if c["gcode_flavor"] == "klipper" else ""])
                lines.append("Never tried yet on a real printer: stay next to it, ready to cut the power.")
            more.setText("\n".join(tr(t) for t in lines if t))
            ok.setText(tr("Make the plate" if w == "glue" else "Save the G-code…"))
            ok.setEnabled(z < tallest - 0.05 if w == "glue" else bool(k))
        field.valueChanged.connect(look)
        group.buttonToggled.connect(look)
        look()
        dlg.field, dlg.ways, dlg.more, dlg.said = field, ways, more, said
        dlg.exec()
        if dlg.result_key != "ok":
            return
        z, w = field.value(), way()
        if w != "glue":
            text = rest(plate.gcode, z, c, w == "lost")
            name, _ = QFileDialog.getSaveFileName(win, tr("Save the rest of the print"), str(Path.home() / f"{plate.name} {z:g} mm.gcode"), "G-code (*.gcode)")
            if name:
                Path(name).write_text(text, encoding="utf-8", newline="\n")
            return
        new = ws.add_plate(tr(f"{plate.name} top"))
        new.overrides = dict(plate.overrides)
        for item in parts:
            tri = ws.project.geometry(item)
            if float(tri[:, :, 2].max()) <= z + 0.05:
                continue
            _low, up = engine.cut(tri, z)
            new.items.append(Item(item.name, ws.project.add_mesh(up), copies=copy.deepcopy(item.copies), overrides=dict(item.overrides), slot=item.slot, use=item.use, auto=dict(item.auto)))
        ws.project.arrange(new)
        ws.commit()
    win.prepare_page.add_tool("Resume a failed print…", run, TIP, group="plate")
    win.resume_print = run
