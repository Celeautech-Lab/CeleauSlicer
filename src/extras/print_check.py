"""Looks for what often fails, once the plate is sliced: islands in the air, large overhangs, parts that hold badly.

The engine compares each layer with the one below (engine/src/check.h, which uses bridged() of extras/bare_bridges).
"""

TITLE = "Check before printing"
TIP = "After the slicing, lists what often fails with its height: an island that starts in the air, a large overhang without support, a tall part on a small base. A click shows the layer."
ASKED = "Support forums: the most common causes of failed prints; Bambu Studio and PrusaSlicer warn of some of them"
ORDER = 1
GROUP = "quality"

SETTINGS = (("process", "Support", "Check before printing", [
    ("print_check", "Look for what may fail", True, {"tip": "Shown in the preview. Changes nothing in the G-code."}),
]),)

FRENCH = """
Check before printing => Contrôle avant impression
After the slicing, lists what often fails with its height: an island that starts in the air, a large overhang without support, a tall part on a small base. A click shows the layer. => Après le tranchage, liste ce qui rate souvent avec sa hauteur : un îlot qui commence dans le vide, un grand surplomb sans support, une pièce haute sur une petite base. Un clic montre la couche.
Look for what may fail => Chercher ce qui peut rater
Shown in the preview. Changes nothing in the G-code. => Montré dans l'aperçu. Ne change rien au G-code.
To check before printing => À vérifier avant d'imprimer
Nothing suspicious found on this plate => Rien de suspect trouvé sur ce plateau
{0} island(s) start in the air at Z {1} mm: turn supports on or lay the part down differently => {0} îlot(s) commencent dans le vide à Z {1} mm : activez les supports ou posez la pièce autrement
{0} mm² without support at Z {1} mm => {0} mm² sans support à Z {1} mm
{0}: {1} times higher than wide at its base: a brim would hold it => {0} : {1} fois plus haute que large à la base : une bordure la tiendrait
{0}: touches the bed on a line or a point only => {0} : ne touche le plateau que sur une ligne ou un point
and {0} more => et {0} de plus
The nozzle would go {0} mm into what is already printed at Z {1} mm: do not print this plate, and report it => La buse entrerait de {0} mm dans ce qui est déjà imprimé à Z {1} mm : n'imprimez pas ce plateau, et signalez-le
"""

TALL = 6.0          # height / smallest width of the base, without a brim
SHOWN = 5


def findings(project, plate, result) -> list[tuple[str, float | None]]:
    """[(text, height or None)], the worst first."""
    from slicer.eject import footprint
    out = []
    if result is None or plate.external:
        return out
    out += [(f"The nozzle would go {depth:.2f} mm into what is already printed at Z {z:g} mm: do not print this plate, and report it", z) for kind, _n, z, depth in result.notes if kind == "hit"]
    islands: dict[float, int] = {}
    for kind, _name, z, *_rest in result.notes:
        if kind == "float":
            islands[round(z, 2)] = islands.get(round(z, 2), 0) + 1
    out += [(f"{n} island(s) start in the air at Z {z:g} mm: turn supports on or lay the part down differently", z) for z, n in sorted(islands.items())]
    hang = {}
    for kind, name, z, area in result.notes:
        if kind == "hang":
            hang[round(z, 2)] = hang.get(round(z, 2), 0.0) + area
    out += [(f"{area:.0f} mm² without support at Z {z:g} mm", z) for z, area in sorted(hang.items(), key=lambda q: -q[1])]
    if project.plate_config(plate)["print_check"]:
        for item in plate.items:
            if item.kind != "part" or project.item_config(plate, item)["brim_width"] > 0:
                continue
            _area, width = footprint(project, item)
            height = float(project.size(item)[2])
            if width <= 0:
                out.append((f"{item.name}: touches the bed on a line or a point only", 0.0))
            elif height / width > TALL:
                out.append((f"{item.name}: {height / width:.1f} times higher than wide at its base: a brim would hold it", None))
    return out


def window(win):
    import html

    from ui import theme
    from ui.i18n import tr
    from ui.widgets import label
    page, rows = win.preview_page, []

    def go(z: str) -> None:
        layers = page.view.layers
        if len(layers):
            page.slider.set_values(0, int(abs(layers[:, 0] - float(z)).argmin()))

    def show(plate, result) -> None:
        for w in rows:
            w.hide()
            w.deleteLater()
        rows.clear()
        if result is None or plate.external or not win.ws.project.plate_config(plate)["print_check"]:
            return
        found = findings(win.ws.project, plate, result)
        rows.append(label("To check before printing" if found else "Nothing suspicious found on this plate", "Strong" if found else "Muted", wrap=True))
        for text, z in found[:SHOWN]:
            line = label("", "Muted" if z is None else None, wrap=True)
            line.setProperty("raw", True)
            line.setText(html.escape(tr(text)) if z is None else f'<a href="{z}" style="color:{theme.tokens().fg}">{html.escape(tr(text))}</a>')
            line.linkActivated.connect(go)
            rows.append(line)
        if len(found) > SHOWN:
            rows.append(label(f"and {len(found) - SHOWN} more", "Muted"))
        for w in rows:
            page.more.addWidget(w)
    page.shown.connect(show)
