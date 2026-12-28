"""What would make the plate faster or lighter: each idea is really sliced, then compared, before anything changes."""

from __future__ import annotations

TITLE = "Save time and material"
TIP = "Really slices your plate with one setting changed at a time, and shows the time and the plastic saved, on the plate and on the whole series, with what it costs in quality. A button in the preview opens it."
ASKED = "Forums: how to print faster, which setting matters. Does not exist in the reference slicers"
ORDER = 15
GROUP = "series"

FRENCH = """
Save time and material => Gagner du temps et de la matière
Really slices your plate with one setting changed at a time, and shows the time and the plastic saved, on the plate and on the whole series, with what it costs in quality. A button in the preview opens it. => Tranche vraiment votre plateau en changeant un réglage à la fois, et montre le temps et le plastique gagnés, sur le plateau et sur toute la série, avec ce que cela coûte en qualité. Un bouton de l'aperçu l'ouvre.
Save time and material… => Gagner du temps et de la matière…
Now: {0}, {1}. Tick what suits you: the total is sliced again. => Actuellement : {0}, {1}. Cochez ce qui vous convient : le total est recalculé.
Slicing the ideas one by one… => Tranchage des idées une par une…
With what is ticked: {0} and {1} saved on the plate, {2} and {3} on the series => Avec ce qui est coché : {0} et {1} gagnés sur le plateau, {2} et {3} sur la série
With what is ticked: {0} saved on the plate and {1} on the series, but {2} and {3} more plastic => Avec ce qui est coché : {0} gagnés sur le plateau et {1} sur la série, mais {2} et {3} de plastique en plus
With what is ticked: nothing saved => Avec ce qui est coché : rien de gagné
Nothing ticked => Rien de coché
Change these settings => Changer ces réglages
{0} less => {0} de moins
{0} on the series => {0} sur la série
{0} longer => {0} de plus
same time => même durée
Layers of {0} mm => Couches de {0} mm
Slopes and rounded tops show more steps. => Les pentes et les dessus bombés montrent plus de marches.
Infill at {0} % => Remplissage à {0} %
Less stiff, and the top surfaces have less to lean on. => Moins rigide, et les faces du dessus ont moins d'appui.
{0} walls => {0} parois
Weaker: the walls carry most of the load. => Moins solide : les parois portent l'essentiel de l'effort.
{0} top layers => {0} couches du dessus
The infill may show through the top. => Le remplissage peut se voir à travers le dessus.
Rectilinear infill => Remplissage rectiligne
Longer straight lines, but weaker across them than a gyroid. => De longues lignes droites, mais moins solide en travers qu'un gyroïde.
Speeds up by 20 % => Vitesses augmentées de 20 %
Only what the nozzle can melt: the maximum flow of the filament still rules. => Dans la limite de ce que la buse peut fondre : le débit maximal du filament commande toujours.
Accelerations up by 50 % => Accélérations augmentées de 50 %
Only if your printer holds them without ripples on the walls. => Seulement si votre imprimante les tient sans vagues sur les parois.
Inner lines 15 % wider => Lignes intérieures 15 % plus larges
Same solidity, small details fill less well. => Même solidité, les petits détails se remplissent moins bien.
No brim => Sans bordure
The part holds less on the bed. => La pièce tient moins bien au plateau.
Bridges without support => Ponts sans support
The underside of the short spans sags a little. => Le dessous des petites portées s'affaisse un peu.
Sloped Z hop, no wait => Z hop en pente, sans attente
Same part. => Même pièce.
"""


