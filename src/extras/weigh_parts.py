"""Weighs the printed parts: flow ratio of the filament, and drift along a series."""

from __future__ import annotations

TITLE = "Weigh the parts"
TIP = "Compares the mass of printed parts with the predicted one: corrects the flow ratio, and shows a drift or a bad part in a series. Menu More."
ASKED = "Own idea: a kitchen scale of 0.01 g tells what the eye does not see"
ORDER = 6
GROUP = "series"
PLUGIN = True

FAR = 0.03                  # a part that far from the median is pointed out
PLAUSIBLE = 0.15            # a larger difference is not a matter of flow ratio
NOT_PART = ("Support", "Support interface", "Skirt / brim", "Purge tower", "Travel", "Retraction", "Prime")

FRENCH = """
Weigh the parts => Peser les pièces
Compares the mass of printed parts with the predicted one: corrects the flow ratio, and shows a drift or a bad part in a series. Menu More. => Compare la masse des pièces imprimées avec celle prévue : corrige le débit, et montre une dérive ou une pièce ratée dans une série. Menu Plus.
Weigh the parts… => Peser les pièces…
Slice the plate first => Tranchez d'abord le plateau
Several filaments: a mass does not say which one is wrong => Plusieurs filaments : une masse ne dit pas lequel est en cause
Predicted without supports nor brim: {0} g for the {1} parts of the plate, {2} g each. => Prévu sans supports ni bordure : {0} g pour les {1} pièces du plateau, {2} g chacune.
Predicted without supports nor brim: {0} g. => Prévu sans supports ni bordure : {0} g.
Masses, in the order of printing (g) => Masses, dans l'ordre d'impression (g)
Each mass is one part => Chaque masse est une pièce
Each mass is the whole plate => Chaque masse est tout le plateau
Mean {0} g, {1} % from the prediction. => Moyenne {0} g, {1} % par rapport à la prévision.
Flow ratio: {0} now, {1} from these masses. => Débit : {0} maintenant, {1} d'après ces masses.
More than {0} % away: not a matter of flow ratio. Check the density of the filament, a partial clog, or that the settings are those of the print. => Plus de {0} % d'écart : ce n'est pas une question de débit. Vérifiez la densité du filament, un bouchage partiel, ou que les réglages sont bien ceux de l'impression.
Spread {0} %, drift {1} % from the first part to the last. => Dispersion {0} %, dérive {1} % de la première pièce à la dernière.
Part {0}: {1} % from the others, look at it. => Pièce {0} : {1} % par rapport aux autres, regardez-la.
The parts get lighter: a clog, a slipping gear or a cooler nozzle. => Les pièces s'allègent : bouchage, pignon qui patine ou buse plus froide.
The parts get heavier: the filament is thicker or the nozzle is worn. => Les pièces s'alourdissent : filament plus épais ou buse usée.
Read from the scale => Lire la balance
Last series weighed by the printer. Its supports and its brim, weighed with the part, are taken off. => Dernière série pesée par l'imprimante. Ses supports et sa bordure, pesés avec la pièce, sont retirés.
No part was weighed yet => Aucune pièce n'a encore été pesée
Use this flow ratio => Utiliser ce débit
The density must be right: 1 % of error on it is 1 % on the flow ratio. Weigh solid parts of 20 g or more. => La densité doit être juste : 1 % d'erreur dessus fait 1 % sur le débit. Pesez des pièces pleines de 20 g ou plus.
"""


def predicted(project, plate, result) -> float:
    """Mass of the parts of a plate when their lines have the volume that the model asks (a flow ratio of 1 on a perfect machine), in grams."""
    c = project.plate_config(plate)
    return sum(v for role, v in result.volumes.items() if role not in NOT_PART) * c["filament_density"] / 1000 / c["flow_ratio"]


def beside(project, plate, result) -> float:
    """What leaves the bed with the parts and is not one of them: supports, skirt or brim, in grams."""
    c = project.plate_config(plate)
    return sum(result.volumes.get(role, 0.0) for role in NOT_PART[:4]) * c["filament_density"] / 1000


def parse(text: str) -> list[float]:
    out = []
    for word in str(text).replace(", ", " ").replace(";", " ").split():
        try:
            v = float(word.strip(",").replace(",", "."))
        except ValueError:
            continue
        if 0 < v < 1e6:
            out.append(v)
    return out


def study(masses: list[float]) -> dict:
    """Mean, spread, drift from the first to the last one, and the odd parts (rank from 1, difference)."""
    import numpy as np
    m = np.asarray(masses, float)
    middle = float(np.median(m))
    odd = [(k + 1, float(v / middle - 1)) for k, v in enumerate(m) if len(m) > 2 and abs(v / middle - 1) > FAR]
    good = np.array([k for k in range(len(m)) if k + 1 not in {o[0] for o in odd}])
    kept = m[good]
    drift = 0.0
    if len(kept) > 3:
        slope, start = np.polyfit(good, kept, 1)
        noise = float(np.std(kept - slope * good - start)) * 2
        whole = float(slope * (len(m) - 1))
        drift = whole / middle if abs(whole) > max(noise, 0.003 * middle) else 0.0          # below the noise, nothing is said
    return {"mean": float(kept.mean()), "spread": float(np.ptp(kept) / middle) if len(kept) > 1 else 0.0, "drift": drift, "odd": odd}


