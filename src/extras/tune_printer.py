"""The tests that set a printer and a material, in the right order, one plate at a time."""

from __future__ import annotations

TITLE = "Set up my printer"
TIP = "Seven small test plates in the right order: print one, say which is the best, the value goes in the profiles. In simple mode as well."
ASKED = "Own idea: the test benches, for those who do not know which one to start with"
ORDER = 3
GROUP = "comfort"

SETTINGS = (("process", "Special", "Special modes", [("first_layer_test", "First layer test", False, {"hidden": True})]),)

# (step, bench, why here)
STEPS = (
    ("first", "", "Everything else depends on it. Turn the height of the nozzle on the printer (Z offset) until the lines touch each other without ridges between them."),
    ("temperature", "temperature", "The temperature decides how everything else behaves: it comes before the other values."),
    ("max_flow", "max_flow", "How much plastic your nozzle really melts: no speed will ask for more."),
    ("pressure_advance", "pressure_advance", "The plastic left under pressure in the corners. Before the flow, which looks at flat faces."),
    ("flow", "flow", "The exact amount of plastic, seen on a flat top."),
    ("stringing", "stringing", "Last, because temperature and pressure change the strings."),
    ("overhang", "overhang", "What your cooling can hold: supports are then put only where they are needed."),
)
TITLES = {"first": "First layer", "belt": "Thinnest part for the belt"}

FRENCH = """
Set up my printer => Régler mon imprimante
Set up my printer… => Régler mon imprimante…
Seven small test plates in the right order: print one, say which is the best, the value goes in the profiles. In simple mode as well. => Sept petits plateaux de test dans le bon ordre : imprimez-en un, dites lequel est le meilleur, la valeur va dans les profils. Aussi en mode simple.
First layer test => Test de première couche
First layer => Première couche
Everything else depends on it. Turn the height of the nozzle on the printer (Z offset) until the lines touch each other without ridges between them. => Tout le reste en dépend. Réglez la hauteur de la buse sur l'imprimante (Z offset) jusqu'à ce que les lignes se touchent sans bourrelets entre elles.
The temperature decides how everything else behaves: it comes before the other values. => La température change le comportement de tout le reste : elle passe avant les autres valeurs.
How much plastic your nozzle really melts: no speed will ask for more. => Ce que votre buse fait vraiment fondre : aucune vitesse n'en demandera plus.
The plastic left under pressure in the corners. Before the flow, which looks at flat faces. => Le plastique resté sous pression dans les coins. Avant le débit, qui regarde des faces planes.
The exact amount of plastic, seen on a flat top. => La quantité exacte de plastique, vue sur un dessus plat.
Last, because temperature and pressure change the strings. => En dernier, car la température et la pression changent les fils.
What your cooling can hold: supports are then put only where they are needed. => Ce que votre refroidissement peut tenir : les supports ne sont mis que là où il en faut.
One value for each material and each belt: thinner parts go round the roller. => Une valeur par matière et par tapis : les pièces plus fines s'enroulent autour du rouleau.
For {0} on {1}. Do them in this order, with the filament you print the most. => Pour {0} sur {1}. Faites-les dans cet ordre, avec le filament que vous imprimez le plus.
Make the test => Faire le test
Choose the best one => Choisir le meilleur
Do it again => Refaire
It is good => C'est bon
to do => à faire
on a plate, to print => sur un plateau, à imprimer
done => fait
done: {0} => fait : {0}
Slice it, print it, then open “Set up my printer” again => Tranchez, imprimez, puis rouvrez « Régler mon imprimante »
Nothing here was printed by us: the starting values are usual ones, your tests are what counts. => Rien n'a été imprimé par nous : les valeurs de départ sont courantes, ce sont vos tests qui comptent.
{0} for {1} => {0} pour {1}
"""


