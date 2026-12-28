"""Learns how long the prints really last on each printer, and corrects the estimates.

The duration of every print that goes to its end is compared with its estimate. The correction is the median of the
last ones: one odd print does not move it. It belongs to the printer profile, whatever the machine is called.
"""

from __future__ import annotations

import statistics
import time

TITLE = "Real print times"
TIP = "Compares each finished print with its estimate, then corrects the durations of this printer: preview, planning, expected end. Prints with a pause are left out."
ASKED = "OrcaSlicer #5796; Bambu Lab forum: estimates that are always wrong by the same share"
ORDER = 4
GROUP = "series"

FRENCH = """
Real print times => Durées réelles
Compares each finished print with its estimate, then corrects the durations of this printer: preview, planning, expected end. Prints with a pause are left out. => Compare chaque impression finie à son estimation, puis corrige les durées de cette imprimante : aperçu, planning, fin prévue. Les impressions avec une pause sont ignorées.
Correct the planning => Corriger le planning
Series, planning and expected end use the measured durations, once {0} prints are known. => Série, planning et fin prévue utilisent les durées mesurées, dès que {0} impressions sont connues.
No finished print yet => Aucune impression finie pour l'instant
{0}: {1} % over {2} print(s) => {0} : {1} % sur {2} impression(s)
Forget the measurements => Oublier les mesures
About {0} on this printer, measured over {1} prints => Environ {0} sur cette imprimante, mesuré sur {1} impressions
Duration learnt: {0} instead of {1} => Durée apprise : {0} au lieu de {1}
"""

NAME = "true_times"
KEEP, ENOUGH, SHORTEST_S = 12, 3, 300


def factor(ratios: list[float]) -> float:
    """Correction of the estimates, 1 while too few prints are known."""
    return statistics.median(ratios) if len(ratios) >= ENOUGH else 1.0


def learn(data: dict, profile: str, estimate: float, real: float) -> bool:
    """Keeps one print; False when it says nothing about the machine."""
    if min(estimate, real) < SHORTEST_S or not 0.5 < real / estimate < 3:      # stopped clock, wrong file
        return False
    data.setdefault("ratios", {}).setdefault(profile, []).append(round(real / estimate, 4))
    del data["ratios"][profile][:-KEEP]
    return True


def facts(project, plate, result):
    import extras
    import gcode_meta
    ratios = extras.load(NAME).get("ratios", {}).get(project.presets["printer"], [])
    if result is None or len(ratios) < ENOUGH:
        return []
    return [f"About {gcode_meta.format_duration(result.time_s * factor(ratios))} on this printer, measured over {len(ratios)} prints"]


def window(win):
    import dataclasses

    import extras
    import gcode_meta
    import jobs
    from ui.widgets import Button, Card, SwitchRow, label

    data = {"correct": True, "ratios": {}, "files": {}, **extras.load(NAME)}
    seen: dict[str, dict] = {}              # printer -> {start, paused} of the print under way

    def store() -> None:
        try:
            extras.save(NAME, data)
        except OSError as exc:
            win.snackbar.show_message(str(exc))
        show()

    card = Card("Real print times", TIP, "clock")
    use = SwitchRow("Correct the planning", f"Series, planning and expected end use the measured durations, once {ENOUGH} prints are known.", data["correct"])
    card.body.addWidget(use)
    text = label("", "Muted", wrap=True)
    card.body.addWidget(text)
    forget = Button("Forget the measurements", "trash", "text")
    card.body.addWidget(forget)
    win.settings_page.add_card(card)

    def show() -> None:
        from ui.i18n import tr
        lines = [tr(f"{name}: {100 * (statistics.median(r) - 1):+.0f} % over {len(r)} print(s)") for name, r in data["ratios"].items() if r]
        text.setProperty("raw", bool(lines))
        text.setText("\n".join(lines) or "No finished print yet")
        forget.setVisible(bool(lines))

    def changed() -> None:
        win.sequence_page.refresh_estimates()
        win.planning_page.refresh()
    use.switch.toggled.connect(lambda on: (data.update(correct=on), store(), changed()))
    forget.clicked.connect(lambda: (data.update(ratios={}), store(), changed()))
    show()

    def now() -> float:
        return factor(data["ratios"].get(win.ws.project.presets["printer"], [])) if data["correct"] else 1.0

    # ---- the durations of the series, wherever they are used
    plain = win.sequence_page.series_parts

    def corrected():
        f = now()
        return plain() if f == 1 else [(dataclasses.replace(m, time_s=m.time_s * f) if m.time_s else m, c) for m, c in plain()]
    win.sequence_page.series_parts = corrected

    def generated(_plan, output) -> None:
        for path in output:
            data["files"][path.name] = {"profile": win.ws.project.presets["printer"], "factor": now()}
        for old in list(data["files"])[:-60]:
            del data["files"][old]
        store()
    win.sequence_page.generated.connect(generated)

    # ---- the clock of each printer
    def follow(session) -> None:
        s, key = session.state, session.link.id
        if s is None or not s.file or s.state not in ("printing", "paused"):
            return
        if key not in seen or seen[key]["file"] != s.file:
            seen[key] = {"file": s.file, "start": time.monotonic() if (s.progress or 0) < 0.02 else None, "paused": False}
        seen[key]["paused"] |= s.state == "paused"

    def stopped(session, state) -> None:
        run = seen.pop(session.link.id, None)
        job = jobs.find(state.file, state.size) if state.file else None
        if state.state != "complete" or run is None or run["paused"] or job is None or not job.times:
            return
        real = state.elapsed or (time.monotonic() - run["start"] if run["start"] is not None else None)
        made = data["files"].get(job.file)
        if real and made:
            estimate = job.times[-1] / made["factor"]
            if learn(data, made["profile"], estimate, real):
                store()
                changed()
                win.snackbar.show_message(f"Duration learnt: {gcode_meta.format_duration(real)} instead of {gcode_meta.format_duration(estimate)}")
    page, added = win.printer_page, page_add(win.printer_page, follow)
    for s in page.sessions.values():
        added(s)
    page.stopped.connect(stopped)


def page_add(page, follow):
    """Listens to every printer, those added later included."""
    def listen(session) -> None:
        session.changed.connect(lambda: follow(session))
    before = page._add

    def add(link):
        session = before(link)
        listen(session)
        return session
    page._add = add
    return listen
