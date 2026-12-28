"""A first plugin, to change into yours: a sound at a chosen height, to be called when something has to be done by hand.

Copy it, give it your own ID, then install it in the Plugins page. The guide: docs/en/plugins.md in the repository of CeleauSlicer.
This file is under the MIT License: your plugin can have any license.
"""

from celeau_plugin import number, whole

ID = "height_beep"                  # small letters, digits and _: never change it afterwards, the settings are kept under this name
TITLE = "Beep at a height"
TIP = "The printer beeps when the print reaches a height you choose. Its firmware must know M300."
VERSION = "1.0"
AUTHOR = "Your name"
LICENSE = "MIT"
API = 1
LINK = ""                           # https:// page of your plugin, if there is one

SETTINGS = [
    number("height", "Beep at this height", 0, 0, 2000, "mm", "0 = never."),
    whole("times", "Number of beeps", 3, 1, 10),
]

FRENCH = """
Beep at a height => Bip à une hauteur
The printer beeps when the print reaches a height you choose. Its firmware must know M300. => L'imprimante bipe quand l'impression atteint une hauteur choisie. Son firmware doit connaître M300.
Beep at this height => Biper à cette hauteur
0 = never. => 0 = jamais.
Number of beeps => Nombre de bips
the beep is above the parts, you will not hear it => le bip est au-dessus des pièces, vous ne l'entendrez pas
"""

# The page of the plugin in the Help tab, in Markdown. HELP_FR is the French one. Both are optional.
HELP = """
1. Turn the plugin on, then restart.
2. Tab **Special**: give a height, and the number of beeps.

## Limits

- Without a buzzer, or without M300 in the firmware, nothing is heard.
"""
HELP_FR = """
1. Allumez le plugin, puis redémarrez.
2. Onglet **Spécial** : donnez une hauteur, et le nombre de bips.

## Limites

- Sans buzzer, ou sans M300 dans le firmware, on n'entend rien.
"""


def before_layers(job):
    """[(height, G-code)]: added before the first layer above this height."""
    s = job.settings
    return [(s["height"], "\n".join(["M300 S880 P200", "G4 P300"] * s["times"]))] if s["height"] else []


def check(plate, job):
    """Warnings, before the slicing."""
    top = max((part.size[2] for part in plate.parts), default=0)
    return ["the beep is above the parts, you will not hear it"] if job.settings["height"] > top > 0 else []