def first_layer(project, title: str):
    """Five squares of a single layer, in the corners and in the middle."""
    import extras
    from slicer import solids
    from slicer.project import Item, Plate
    printer, c = project.config["printer"], project.config["process"]
    bx, by, h, side = printer["bed_x"], printer["bed_y"], c["first_layer_height"], 25.0
    round_ = bool(extras.closed(printer))
    away = min(bx, by) / 2 * (0.62 if round_ else 1) - (0 if round_ else side / 2 + 10)
    dx, dy = (away * 0.7, away * 0.7) if round_ else (max(0.0, bx / 2 - side / 2 - 10), max(0.0, by / 2 - side / 2 - 10))
    spots = [[bx / 2, by / 2]] + ([[bx / 2 + a * dx, by / 2 + b * dy] for a in (-1, 1) for b in (-1, 1)] if min(dx, dy) > side else [])
    plate = Plate(title, overrides={"first_layer_test": True, "brim_width": 0.0, "infill_density": 100.0, "support_enable": False}, count=1)
    plate.items.append(Item(title, project.add_mesh(solids.box(side, side, h)), [[round(x, 2), round(y, 2)] for x, y in spots]))
    return plate


def bench_plate(project, recipe: str, say=str):
    """The usual test, with fewer values when the bed is small."""
    from slicer import bench
    r = bench.BY_KEY[recipe]
    first, last, count = bench.suggested(project, r.a, r.shape)
    while True:
        try:
            return bench.build(project, recipe, bench.Axis(r.a, bench.spread(first, last, count, bench.digits(r.a, r.shape))), None, "", say)[0]
        except ValueError:
            if count <= 3:
                raise
            count -= 1


def of_step(project, step: str):
    """The plate of a test that has no answer yet."""
    for p in project.plates:
        if step == "first" and p.overrides.get("first_layer_test") or step == "belt" and p.overrides.get("belt_pads") or p.bench and p.bench.get("recipe") == step and not p.bench.get("best"):
            return p
    return None


def is_test(plate) -> bool:
    """Its settings belong to the test: the uses of the simple mode leave it alone."""
    return bool(plate.bench or plate.overrides.get("first_layer_test") or plate.overrides.get("belt_pads"))