def flow(old: float, planned: float, weighed: float) -> float:
    """Ratio that brings the mass from ``weighed`` to ``planned``; weighed again afterwards, the parts ask for the same one."""
    return old * planned / weighed


def window(win) -> None:
    from PySide6.QtWidgets import QHBoxLayout, QPlainTextEdit

    from ui import dialogs
    from ui.widgets import Button, Combo, label
    ws = win.ws

    def run() -> None:
        import extras
        plate = ws.plate
        r = ws.result(plate)
        if r is None:
            win.snackbar.show_message("Slice the plate first")
            return
        if len(ws.project.used_slots(plate)) > 1:
            win.snackbar.show_message("Several filaments: a mass does not say which one is wrong")
            return
        whole, count = predicted(ws.project, plate, r), sum(len(i.copies) for i in plate.items if i.kind == "part")
        old = float(ws.project.plate_config(plate)["flow_ratio"])
        dlg = dialogs.Dialog(win, "Weigh the parts", "bench", width=560)
        dlg.body.addWidget(label(f"Predicted without supports nor brim: {whole:.2f} g for the {count} parts of the plate, {whole / count:.2f} g each." if count > 1
                                 else f"Predicted without supports nor brim: {whole:.2f} g.", "Strong", wrap=True))
        what = Combo()
        what.addItem("Each mass is one part", 1)
        what.addItem("Each mass is the whole plate", count)
        what.setAccessibleName("Masses, in the order of printing (g)")
        if count > 1:
            dlg.body.addWidget(what)
        row = QHBoxLayout()
        row.addWidget(label("Masses, in the order of printing (g)"), 1)
        scales = getattr(win, "scales_page", None)
        if scales is not None and scales.status is not None:
            read = Button("Read from the scale", "scale", "text")
            read.setToolTip("Last series weighed by the printer. Its supports and its brim, weighed with the part, are taken off.")
            read.setAutoDefault(False)
            read.clicked.connect(lambda: scales.masses(got))
            row.addWidget(read)
            dlg.read = read
        dlg.body.addLayout(row)
        kept = extras.load("weigh_parts")
        edit = QPlainTextEdit(kept.get(plate.id, ""))
        edit.setFixedHeight(84)
        edit.setAccessibleName("Masses, in the order of printing (g)")
        dlg.body.addWidget(edit)
        said = label("", wrap=True)
        dlg.body.addWidget(said)
        dlg.body.addWidget(label("The density must be right: 1 % of error on it is 1 % on the flow ratio. Weigh solid parts of 20 g or more.", "Muted", wrap=True))
        dlg.add_button("close", "Close", "outlined")
        use = dlg.add_button("use", "Use this flow ratio", "filled")
        dlg.found = None

        def got(masses, error) -> None:
            if error is not None or not masses:
                said.setText(str(error) if error is not None else "No part was weighed yet")
                return
            more = beside(ws.project, plate, r)
            what.setCurrentIndex(what.count() - 1)          # everything that is on the plate falls at once
            edit.setPlainText(" ".join(f"{m - more:.2f}" for m in masses))

        def look(*_a) -> None:
            from ui.i18n import tr
            masses, lines, dlg.found = parse(edit.toPlainText()), [], None
            if masses:
                s, planned = study(masses), whole * (what.currentData() or 1) / count
                gap = s["mean"] / planned - 1
                lines.append(f"Mean {s['mean']:.2f} g, {100 * gap:+.1f} % from the prediction.")
                if abs(gap) > PLAUSIBLE:
                    lines.append(f"More than {100 * PLAUSIBLE:.0f} % away: not a matter of flow ratio. Check the density of the filament, a partial clog, or that the settings are those of the print.")
                else:
                    dlg.found = round(flow(old, planned, s["mean"]), 3)
                    lines.append(f"Flow ratio: {old:g} now, {dlg.found:g} from these masses.")
                if len(masses) > 1:
                    lines.append(f"Spread {100 * s['spread']:.1f} %, drift {100 * s['drift']:+.1f} % from the first part to the last.")
                if s["drift"]:
                    lines.append("The parts get lighter: a clog, a slipping gear or a cooler nozzle." if s["drift"] < 0 else "The parts get heavier: the filament is thicker or the nozzle is worn.")
                lines += [f"Part {k}: {100 * d:+.1f} % from the others, look at it." for k, d in s["odd"]]
            said.setText("\n".join(tr(t) for t in lines))
            use.setEnabled(dlg.found is not None and abs(dlg.found - old) >= 0.001)
        edit.textChanged.connect(look)
        what.currentIndexChanged.connect(look)
        look()
        dlg.edit, dlg.said = edit, said
        dlg.exec()
        text = edit.toPlainText().strip()
        ids = {p.id for p in ws.project.plates}
        if text or plate.id in kept:
            extras.save("weigh_parts", {**{k: v for k, v in list(kept.items())[-50:] if k in ids or k != plate.id}, plate.id: text})
        if dlg.result_key == "use" and dlg.found is not None:
            ws.set_value("series", "flow_ratio", dlg.found)
    win.prepare_page.add_tool("Weigh the parts…", run, TIP, group="plate")
    win.weigh_parts = run
