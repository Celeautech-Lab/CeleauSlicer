"""Which page explains what is on the screen: titles of pages, cards and windows, menus. In English, as in the code.

A window or a tool opened by a module of ``src/extras`` finds its page by itself; a setting as well.
"""

from __future__ import annotations

import sys

TITLES = {
    # pages of the window
    "Prepare": "models", "Preview": "preview", "Series": "series", "Planning": "planning", "Transition": "transition", "Printer": "connect", "Plugins": "use-plugins",
    "Settings": "options", "Lab": "engineer", "Queue": "print_queue",
    # cards
    "Appearance": "options", "Time and costs": "planning", "Machine limits for the command line": "command-line", "Production in series": "series",
    "How much do you want to set yourself?": "simple-mode", "Profiles and backup": "profiles", "G-code from other slicers": "other-gcode", "Print by talking to an AI": "assistant",
    "Printers": "connect", "Print again": "series", "Plates": "models", "Print order": "series", "Split the output": "planning", "Presets": "transition",
    "Inter-part transition": "transition", "Adapt this block to your machine": "transition", "Installed by you": "use-plugins", "Material sheet": "engineer", "Parts of the plan": "experiments",
    "What acts": "experiments", "Best settings": "experiments", "Storage": "options", "Send a file": "connect",
    # windows
    "Allow an AI from the web or a phone": "assistant", "Connect an AI": "assistant", "Start this print?": "safety", "Test benches": "benches", "Best of the bench": "benches",
    "Filament changes and purge": "filaments", "Ejection assistant": "transition", "Fastest way to make a quantity": "series", "Generate G-code": "series", "Test bars of a material": "engineer",
    "Test of a part": "engineer", "Connection to a printer": "connect", "Material library": "profiles", "New plan": "experiments", "Install this plugin?": "use-plugins",
    "Color a height band": "brush", "Cut at a height": "cut_joints", "Send and print on several printers": "connect", "Export the profiles": "profiles", "Import profiles": "profiles",
    "Tag files": "other-gcode", "Your printer": "printer", "Validation report": "problems",
}
#: tab of the settings -> page of the reference
TABS = {"Favorites": "settings-levels#favorites", "Quality": "settings-quality", "Strength": "settings-strength", "Support": "settings-support", "Speed": "settings-speed", "Special": "settings-special",
        "Multi": "settings-multi", "Filament": "settings-filament", "Printer": "settings-printer", "Ejection": "settings-ejection"}


def of(title: str) -> str:
    """Page of a title, or of the function that is showing it; "" when there is none."""
    return TITLES.get(title) or feature()


def feature() -> str:
    """``feature:NAME`` or ``plugin:ID`` when a module of src/extras, or a plugin, is asking."""
    frame = sys._getframe(1)
    for _ in range(12):
        if frame is None:
            break
        name = frame.f_globals.get("__name__", "")
        if name.startswith("extras."):
            return f"feature:{name[7:]}"
        if name.startswith("celeau_user_"):
            return f"plugin:{name[12:]}"
        frame = frame.f_back
    return ""