def window(win) -> None:
    import extras
    from PySide6.QtWidgets import QFrame, QHBoxLayout, QVBoxLayout

    from slicer import bench, profiles, schema
    from ui import dialogs
    from ui.bench_dialog import ResultDialog, value_text
    from ui.i18n import tr
    from ui.widgets import Button, label
    ws = win.ws

    def who() -> tuple[str, str]:
        return ws.project.filaments[0]["preset"], ws.project.presets[schema.PRINTER]

    def steps() -> list[tuple[str, str, str]]:
        out = [s for s in STEPS if not s[1] or s[1] in bench.BY_KEY]
        if ws.project.config["printer"]["eject_enable"] and hasattr(win, "belt_pads"):
            out.append(("belt", "", "One value for each material and each belt: thinner parts go round the roller."))
        return out

    def key() -> str:
        return "|".join(who())

    def note(step: str, value: str) -> None:
        data = extras.load("tune_printer")
        data.setdefault(key(), {})[step] = value
        extras.save("tune_printer", data)

    def keep(changed: list[str]) -> None:
        """The values go in the profiles; a built-in one is copied under the name of the printer."""
        for scope in {schema.BY_KEY[k].scope for k in changed}:
            name = ws.project.presets[scope]
            if profiles.is_builtin(scope, name) or not name:
                name = tr(f"{tr(name)} for {who()[1] or tr('Printer')}")
            old = key()
            profiles.save(scope, name, ws.project.config[scope])
            ws.set_preset(scope, name)
            data = extras.load("tune_printer")
            if key() != old and old in data:                     # the tests follow the profile that was renamed
                data[key()] = {**data.pop(old), **data.get(key(), {})}
                extras.save("tune_printer", data)

    def make(step: str, recipe: str) -> None:
        if step == "belt":
            ws.add_plate()
            win.belt_pads()
            if not ws.plate.items:
                ws.remove_plate()
            return
        try:
            plate = first_layer(ws.project, tr(TITLES["first"])) if step == "first" else bench_plate(ws.project, recipe, tr)
        except ValueError as exc:
            dialogs.error(win, "Not added", str(exc).capitalize())
            return
        ws.add_plates([plate])
        win.show_page(0)
        win.prepare_page.view.home()
        win.snackbar.show_message("Slice it, print it, then open “Set up my printer” again")

    def show(plate) -> None:
        ws.current = ws.project.plates.index(plate)
        ws.selection = set()
        ws.plate_changed.emit()

    def answer(step: str, plate) -> bool:
        """True when the test is over: its plate leaves the series."""
        show(plate)
        if step == "first":
            note("first", "")
        elif step == "belt":
            before = ws.project.config["printer"]["belt_min_thickness"]
            win.belt_pads()
            now = ws.project.config["printer"]["belt_min_thickness"]
            if now == before:
                return False
            keep(["belt_min_thickness"])
            note("belt", now)
        else:
            dlg = ResultDialog(win, ws.project, plate)
            dlg.exec()
            if dlg.result_key != "write" or dlg.pick is None:
                return False
            done = bench.apply(ws.project, plate, *dlg.pick)
            ws.commit()
            keep([k for k, _old, _new in done])
            note(step, value_text(done[0][0], done[0][2]) if done else "")
        ws.remove_plate()
        return True

    def run() -> None:
        while True:                                                # comes back after each answer
            data, choice = extras.load("tune_printer").get(key(), {}), []
            dlg = dialogs.Dialog(win, "Set up my printer", "bench", width=640)
            dlg.body.addWidget(label(f"For {tr(who()[0])} on {who()[1] or tr('Printer')}. Do them in this order, with the filament you print the most.", "Muted", wrap=True))
            dlg.steps, next_one = {}, True
            for n, (step, recipe, why) in enumerate(steps(), 1):
                plate, over = of_step(ws.project, step), step in data
                box = QFrame()
                box.setObjectName("Card")
                row = QHBoxLayout(box)
                row.setContentsMargins(14, 10, 14, 10)
                row.setSpacing(12)
                texts = QVBoxLayout()
                texts.setSpacing(2)
                title = tr(TITLES.get(step) or bench.BY_KEY[recipe].title)
                state = "on a plate, to print" if plate is not None else (f"done: {data[step]}" if data[step] else "done") if over else "to do"
                head = label(f"{n}. {title}  ·  {tr(state)}", "Strong", wrap=True)
                head.setProperty("raw", True)
                texts.addWidget(head)
                texts.addWidget(label(why, "Muted", wrap=True))
                row.addLayout(texts, 1)
                text = ("It is good" if step == "first" else "Choose the best one") if plate is not None else "Do it again" if over else "Make the test"
                now = plate is not None or next_one and not over
                next_one = next_one and over
                b = Button(text, None, "filled" if now else "outlined")
                b.setAutoDefault(False)
                b.clicked.connect(lambda _=False, s=step, r=recipe, p=plate: (choice.append((s, r, p)), dlg.accept()))
                row.addWidget(b)
                dlg.steps[step] = b
                dlg.body.addWidget(box)
            dlg.body.addWidget(label("Nothing here was printed by us: the starting values are usual ones, your tests are what counts.", "Muted", wrap=True))
            dlg.add_button("close", "Close", "outlined")
            dlg.exec()
            if not choice:
                return
            step, recipe, plate = choice[0]
            if plate is None:
                make(step, recipe)
                return
            answer(step, plate)
    panel = win.prepare_page.simple
    button = Button("Set up my printer…", "bench", "text")
    button.clicked.connect(run)
    panel.layout().addWidget(button)
    win.prepare_page.add_tool("Set up my printer…", run, TIP)
    win.tune_printer = run
