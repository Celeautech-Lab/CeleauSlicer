"""What happens once a print is over: light off, macro, message on the computer."""

TITLE = "When a print is over"
TIP = "A message on the computer, the light of a Bambu Lab printer turned off, a command sent to a Klipper printer. For the prints followed on the Printer page, while the application is open."
ASKED = "Bambu Studio #1957 (77 votes) and #3997 (36)"
ORDER = 31
GROUP = "series"
PLUGIN = True

FRENCH = """
When a print is over => À la fin d'une impression
A message on the computer, the light of a Bambu Lab printer turned off, a command sent to a Klipper printer. For the prints followed on the Printer page, while the application is open. => Un message sur l'ordinateur, la lumière d'une Bambu Lab éteinte, une commande envoyée à une Klipper. Pour les impressions suivies sur la page Imprimante, tant que l'application est ouverte.
Message on the computer => Message sur l'ordinateur
Also when a print stops before its end. => Aussi quand une impression s'arrête avant la fin.
Turn off the light => Éteindre la lumière
Bambu Lab printers, after a print that went to its end. => Imprimantes Bambu Lab, après une impression terminée normalement.
Command for Klipper => Commande pour Klipper
After a print that went to its end, for example a macro that turns off a relay. Never a move: nobody checks that the way is free. => Après une impression terminée normalement, par exemple une macro qui coupe un relais. Jamais un mouvement : personne ne vérifie que la voie est libre.
{0}: print finished => {0} : impression terminée
{0}: print stopped before its end => {0} : impression arrêtée avant la fin
{0}: {1} not done, {2} => {0} : {1} non fait, {2}
light => lumière
command => commande
"""

NAME = "after_print"


def light_off(driver) -> None:
    """Bambu Lab: the flashing values are needed even to turn it off."""
    driver._session(lambda: driver._send({"system": {"command": "ledctrl", "led_node": "chamber_light", "led_mode": "off", "led_on_time": 500, "led_off_time": 500,
                                                     "loop_times": 0, "interval_time": 0}}))


def window(win):
    import extras
    from PySide6.QtWidgets import QLineEdit, QSystemTrayIcon
    from ui.i18n import tr
    from ui.widgets import Card, SwitchRow, label
    data = {"message": True, "light": False, "command": "", **extras.load(NAME)}

    def store() -> None:
        try:
            extras.save(NAME, data)
        except OSError as exc:
            win.snackbar.show_message(str(exc))
    card = Card("When a print is over", TIP, "check")
    for key, title, text in (("message", "Message on the computer", "Also when a print stops before its end."),
                             ("light", "Turn off the light", "Bambu Lab printers, after a print that went to its end.")):
        row = SwitchRow(title, text, data[key])
        row.switch.toggled.connect(lambda on, key=key: (data.update({key: on}), store()))
        card.body.addWidget(row)
    card.body.addWidget(label("Command for Klipper", "Strong"))
    card.body.addWidget(label("After a print that went to its end, for example a macro that turns off a relay. Never a move: nobody checks that the way is free.", "Muted", wrap=True))
    field = QLineEdit(data["command"])
    field.setAccessibleName("Command for Klipper")
    field.editingFinished.connect(lambda: (data.update(command=field.text().strip()), store()))
    card.body.addWidget(field)
    win.settings_page.add_card(card)
    tray = QSystemTrayIcon(win.windowIcon(), win) if QSystemTrayIcon.isSystemTrayAvailable() else None

    def stopped(session, state) -> None:
        name, good = session.link.name, state.state == "complete"
        if data["message"]:
            text = f"{name}: print finished" if good else f"{name}: print stopped before its end"
            win.snackbar.show_message(text)
            if tray is not None and not win.isActiveWindow():
                tray.show()
                tray.showMessage("CeleauSlicer", tr(text), win.windowIcon())
        driver = session.driver
        if not good or driver is None:
            return

        def order(work, what: str) -> None:
            session.run(lambda _tick: work(), lambda _r, error: error is not None and win.snackbar.show_message(f"{name}: {what} not done, {error}"))
        if data["light"] and session.link.kind == "bambu":
            order(lambda: light_off(driver), "light")
        if data["command"] and session.link.kind == "moonraker":
            order(lambda: driver.call("POST", "/printer/gcode/script", {"script": data["command"]}), "command")
    win.printer_page.stopped.connect(stopped)
