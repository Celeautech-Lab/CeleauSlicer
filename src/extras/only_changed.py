"""Shows only the settings that were changed, at the level being edited, with the value they replace."""

TITLE = "Only the changed settings"
TIP = "A button next to the search shows only what you changed, on every tab at once. The undo arrow of a setting says which value it brings back."
ASKED = "Cura #3713; forums: too many settings to find one's way"
ORDER = 8
GROUP = "comfort"

FRENCH = """
Only the changed settings => Seulement les réglages modifiés
A button next to the search shows only what you changed, on every tab at once. The undo arrow of a setting says which value it brings back. => Un bouton à côté de la recherche montre seulement ce que vous avez modifié, dans tous les onglets à la fois. La flèche d'annulation d'un réglage dit quelle valeur elle remet.
Changed => Modifiés
Show only the settings changed at this level => Montrer seulement les réglages modifiés à ce niveau
Back to {0} => Revenir à {0}
Nothing changed at this level. => Rien de modifié à ce niveau.
yes => oui
no => non
"""


def equip(panel, base) -> None:
    """Adds the button to one editor. ``base(key)`` is the value that the undo arrow brings back."""
    from ui.i18n import tr
    from ui.settings_panel import shown
    from ui.widgets import Chip, label
    chip = Chip("Changed")
    chip.setCheckable(True)
    chip.setToolTip("Show only the settings changed at this level")
    panel.layout().itemAt(0).layout().insertWidget(1, chip)
    empty = label("Nothing changed at this level.", "Muted")
    empty.hide()
    panel._col.insertWidget(panel._col.count() - 1, empty)

    def apply(*_args) -> None:
        on = chip.isChecked()
        for b in panel._tabs.values():
            b.setEnabled(not on)
        empty.hide()
        if not on:
            return
        found = False
        for _page, box, members in panel._groups:
            some = False
            for key in members:
                changed = panel._values.get(key, (None, False))[1]
                panel.rows[key][1].setVisible(changed)
                some |= changed
            box.setVisible(some)
            found |= some
        panel.nothing.hide()
        empty.setVisible(not found)

    def toggled(on: bool) -> None:
        if on:
            panel.search.clear()
        else:
            panel._apply_filter()
        apply()
    chip.toggled.connect(toggled)
    panel.search.textChanged.connect(lambda text: chip.setChecked(False) if text else apply())
    panel.advanced.toggled.connect(apply)
    plain = panel.set_values

    def set_values(getter) -> None:
        plain(getter)
        apply()
        for key, (s, _line, _box, undo) in panel.rows.items():
            if panel._values.get(key, (None, False))[1] and not s.multiline:
                value = base(key)
                text = dict(s.choices).get(value, value) if s.choices else ("yes" if value else "no") if s.kind == "bool" else shown(s, value)
                undo.setProperty("raw", True)
                undo.setToolTip(tr("Back to {0}").replace("{0}", f"{tr(str(text)) or '—'} {s.unit}".strip()))
    panel.set_values = set_values
    panel.changed_only = chip


def window(win):
    from slicer import profiles, schema
    ws = win.ws

    def base(level: str):
        def value(key: str):
            scope = schema.BY_KEY[key].scope
            if level == "series":
                name = ws.preset_of(scope)
                return (profiles.get(scope, name) if name in profiles.names(scope) else schema.defaults(scope))[key]
            if level == "object" and key in ws.plate.overrides:
                return ws.plate.overrides[key]
            return ws.project.config[scope][key]
        return value
    for name, panel in win.prepare_page.editors.items():
        equip(panel, base(name.split(":")[0]))
    win.prepare_page._fill_editor()
