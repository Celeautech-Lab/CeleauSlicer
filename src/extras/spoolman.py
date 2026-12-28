"""Spools of a Spoolman server on the local network: what is left, whether it is enough, and what each print used.

Spoolman is a free inventory of spools (REST API /api/v1, port 7912). Only the address and the choice of the spools
are kept, on this computer. What a print used is written once: by Moonraker when it is linked to Spoolman, else from here.
"""

from __future__ import annotations

import json
import re

TITLE = "Spools (Spoolman)"
TIP = "Links each filament to a spool of your Spoolman server: warns when the spool is too short for the series, and takes off what each print used. Local network only."
ASKED = "OrcaSlicer #2955 (117 votes)"
ORDER = 2
GROUP = "series"
PLUGIN = True

FRENCH = """
Spools (Spoolman) => Bobines (Spoolman)
Links each filament to a spool of your Spoolman server: warns when the spool is too short for the series, and takes off what each print used. Local network only. => Relie chaque filament à une bobine de votre serveur Spoolman : prévient quand la bobine est trop courte pour la série, et décompte ce que chaque impression a utilisé. Réseau local seulement.
Address of the Spoolman server. Its default port is 7912. => Adresse du serveur Spoolman. Son port par défaut est 7912.
Address of Spoolman => Adresse de Spoolman
Take off what each print used => Décompter ce que chaque impression a utilisé
At the end of a print started from here. If Moonraker is linked to Spoolman, it counts by itself: the spool is only announced to it. => À la fin d'une impression lancée d'ici. Si Moonraker est relié à Spoolman, il compte lui-même : la bobine lui est seulement annoncée.
Test => Tester
{0} spool(s) found => {0} bobine(s) trouvée(s)
Spools… => Bobines…
Spools of the series => Bobines de la série
Set the address of Spoolman in the settings page first => Indiquez d'abord l'adresse de Spoolman dans la page des réglages
No spool => Aucune bobine
Spool of filament {0} => Bobine du filament {0}
{0} g needed for the series => {0} g nécessaires pour la série
{0} g left => {0} g restants
weight unknown => masse inconnue
Slice the series to know what it needs => Tranchez la série pour savoir ce qu'il lui faut
Reading the spools… => Lecture des bobines…
Spool too short => Bobine trop courte
{0}: {1} g left, the series needs {2} g => {0} : {1} g restants, la série demande {2} g
{0} g taken off spool {1} => {0} g décomptés de la bobine {1}
Spool {0} announced to {1} => Bobine {0} annoncée à {1}
Spool not updated: {0} => Bobine non mise à jour : {0}
Spoolman answered something unexpected => Spoolman a donné une réponse inattendue
Several spools: they are not counted, because Moonraker already counts one => Plusieurs bobines : elles ne sont pas décomptées, car Moonraker en compte déjà une
Use => Utiliser
"""

NAME, PORT = "spoolman", 7912


class Server:
    """The few requests that are needed."""

    def __init__(self, text: str):
        from printers import net
        self.net = net
        self.http = net.Http(*net.address(text, PORT))

    def call(self, method: str, path: str, body: dict | None = None):
        status, _headers, raw = self.http.ask(method, f"/api/v1{path}", body)
        found = self.net.read_json(raw)
        if status >= 400 or found is None:
            raise self.net.PrinterError("Spoolman answered something unexpected")
        return found

    def spools(self) -> list[dict]:
        """[{id, name, type, color, left}], the archived ones left out."""
        out = []
        for s in self.call("GET", "/spool"):
            f = s.get("filament") or {}
            if s.get("archived"):
                continue
            color = str(f.get("color_hex") or "").lstrip("#")[:6]
            left = s.get("remaining_weight")
            out.append({"id": int(s["id"]), "name": " ".join(t for t in ((f.get("vendor") or {}).get("name"), f.get("name")) if t) or f"#{s['id']}",
                        "type": str(f.get("material") or ""), "color": f"#{color}" if re.fullmatch("[0-9A-Fa-f]{6}", color) else "",
                        "left": float(left) if isinstance(left, (int, float)) else None})
        return out

    def use(self, spool: int, grams: float) -> None:
        self.call("PUT", f"/spool/{int(spool)}/use", {"use_weight": round(grams, 2)})


# ---------------------------------------------------------------- what the series needs
def plate_grams(gcode: str) -> dict[int, float]:
    """{filament from 0: grams} written at the top of a plate."""
    head = gcode[:20000]
    if m := re.search(r"^; filaments = (.+)$", head, re.M):
        return {int(f["filament"]) - 1: float(f["g"]) for f in json.loads(m[1])}
    m = re.search(r"^; filament used \[g\] = ([\d.]+)", head, re.M)
    return {0: float(m[1])} if m else {}


def needs(project) -> dict[int, float]:
    out: dict[int, float] = {}
    for p in project.plates:
        for slot, g in plate_grams(p.gcode or "").items():
            out[slot] = out.get(slot, 0.0) + g * p.count * project.cycles
    return out


