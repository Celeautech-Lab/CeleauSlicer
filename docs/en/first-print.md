<!-- words: start begin tutorial beginner first -->
[Documentation](index.md) › Get started

# First print

From an empty window to a part on the bed, in six steps.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

The first time, CeleauSlicer asks for your language and whether you want its guide. **I am using CeleauSlicer for the first time** shows these steps in the real window, on your own part or on a cube of 20 mm. It can be stopped at any time, and started again with **Guided tour**, at the top of the Help tab.

![The guide, in the window](../../media/tour.png)

1. **Describe your printer.** The guide opens the window; without the guide, it opens when the application starts, as long as there is no printer. Best way: read a file made for this printer by the slicer that you already use. See [Describe your printer](printer.md).
2. **Add a small part** that you know well: button **Add models**, or drop the file on the plate. A cube of 20 mm is a good choice.
3. **Choose the filament** that is really on the spool, and the process profile.
4. **Slice** with **Slice plate** (`Ctrl+R`).
5. **Read the preview** layer by layer, and the first lines of the G-code: heating, homing, purge. Compare them with a file that already prints well.
6. **Export the plate**, print it, and stay beside the machine for the first layers, a hand near the switch.

Then let **Set up my printer…** set your profiles, test after test: see [Set up my printer](tune_printer.md).

## If something looks wrong

See [Problems and messages](problems.md). And please [tell us](https://github.com/Celeautech-Lab/CeleauSlicer/issues/new/choose), good or bad: no part had been printed when this version came out.

## See also

[Simple mode](simple-mode.md) · [The window](window.md) · [Safety](safety.md)
