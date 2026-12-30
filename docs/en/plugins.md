<!-- words: python develop api extension hook author license -->
[Documentation](index.md) › Plugins and AI

# Write a plugin

A Python file that adds settings, G-code, warnings, buttons or pages.

> **Tested on Windows.** Tried by hand on Windows 11. The Linux and macOS versions were only checked by automatic tests, never on a real computer.

No compiler, no other tool: write it, install it in the **Plugins** page, restart. Interface 1, **experimental**: it can change until real plugins have shown what is missing.

The quickest way: **Plugins → Write a plugin…** saves [a small one that works](../../assets/plugins/starter.py). Change it.

## The file

```python
from celeau_plugin import number

ID = "height_beep"        # small letters, digits and _. Never change it: the settings are kept under this name
TITLE = "Beep at a height"
TIP = "The printer beeps when the print reaches a height you choose."
VERSION = "1.0"
AUTHOR = "Your name"
LICENSE = "MIT"           # yours to choose
API = 1
LINK = "https://…"        # optional: the page of your plugin

SETTINGS = [number("height", "Beep at this height", 0, 0, 2000, "mm", "0 = never.")]

def before_layers(job):
    return [(job.settings["height"], "M300 S880 P200")] if job.settings["height"] else []
```

The first seven names are needed. They are read **without running the file**, so give plain values, not calculations.

## What it can do

Every function is optional.

| Function | When | Gives back |
| --- | --- | --- |
| `before_layers(job)` | while slicing | `[(height, G-code)]`, added before the first layer above this height |
| `gcode(text, job)` | at the end of the slicing | the whole G-code of the plate, changed |
| `check(plate, job)` | before slicing | `[text]`: warnings |
| `facts(plate, job, result)` | in the preview | `[text]`: lines |
| `start(app)` | once, when the window is ready | nothing: adds buttons and pages |

- `job.settings`: your settings. `job.slicer`: those of the slicer, read only (`layer_height`, `nozzle_diameter`, `bed_x`… the name of each one is in its tooltip).
- `plate.parts`: `name`, `size`, `copies`, `settings`, `slicer`, and `triangles()` for the mesh.
- `result`: `time_s`, `filament_mm`, `layers`, `height`.
- `app`: `add_tool`, `add_page`, `add_part`, `set`, `form`, `ask`, `message`, `load`, `save`, `plate`, `selected`, `window`, `tr`. Each one is explained in [celeau_plugin.py](../../src/celeau_plugin.py).

`gcode` and `before_layers` run beside the window, in another thread: do not touch the window from them.

Settings: `number`, `whole`, `yes_no`, `text`, `choice`. They appear in the **Special** tab, are saved with the series and the profiles, and `per_object=True` lets each part have its own.

A second example, that makes a part from a form: [wedge.py](../../assets/plugins/wedge.py).

## French

```python
FRENCH = """
Beep at this height => Biper à cette hauteur
"""
```

Write the plugin in English; these lines are shown to a French user. Without them, the English stays.

## Help page

```python
HELP = """
Turn it on, then give a height.

## Limits

- Your printer needs a buzzer.
"""
```

Optional, in Markdown: it becomes the page of your plugin in the **Help** tab, with its settings, and the **?** beside its name opens it. `HELP_FR` for the French one.

## Several files, other libraries

Put `plugin.py` and the rest in a `.zip`; inside, use `from .other import thing`. The application comes with the standard library of Python, NumPy and PySide6. Anything else has to be in the archive.

## Try it

```
CeleauSlicer --plugin my_plugin.py
```

loads the file for this time, without installing it. From the sources: `python src/main.py --plugin my_plugin.py`. An error is written in the Plugins page, with its line.

## What is refused

A plugin that changes the G-code is compared with what it was given. The slicing stops, with your name on the message, if it:

- heats more than the profile of the plate;
- moves out of the bed or under it;
- adds a `G28`, which could bring the nozzle down on a part;
- loses `; BODYSTART` or `; BODYEND`, where the series is cut.

This catches mistakes, not everything: the macros of a printer are not followed. The name and the version of the plugin are written at the top of the G-code.

## What a user risks

Python cannot hold a plugin in a cage: it has the rights of the person who runs it. The application says so, shows what the code seems to use (network, files, other programs), runs nothing before the agreement, and does not load a file that changed since. Make it easy to trust you: publish the source, and use only what you need.

`import slicer` or `import ui` works, but it is the inside of the application: the next version can break it, and the user is told. If something is missing in `celeau_plugin`, ask for it.

## License

**Your plugin is yours, under the license that you choose:** see [LICENSE-PLUGINS.md](../../LICENSE-PLUGINS.md). To sell one, ask first: it is a commercial use of CeleauSlicer. `celeau_plugin.py` and the examples are MIT: copy them freely. The rest of CeleauSlicer is not: do not copy it into a plugin under another license.

**GPL or AGPL.** The Free Software Foundation considers that a plugin which shares its data with the program that loads it forms [one combined program](https://www.gnu.org/licenses/gpl-faq.html#GPLPlugins) with it. CeleauSlicer is not under a compatible license. If all the code is yours, you can add an exception that allows it; if you took code from OrcaSlicer, PrusaSlicer or Cura, you cannot. This is not legal advice.
