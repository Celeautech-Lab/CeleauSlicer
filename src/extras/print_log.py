"""Log of the prints: what was printed, on what, how long, how much, and whether it went to its end."""

from __future__ import annotations

import csv
import re
from datetime import datetime

TITLE = "Print log"
TIP = "Keeps every print followed here: date, printer, file, result, duration, filament and cost. Totals by month, success rate, export to a spreadsheet. A button on the Printer page opens it."
ASKED = "Print farms and small businesses; Bambu Studio only keeps it in its cloud"
ORDER = 13
GROUP = "series"
PLUGIN = True

FRENCH = """
Print log => Journal d'impression
Keeps every print followed here: date, printer, file, result, duration, filament and cost. Totals by month, success rate, export to a spreadsheet. A button on the Printer page opens it. => Garde chaque impression suivie ici : date, imprimante, fichier, résultat, durée, filament et coût. Totaux par mois, taux de réussite, export vers un tableur. Un bouton de la page Imprimante l'ouvre.
Print log… => Journal d'impression…
Everything => Tout
Date => Date
Printer => Imprimante
Parts => Pièces
Result => Résultat
Cost => Coût
Nothing printed yet. Prints are kept while the application is open and the printer connected. => Rien d'imprimé pour l'instant. Les impressions sont gardées tant que l'application est ouverte et l'imprimante connectée.
{0} print(s), {1} % went to their end · {2} · {3} · {4} => {0} impression(s), {1} % terminées · {2} · {3} · {4}
Export the log => Exporter le journal
Log exported => Journal exporté
Month => Mois
The filament and the cost of a print that stopped are estimated from its finished parts. => Le filament et le coût d'une impression arrêtée sont estimés d'après ses pièces finies.
"""

NAME, KEEP = "print_log", 5000
COLUMNS = ("date", "printer", "file", "result", "parts", "total", "seconds", "grams", "cost")


def grams_of(gcode: str) -> float:
    m = re.search(r"^; filament used \[g\] = ([\d.]+)", gcode[:20000], re.M)
    return float(m[1]) if m else 0.0


def totals(rows: list[dict]) -> dict:
    good = sum(r["result"] == "complete" for r in rows)
    return {"prints": len(rows), "good": round(100 * good / len(rows)) if rows else 0,
            **{k: sum(r[k] or 0 for r in rows) for k in ("seconds", "grams", "cost")}}


def write_csv(path, rows: list[dict]) -> None:
    """Semicolons and decimal commas: opens as it is in a French spreadsheet, and in the others once told."""
    with open(path, "w", encoding="utf-8-sig", newline="") as handle:
        out = csv.writer(handle, delimiter=";")
        out.writerow(COLUMNS)
        for r in rows:
            out.writerow([str(r[k]).replace(".", ",") if isinstance(r[k], float) else "" if r[k] is None else r[k] for k in COLUMNS])