def key_of(filament: dict) -> str:
    return f"{filament['preset']}|{filament['color']}"


def short(project, chosen: dict[str, int], spools: list[dict]) -> list[str]:
    """Spools that will not last until the end of the series."""
    by_id, total, out = {s["id"]: s for s in spools}, {}, []
    for slot, g in needs(project).items():
        if slot < len(project.filaments) and (ident := chosen.get(key_of(project.filaments[slot]))) in by_id:
            total[ident] = total.get(ident, 0.0) + g
    for ident, g in total.items():
        s = by_id[ident]
        if s["left"] is not None and s["left"] < g:
            out.append(f"{s['name']}: {s['left']:.0f} g left, the series needs {g:.0f} g")
    return out


def used(parts: list[dict[int, float]], done: int, complete: bool) -> dict[int, float]:
    """What was printed: the finished parts, and half of the one under way."""
    out: dict[int, float] = {}
    for k, part in enumerate(parts):
        share = 1.0 if complete or k < done else 0.5 if k == done else 0.0
        for slot, g in part.items():
            out[slot] = out.get(slot, 0.0) + share * g
    return {s: g for s, g in out.items() if g > 0}


# ---------------------------------------------------------------- interface
def window(win):
    import extras
    import gcode_meta
    import jobs
    import sequencer
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QHBoxLayout, QLineEdit
    from ui import dialogs
    from ui.filaments_box import swatch
    from ui.tasks import Task
    from ui.widgets import Button, Card, Combo, SwitchRow, label
    from printers import PrinterError

    data = {"address": "", "count": True, "spools": {}, "files": {}, "pending": {}, **extras.load(NAME)}
    state = {"list": None, "tasks": []}

    def store() -> None:
        try:
            extras.save(NAME, data)
        except OSError as exc:
            win.snackbar.show_message(str(exc))

    def run(work, then) -> None:
        task = Task(work, win)
        state["tasks"].append(task)

        def end(result, error):
            task.wait()
            state["tasks"].remove(task)
            then(result, error)
        task.done.connect(end)
        task.start()

    def read(then=None) -> None:
        if not data["address"]:
            return

        def end(found, error):
            state["list"] = found if error is None else state["list"]
            if error is None:
                win.sequence_page.refresh_warnings()
            if then:
                then(found, error)
        run(lambda _t: Server(data["address"]).spools(), end)

    # ---- settings
    card = Card("Spools (Spoolman)", "Address of the Spoolman server. Its default port is 7912.", "storage")
    row = QHBoxLayout()
    field = QLineEdit(data["address"])
    field.setProperty("raw", True)
    field.setPlaceholderText("spoolman.local:7912")
    field.setAccessibleName("Address of Spoolman")
    test = Button("Test", "check", "outlined")
    answer = label("", "Muted", wrap=True)
    row.addWidget(field, 1)
    row.addWidget(test)
    card.body.addLayout(row)
    card.body.addWidget(answer)
    count = SwitchRow("Take off what each print used", "At the end of a print started from here. If Moonraker is linked to Spoolman, it counts by itself: the spool is only announced to it.",
                      data["count"])
    card.body.addWidget(count)
    win.settings_page.add_card(card)

    def typed() -> None:
        if field.text().strip() != data["address"]:
            data["address"], state["list"] = field.text().strip(), None
            store()

    def tested() -> None:
        typed()
        answer.setText("Reading the spools…" if data["address"] else "")
        read(lambda found, error: answer.setText(f"{len(found)} spool(s) found" if error is None else str(error)))
    field.editingFinished.connect(typed)
    test.clicked.connect(tested)
    count.switch.toggled.connect(lambda on: (data.update(count=on), store()))

    # ---- choice of the spools
    def choose() -> None:
        if not data["address"]:
            dialogs.info(win, "Spools of the series", "Set the address of Spoolman in the settings page first")
            return
        project = win.ws.project
        dlg = dialogs.Dialog(win, "Spools of the series", "storage", width=560)
        wanted, boxes = needs(project), []
        status = label("Reading the spools…", "Muted", wrap=True)
        for slot, f in enumerate(project.filaments):
            line = QHBoxLayout()
            dot = label("")
            dot.setPixmap(swatch(f["color"], str(slot + 1), 24))
            line.addWidget(dot)
            line.addWidget(label(f["preset"], "Strong"))
            box = Combo()
            box.setProperty("raw", True)
            box.setAccessibleName(f"Spool of filament {slot + 1}")
            line.addWidget(box, 1)
            line.addWidget(label(f"{wanted[slot]:.0f} g needed for the series" if slot in wanted else "", "Muted"))
            dlg.body.addLayout(line)
            boxes.append((f, box))
        dlg.body.addWidget(status)
        if not wanted:
            dlg.body.addWidget(label("Slice the series to know what it needs", "Muted", wrap=True))
        dlg.add_button("cancel", "Cancel", "outlined")
        dlg.add_button("use", "Use", "filled", default=True)

        def fill(found, error) -> None:
            if state.get("dialog") is not dlg:
                return
            status.setText("" if error is None else str(error))
            from slicer import multi
            from ui.i18n import tr
            from PySide6.QtGui import QIcon
            for f, box in boxes:
                own = multi.family(f["config"]["filament_type"])
                box.addItem(tr("No spool"), None)
                for s in sorted(found or [], key=lambda s, own=own: (multi.family(s["type"]) != own, s["name"], s["id"])):
                    left = tr(f"{s['left']:.0f} g left") if s["left"] is not None else tr("weight unknown")
                    box.addItem(QIcon(swatch(s["color"] or "#FFFFFF", "", 20)), f"#{s['id']} · {s['name']} · {s['type']} · {left}", s["id"])
                box.setCurrentIndex(max(0, box.findData(data["spools"].get(key_of(f)))))
        state["dialog"] = dlg
        read(fill)
        dlg.exec()
        state["dialog"] = None
        if dlg.result_key == "use" and boxes[0][1].count():
            for f, box in boxes:
                data["spools"].pop(key_of(f), None)
                if box.currentData() is not None:
                    data["spools"][key_of(f)] = box.currentData()
            store()
            win.sequence_page.refresh_warnings()
    win.prepare_page.add_tool("Spools…", choose, TIP)

    # ---- enough filament?
    before = win.sequence_page.more_warnings

    def warnings() -> list:
        return before() + [gcode_meta.CompatWarning("Spool too short", t) for t in short(win.ws.project, data["spools"], state["list"] or [])]
    win.sequence_page.more_warnings = warnings
    if data["address"]:
        QTimer.singleShot(1500, read)

    # ---- what the prints used
    def generated(plan, output) -> None:
        order = sequencer.expand(plan)
        plates = {p.id: plate_grams(p.gcode or "") for p in win.ws.project.plates}
        files = {name: ident for name, ident in win._files.items()}
        for path in output:
            job = jobs.find(path.name, path.stat().st_size)
            if job is not None:
                data["files"][job.file] = {"parts": [plates.get(files.get(order[n - 1][0].name), {}) for n in job.numbers],
                                           "spools": {str(s): data["spools"].get(key_of(f)) for s, f in enumerate(win.ws.project.filaments)}}
        for old in list(data["files"])[:-40]:
            del data["files"][old]
        store()
    win.sequence_page.generated.connect(generated)

    def sent(session, path, start: bool, _slots) -> None:
        job = jobs.find(path.name, path.stat().st_size)
        entry = data["files"].get(job.file) if job is not None else None
        spools = {s: i for s, i in (entry or {}).get("spools", {}).items() if i is not None}
        if not start or not data["count"] or not data["address"] or not spools:
            return
        driver = session.driver

        def announce(_tick):
            """True when Moonraker counts by itself."""
            if session.link.kind != "moonraker":
                return False
            try:
                linked = driver.call("GET", "/server/spoolman/status").get("spoolman_connected")
            except (PrinterError, AttributeError):
                return False
            if linked and len(spools) == 1:
                driver.call("POST", "/server/spoolman/spool_id", {"spool_id": next(iter(spools.values()))})
            return bool(linked)

        def then(counted, error) -> None:
            if error is not None:
                win.snackbar.show_message(f"Spool not updated: {error}")
            elif counted:
                win.snackbar.show_message(f"Spool {next(iter(spools.values()))} announced to {session.link.name}" if len(spools) == 1 else
                                          "Several spools: they are not counted, because Moonraker already counts one")
            else:
                data["pending"][job.file] = {**entry, "spools": spools, "size": job.size}
                store()
        run(announce, then)
    win.printer_page.sent.connect(sent)

    def ended(file: str, size, how: str, done: int) -> None:
        entry = data["pending"].get(file)
        if entry is None or entry["size"] != size:
            return
        grams: dict[int, float] = {}
        for slot, g in used([{int(s): v for s, v in p.items()} for p in entry["parts"]], done, how == "complete").items():
            if (ident := entry["spools"].get(str(slot))) is not None:
                grams[ident] = grams.get(ident, 0.0) + g
        del data["pending"][file]                   # before the request: never counted twice
        store()

        def write(_tick):
            server = Server(data["address"])
            for ident, g in grams.items():
                server.use(ident, g)

        def then(_result, error) -> None:
            if error is not None:
                win.snackbar.show_message(f"Spool not updated: {error}")
            else:
                win.snackbar.show_message("\n".join(f"{g:.0f} g taken off spool {ident}" for ident, g in grams.items()))
                read()
        run(write, then)
    win.printer_page.ended.connect(ended)

    def stopped(_session, state) -> None:           # printers that forget a print as soon as it is over
        job = jobs.find(state.file, state.size) if state.file else None
        if job is not None:
            ended(job.file, job.size, state.state, len(job.numbers) if state.state == "complete" else job.reached(state)[0])
    win.printer_page.stopped.connect(stopped)