def ideas(cfg: dict) -> list[tuple[str, str, dict]]:
    """[(what, what it costs, {setting: value})] that make sense for these settings."""
    from slicer import schema
    out = []

    def add(what, cost, **values):
        good = {}
        for k, v in values.items():
            if k not in schema.BY_KEY:              # the feature that brings it was removed
                return
            good[k] = schema.coerce(k, v)
        if any(cfg[k] != v for k, v in good.items()):
            out.append((what, cost, good))
    h, nozzle = cfg["layer_height"], cfg["nozzle_diameter"]
    more = next((round(nozzle * f, 3) for f in (0.3, 0.4, 0.5, 0.6, 0.7) if nozzle * f > h + 0.02), None)
    if more and not cfg["adaptive_layers"]:
        add(f"Layers of {more:g} mm", "Slopes and rounded tops show more steps.", layer_height=more)
    if 8 < cfg["infill_density"] < 100:
        less = max(5.0, float(round(cfg["infill_density"] * 0.66 / 5) * 5))
        add(f"Infill at {less:g} %", "Less stiff, and the top surfaces have less to lean on.", infill_density=less)
    if cfg["wall_count"] > 2:
        add(f"{cfg['wall_count'] - 1} walls", "Weaker: the walls carry most of the load.", wall_count=cfg["wall_count"] - 1)
    if cfg["top_layers"] > 3:
        add(f"{cfg['top_layers'] - 1} top layers", "The infill may show through the top.", top_layers=cfg["top_layers"] - 1, top_thickness=min(cfg["top_thickness"], round((cfg["top_layers"] - 1) * h, 3)))
    if cfg["infill_pattern"] not in ("rectilinear", "concentric") and 0 < cfg["infill_density"] < 100:
        add("Rectilinear infill", "Longer straight lines, but weaker across them than a gyroid.", infill_pattern="rectilinear")
    speeds = {k: min(1000.0, round(cfg[k] * 1.2, 1)) for k in ("outer_wall_speed", "inner_wall_speed", "infill_speed", "solid_infill_speed", "top_surface_speed", "support_speed", "travel_speed")}
    add("Speeds up by 20 %", "Only what the nozzle can melt: the maximum flow of the filament still rules.", **speeds)
    add("Accelerations up by 50 %", "Only if your printer holds them without ripples on the walls.",
        **{k: round(cfg[k] * 1.5) for k in ("default_acceleration", "outer_wall_acceleration", "top_surface_acceleration", "travel_acceleration") if cfg[k] > 0})
    wide = schema.resolve(cfg)
    add("Inner lines 15 % wider", "Same solidity, small details fill less well.", **{k: round(wide[k] * 1.15, 3) for k in ("inner_wall_width", "infill_width", "solid_infill_width")})
    if cfg["brim_width"] > 0:
        add("No brim", "The part holds less on the bed.", brim_width=0.0)
    if cfg["support_enable"]:
        add("Bridges without support", "The underside of the short spans sags a little.", support_skip_bridges=True)
    if cfg["z_hop"] > 0:
        add("Sloped Z hop, no wait", "Same part.", z_hop_type="slope")
    return out


def measure(project, plate_id: str, values: dict, progress=None) -> tuple[float, float]:
    """(seconds, grams) of the plate with other settings; the project itself is not touched."""
    from slicer import job, schema
    p = project.snapshot()
    plate = next(q for q in p.plates if q.id == plate_id)
    for k, v in values.items():
        scope = schema.BY_KEY[k].scope
        p.config[scope][k] = v
        if k in plate.overrides:
            plate.overrides[k] = v
    r = job.slice_plate(p, plate, progress)
    return r.time_s, job.total_grams(p, plate, p.plate_config(plate), r)


