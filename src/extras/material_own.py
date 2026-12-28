"""Settings that a material decides, in place of the printer and of the process: retraction of a TPU, speeds of a PETG…"""

from __future__ import annotations

import json

TITLE = "Settings of a material"
TIP = "Lets a filament profile decide any setting of the retraction and of the process: a soft material pulls less, a slow one prints slower. They follow the filament from one plate to the other. In the menu of the filament."
ASKED = "OrcaSlicer #12401; retraction by filament: standard in PrusaSlicer, OrcaSlicer and Bambu Studio"
ORDER = 5
GROUP = "quality"

KEY = "own_settings"
SETTINGS = (("filament", "Filament", "Material", [
    (KEY, "Settings of this material", "", {"hidden": True}),
]),)

FRENCH = """
Settings of a material => Réglages d'une matière
Lets a filament profile decide any setting of the retraction and of the process: a soft material pulls less, a slow one prints slower. They follow the filament from one plate to the other. In the menu of the filament. => Laisse un profil de filament décider de n'importe quel réglage de rétraction ou d'impression : une matière souple rétracte moins, une matière lente s'imprime plus lentement. Ces réglages suivent le filament d'un plateau à l'autre. Dans le menu du filament.
Settings of this material => Réglages de cette matière
Settings of this material… => Réglages de cette matière…
Settings of {0} => Réglages de {0}
What is changed here takes the place of the printer and process profiles each time this filament is used. The settings of a plate or of an object still win. => Ce qui est changé ici remplace les profils d'imprimante et d'impression chaque fois que ce filament est utilisé. Les réglages d'un plateau ou d'un objet gardent le dernier mot.
With several filaments in one plate, each one keeps its own retraction and speeds; the rest follows the filament of the object. => Avec plusieurs filaments sur un plateau, chacun garde sa rétraction et ses vitesses ; le reste suit le filament de l'objet.
Nothing changed yet => Rien de changé pour l'instant
Changed: {0} => Changés : {0}
{0} decides: {1} => {0} décide : {1}
Save the filament profile to keep them => Enregistrez le profil de filament pour les garder
"""


def allowed(s) -> bool:
    return not s.hidden and not s.multiline and (s.scope == "printer" and s.group == "Retraction" or s.scope == "process" and s.page != "Multi")


def parse(text: str) -> dict:
    """{setting: value}, whatever is wrong left out."""
    from slicer import schema
    out = {}
    try:
        for k, v in json.loads(text or "{}").items():
            if k in schema.BY_KEY and allowed(schema.BY_KEY[k]):
                try:
                    out[k] = schema.coerce(k, v)
                except ValueError:
                    pass
    except (ValueError, TypeError, AttributeError):
        return {}
    return out


def own(config: dict) -> dict:
    return {**config, **parse(config[KEY])} if config.get(KEY) else config


def own_keys(config: dict) -> list[str]:
    return list(parse(config.get(KEY, "")))


def facts(project, plate, result) -> list[str]:
    from slicer import bench
    from ui.i18n import tr
    out = []
    for f in project.filaments if not plate.external else ():
        if mine := parse(f["config"].get(KEY, "")):
            out.append(f"{f['preset']} decides: " + ", ".join(bench._text(k, v, tr) for k, v in mine.items()))
    return out


def window(win) -> None:
    from slicer import bench, schema
    from ui import dialogs
    from ui.i18n import tr
    from ui.settings_panel import SettingsPanel
    from ui.widgets import label
    ws = win.ws

    def edit() -> None:
        own_ = parse(ws.config_of(schema.FILAMENT).get(KEY, ""))
        dlg = dialogs.Dialog(win, f"Settings of {ws.preset_of(schema.FILAMENT)}", "settings", width=640)
        dlg.body.addWidget(label("What is changed here takes the place of the printer and process profiles each time this filament is used. The settings of a plate or of an object still win.", "Muted", wrap=True))
        if ws.project.extra:
            dlg.body.addWidget(label("With several filaments in one plate, each one keeps its own retraction and speeds; the rest follows the filament of the object.", "Muted", wrap=True))
        said = label("", "Strong", wrap=True)
        dlg.body.addWidget(said)
        panel = SettingsPanel(("printer", "process"), only=allowed)
        panel.setMinimumHeight(420)
        dlg.body.addWidget(panel, 1)
        error = label("", "Muted", wrap=True)
        dlg.body.addWidget(error)
        base = {**ws.project.config["printer"], **ws.project.config["process"]}

        def show() -> None:
            panel.set_values(lambda k: (own_.get(k, base[k]), k in own_))
            said.setText("Changed: " + ", ".join(bench.name(k, tr) for k in own_) if own_ else "Nothing changed yet")

        def change(key, value) -> None:
            own_[key] = value
            show()

        def undo(key) -> None:
            own_.pop(key, None)
            show()
        panel.edited.connect(change)
        panel.reset.connect(undo)
        panel.invalid.connect(error.setText)
        show()
        panel.show_page("Printer")
        dlg.panel, dlg.own = panel, own_
        dlg.add_button("cancel", "Cancel", "outlined")
        dlg.add_button("use", "Use", "filled")
        dlg.exec()
        if dlg.result_key == "use":
            ws.set_value("series", KEY, json.dumps(own_, separators=(",", ":"), sort_keys=True) if own_ else "")
            if own_:
                win.snackbar.show_message("Save the filament profile to keep them")
    page = win.prepare_page
    page.material_menu.insertAction(page.material_menu.actions()[1], page.material_menu.addAction("Settings of this material…", edit))
    win.edit_material = edit
