"""Slices the current plate by itself once the user stops changing it."""

TITLE = "Slicing in the background"
TIP = "Slices the plate two seconds after your last change: the preview, the duration and the cost are ready when you open them. Turned on or off in the menu More."
ASKED = "Bambu Studio #1074"
ORDER = 32
GROUP = "comfort"
PLUGIN = True

FRENCH = """
Slicing in the background => Tranchage en arrière-plan
Slices the plate two seconds after your last change: the preview, the duration and the cost are ready when you open them. Turned on or off in the menu More. => Tranche le plateau deux secondes après votre dernier changement : l'aperçu, la durée et le coût sont prêts quand vous les ouvrez. S'active ou se coupe dans le menu Plus.
Slice in the background => Trancher en arrière-plan
"""

NAME, WAIT_MS = "background", 2000


def window(win):
    import extras
    from PySide6.QtCore import QTimer
    ws = win.ws
    timer = QTimer(win)
    timer.setSingleShot(True)
    timer.setInterval(WAIT_MS)
    state = {"tried": None}             # what could not be sliced is not tried again and again

    def ready() -> None:
        plate = ws.plate
        if not action.isChecked() or not ws.has_printer or plate.external or not any(i.kind == "part" for i in plate.items) or ws.project.is_current(plate):
            return
        if ws.busy:
            timer.start()
            return
        key = ws.project.slice_key(plate)
        if key != state["tried"] and not ws.project.problems(plate):
            state["tried"] = key
            ws.slice([plate])

    timer.timeout.connect(ready)

    def toggled(on: bool) -> None:
        try:
            extras.save(NAME, {"on": on})
        except OSError as exc:
            win.snackbar.show_message(str(exc))
        timer.start() if on else timer.stop()
    action = win.prepare_page.add_tool("Slice in the background", lambda: None, TIP)
    action.setCheckable(True)
    action.setChecked(extras.load(NAME).get("on", False) is True)
    action.toggled.connect(toggled)
    for signal in (ws.changed, ws.plate_changed):
        signal.connect(lambda *_a: action.isChecked() and timer.start())
    win.background = action
