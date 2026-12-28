# Contributing

CeleauSlicer is under PolyForm Noncommercial, which is incompatible with the GPL and AGPL. One rule follows:

**Never copy, translate or closely follow the source code of Slic3r, PrusaSlicer, Bambu Studio, OrcaSlicer, Cura or any other GPL / AGPL project.** This includes porting it to another language and asking a tool to do so. Do not open their source while writing the same feature here.

Allowed: published papers, geometry textbooks, user documentation, comparing the *output* of these programs, and libraries under permissive licenses (MIT, BSD, Boost, Apache-2.0). LGPL libraries only as separate, replaceable files.

Before a push: `python -m unittest discover -s tests` ([run from source](docs/en/command-line.md)). A change of the engine needs a test on its G-code. Pictures of the documentation: `python tools/pictures.py`; file for the AI: `python tools/context.py`.

## The documentation is the Help tab

`docs/en` and `docs/fr` are shown in the program and on GitHub: one page per function, the same in both languages. After a change of a function, a setting or a status: `python tools/docs.py`, which rewrites heads, tables of settings and contents. The rest of a page is written by hand. `src/manual/__init__.py` lists the guides, `src/manual/places.py` says which page the “?” of a card or a window opens.

**Every page says what was really tested.** When a function has been printed, add its page to `PRINTED` in `src/manual/status.py`, with the date, the machine and the material. Never before.

## What helps most

**Print with it, and say what happened**, good or bad: [open an issue](https://github.com/Celeautech-Lab/CeleauSlicer/issues/new/choose). No part had been printed when this was published. Printer connections were only tried on simulated machines.

Texts and issues in English or French. A new text of the interface goes in English in the code, and in French in `src/ui/fr.py`; a test finds those that are missing.

## A plugin, or a feature here?

Anyone can write a plugin and publish it on their own, without asking: [docs/en/plugins.md](docs/en/plugins.md). The code of this repository is under one license and also distributed under commercial agreements: a contribution to it needs a written agreement with its author first. Open an issue before you write it.

`src/celeau_plugin.py` is a promise made to other people: nothing in it changes its name or its meaning without a new number of interface.

## Features of `src/extras`

One feature = one module of `src/extras` + its test `tests/test_extra_<name>.py`. The docstring of `src/extras/__init__.py` lists what a module can declare; it finds its place in the interface through a few hooks (`add_page`, `add_tool`, `add_card`…), never the other way round: nothing outside the module names it.

- See them: `python tools/extras.py`
- **Always there, or a plugin?** Always there: what makes a print right (shape of the bed, checks before printing) and what any slicer has. `PLUGIN = True`: what only serves some printers, some trades or some tastes. It is then off until the user turns it on; `suits(seen)` says when to propose it
- Remove one for good: `python tools/extras.py --remove <name>` (its module, its test and its pages; the engine ignores a setting that is not there), which is tested for each of them