def window(win):
    import gcode_meta
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtWidgets import QHBoxLayout, QProgressBar, QVBoxLayout, QWidget
    from slicer import schema
    from slicer.engine import Cancelled
    from ui import dialogs
    from ui.i18n import tr
    from ui.tasks import Task
    from ui.widgets import Button, Switch, label
    ws, page = win.ws, win.preview_page
    button = Button("Save time and material…", "clock", "text")
    page.more.addWidget(button)
    page.shown.connect(lambda plate, _r: button.setVisible(plate is not None and not plate.external))
    button.hide()

    def show() -> None:
        plate = ws.plate
        if plate.external or not ws.project.is_current(plate) or ws.busy:
            return
        project = ws.project.snapshot()
        times = plate.count * ws.project.cycles
        todo = ideas(project.plate_config(plate))
        found: list = [None] * len(todo)
        now: list = [None]
        dlg = dialogs.Dialog(win, "Save time and material", "clock", width=640)
        head = label("Slicing the ideas one by one…", "Muted", wrap=True)
        dlg.body.addWidget(head)
        bar = QProgressBar()
        bar.setRange(0, 1000)
        bar.setTextVisible(False)
        dlg.body.addWidget(bar)
        box = QVBoxLayout()
        box.setSpacing(10)
        dlg.body.addLayout(box)
        total = label("Nothing ticked", "Strong", wrap=True)
        dlg.body.addWidget(total)
        rows: list = []
        tasks: list = []

        def gain(seconds: float) -> str:
            if abs(seconds) < 30:
                return tr("same time")
            return tr(f"{gcode_meta.format_duration(abs(seconds))} {'less' if seconds > 0 else 'longer'}")

        def mass(grams: float) -> str:
            if abs(grams) < 0.05:
                return ""
            return f" · {'−' if grams >= 0 else '+'}{abs(grams):.1f} g" if abs(grams) < 1000 else f" · {'−' if grams >= 0 else '+'}{abs(grams) / 1000:.2f} kg"

        def fill() -> None:
            head.setText(f"Now: {gcode_meta.format_duration(now[0][0])}, {gcode_meta.format_mass(now[0][1])}. Tick what suits you: the total is sliced again.")
            order = sorted((k for k in range(len(todo)) if found[k] is not None), key=lambda k: found[k][0])
            for k in order:
                saved, grams = now[0][0] - found[k][0], now[0][1] - found[k][1]
                if saved < 30 and grams < 0.05:
                    continue                    # not an idea for this part
                line = QWidget()
                row = QHBoxLayout(line)
                row.setContentsMargins(0, 0, 0, 0)
                row.setSpacing(12)
                on = Switch(False)
                on.setAccessibleName(todo[k][0])
                on.toggled.connect(lambda *_a: again.start())
                row.addWidget(on)
                texts = QVBoxLayout()
                texts.setSpacing(1)
                texts.addWidget(label(todo[k][0], "Strong"))
                texts.addWidget(label(todo[k][1], "Muted", wrap=True))
                row.addLayout(texts, 1)
                numbers = QVBoxLayout()
                numbers.setSpacing(1)
                one = label("", "Strong")
                one.setProperty("raw", True)
                one.setText(f"{gain(saved)}{mass(grams)}")
                one.setAlignment(Qt.AlignmentFlag.AlignRight)
                numbers.addWidget(one)
                if times > 1:
                    many = label("", "Muted")
                    many.setProperty("raw", True)
                    many.setText(tr("{0} on the series").replace("{0}", f"{gain(saved * times)}{mass(grams * times)}"))
                    many.setAlignment(Qt.AlignmentFlag.AlignRight)
                    numbers.addWidget(many)
                row.addLayout(numbers)
                box.addWidget(line)
                rows.append((k, on))
            bar.hide()
            dlg._fit_height()

        def run(work, then) -> None:
            task = Task(work, dlg)
            tasks.append(task)

            def end(result, error) -> None:
                task.wait()
                tasks.remove(task)
                if error is None:
                    then(result)
                elif not isinstance(error, Cancelled):
                    head.setText(str(error))
            task.progress.connect(lambda f: bar.setValue(int(1000 * f)))
            task.done.connect(end)
            task.start()

        def everything(tick):
            n = len(todo) + 1
            now[0] = measure(project, plate.id, {}, lambda f: tick(f / n))
            for k, (_what, _cost, values) in enumerate(todo):
                try:
                    found[k] = measure(project, plate.id, values, lambda f, k=k: tick((k + 1 + f) / n))
                except Cancelled:
                    raise
                except Exception:  # noqa: BLE001 - an idea that cannot be sliced is not proposed
                    found[k] = None

        def chosen() -> dict:
            return {key: v for k, on in rows if on.isChecked() for key, v in todo[k][2].items()}

        def add_up() -> None:
            for t in tasks:
                t.stop = True
            values = chosen()
            if not values:
                total.setText("Nothing ticked")
                return
            bar.show()

            def then(result) -> None:
                bar.hide()
                saved, grams = now[0][0] - result[0], now[0][1] - result[1]
                one, all_ = gcode_meta.format_mass(abs(grams)), gcode_meta.format_mass(abs(grams * times))
                spent = f"With what is ticked: {gcode_meta.format_duration(saved)} saved on the plate and {gcode_meta.format_duration(saved * times)} on the series, but {one} and {all_} more plastic"
                total.setText("With what is ticked: nothing saved" if saved <= 0 else spent if grams < -0.05 else
                              f"With what is ticked: {gcode_meta.format_duration(saved)} and {one} saved on the plate, {gcode_meta.format_duration(saved * times)} and {all_} on the series")
            run(lambda tick: measure(project, plate.id, values, tick), then)
        again = QTimer(dlg)
        again.setSingleShot(True)
        again.setInterval(400)
        again.timeout.connect(add_up)
        dlg.rows, dlg.total, dlg.tasks = rows, total, tasks
        dlg.add_button("cancel", "Cancel", "outlined")
        dlg.add_button("use", "Change these settings", "filled")
        run(everything, lambda _r: fill())
        dlg.exec()
        again.stop()
        for t in list(tasks):
            t.stop = True
            t.wait()
        values = chosen()
        if dlg.result_key == "use" and values:
            for k, v in values.items():
                if k in plate.overrides:
                    plate.overrides[k] = v
                ws.project.config[schema.BY_KEY[k].scope][k] = v
            ws.commit()
            win.show_page(0)
    button.clicked.connect(show)
    win.save_time = show