def window(win):
    import costs
    import extras
    import gcode_meta
    import jobs
    import sequencer
    import settings
    import time
    from PySide6.QtWidgets import QAbstractItemView, QFileDialog, QHeaderView, QTableWidget, QTableWidgetItem
    from ui import dialogs
    from ui.i18n import tr
    from ui.printer_page import STATES
    from ui.widgets import Button, Combo, label
    data = {"rows": [], "files": {}, **extras.load(NAME)}
    began: dict[str, float] = {}

    def store() -> None:
        try:
            extras.save(NAME, data)
        except OSError as exc:
            win.snackbar.show_message(str(exc))

    def generated(plan, output) -> None:
        order = sequencer.expand(plan)
        own = {name: next((p for p in win.ws.project.plates if p.id == ident), None) for name, ident in win._files.items()}
        for path in output:
            job = jobs.find(path.name, path.stat().st_size)
            if job is not None:
                plates = [own.get(order[n - 1][0].name) for n in job.numbers]
                data["files"][job.file] = {"size": job.size, "grams": [round(grams_of(p.gcode or ""), 2) if p else 0 for p in plates],
                                           "pieces": [sum(len(i.copies) for i in p.items if i.kind == "part") or 1 if p else 1 for p in plates]}
        for old in list(data["files"])[:-60]:
            del data["files"][old]
        store()
    win.sequence_page.generated.connect(generated)

    def follow(session) -> None:
        s = session.state
        if s is not None and s.state == "printing" and session.link.id not in began:
            began[session.link.id] = time.monotonic()

    def stopped(session, state) -> None:
        start = began.pop(session.link.id, None)
        seconds = state.elapsed or (time.monotonic() - start if start is not None else None)
        job = jobs.find(state.file, state.size) if state.file else None
        made = data["files"].get(job.file) if job is not None else None
        done = total = grams = cost = None
        if job is not None:
            total = len(job.numbers)
            done = total if state.state == "complete" else min(total, job.reached(state)[0])
        if made is not None and made["size"] == job.size:
            grams = round(sum(made["grams"][:done]) + (0.5 * made["grams"][done] if done < total else 0), 1)
            pieces = sum(made["pieces"][:done])
            found = costs.compute(max(1, pieces), seconds, grams, {**settings.load_options(), "failure_pct": None})     # the failures have their own lines
            cost = round(found.total, 2) if found.lines else None
        data["rows"].append({"date": datetime.now().strftime("%Y-%m-%d %H:%M"), "printer": session.link.name, "file": state.file, "result": state.state,
                             "parts": done, "total": total, "seconds": round(seconds) if seconds else None, "grams": grams, "cost": cost})
        del data["rows"][:-KEEP]
        store()
    page = win.printer_page
    for s in page.sessions.values():
        s.changed.connect(lambda s=s: follow(s))
    before = page._add

    def add(link):
        s = before(link)
        s.changed.connect(lambda: follow(s))
        return s
    page._add = add
    page.stopped.connect(stopped)

    def show() -> None:
        dlg = dialogs.Dialog(win, "Print log", "sequence", width=900)
        rows = data["rows"][::-1]
        if not rows:
            dlg.body.addWidget(label("Nothing printed yet. Prints are kept while the application is open and the printer connected.", "Muted", wrap=True))
        month = Combo()
        month.setAccessibleName("Month")
        month.addItem("Everything", "")
        for m in dict.fromkeys(r["date"][:7] for r in rows):
            month.addItem(m, m)
        month.setVisible(bool(rows))
        dlg.body.addWidget(month)
        table = QTableWidget(0, 7)
        table.setHorizontalHeaderLabels(["Date", "Printer", "File", "Parts", "Result", "Duration", "Cost"])
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.verticalHeader().hide()
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        table.setMinimumHeight(320)
        table.setVisible(bool(rows))
        dlg.body.addWidget(table)
        summary = label("", "Strong", wrap=True)
        dlg.body.addWidget(summary)
        if rows:
            dlg.body.addWidget(label("The filament and the cost of a print that stopped are estimated from its finished parts.", "Muted", wrap=True))

        def chosen() -> list[dict]:
            return [r for r in rows if r["date"].startswith(month.currentData() or "")]

        def fill(*_a) -> None:
            table.setRowCount(0)
            for r in chosen():
                table.insertRow(table.rowCount())
                for c, text in enumerate((r["date"], r["printer"], r["file"], f"{r['parts']}/{r['total']}" if r["total"] else "", tr(STATES.get(r["result"], r["result"])),
                                          gcode_meta.format_duration(r["seconds"]) if r["seconds"] else "", f"{r['cost']:.2f} €" if r["cost"] else "")):
                    table.setItem(table.rowCount() - 1, c, QTableWidgetItem(text))
            t = totals(chosen())
            summary.setText(f"{t['prints']} print(s), {t['good']} % went to their end · {gcode_meta.format_duration(t['seconds'])} · {gcode_meta.format_mass(t['grams'])} · {t['cost']:.2f} €" if rows else "")
        month.activated.connect(fill)
        fill()
        dlg.table, dlg.summary = table, summary
        dlg.add_button("close", "Close", "outlined")
        if rows:
            dlg.add_button("export", "CSV…", "filled")
        dlg.exec()
        if dlg.result_key == "export":
            name, _ = QFileDialog.getSaveFileName(win, "Export the log", "journal.csv", "CSV (*.csv)")
            if name:
                try:
                    write_csv(name, chosen()[::-1])
                    win.snackbar.show_message("Log exported")
                except OSError as exc:
                    dialogs.error(win, "Not exported", str(exc))
    button = Button("Print log…", "sequence", "text")
    button.clicked.connect(show)
    page.tools.addWidget(button)
    win.show_print_log = show
