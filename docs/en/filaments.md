<!-- words: multicolor multimaterial AMS MMU toolchanger purge tower color paint -->
[Documentation](index.md) › Prepare a plate

# Several filaments in one part

For AMS-like changers, tool changers, or changes by hand.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

![Several filaments](../../media/multicolor.png)

1. Press **Add a filament**, up to 16. Each has its own material settings and color.
2. Give them: to an object, to each body of a part (STEP or 3MF with several solids, or objects assembled into one), to a painted area (brush, whole face, height band), or to a function (walls, infill, supports, support interface). Standard colors of 3MF and OBJ files are read.
3. In the printer settings, choose how your machine changes of filament, and read the lines to add to the start G-code.
4. **Changes…** shows the purge volume of every pair. They are *estimated* from the colors and the materials: lower them from your own tests.
5. Slice, then read in the preview the number of changes, the grams of every filament, and how much of them is purge.

The order of the filaments is chosen to make as few changes as possible. The purge goes on a tower, partly into the infill or the supports if you ask for it, or in the machine.

| Changer | Written by the slicer | Source |
| --- | --- | --- |
| Firmware or macros with `T0`, `T1`… | `T` command, purge on the tower | — |
| Happy Hare | `T`, plus `MMU_START_SETUP` lines to add to your start G-code | [Slicer setup](https://github.com/moggieuk/Happy-Hare/wiki/Slicer-Setup) |
| AFC (Box Turtle…) | `T`, with `PURGE_LENGTH` for its poop macro | [Slicer config](https://www.armoredturtle.xyz/docs/initial-startup/09-slicer-config.html) |
| Creality CFS | `T`, purge by the firmware | [T command](https://wiki.creality.com/en/software/6-0/t-command) |
| Tool changer, IDEX | preheat, then `T`; only a small prime | [StealthChanger](https://sdylewski.github.io/StealthChanger/SoftwareAndConfig/Slicers) |
| By hand | pause and message | — |
| Bambu Lab X1 / P1 with AMS | sequence published by users; start G-code and sending are not provided | [forum](https://forum.bambulab.com/t/bambu-x1-and-p1-minimal-toolchange-g-code/46511) |

The change G-code can be edited.

## Limits

- **Start with a small part of two colors**, after reading the G-code.
- Changing color at every layer often purges more plastic than the part holds.
- Not supported: changers that need the slicer to shape the tip of the filament (Prusa MMU2 / MMU3). Not checked: QIDI Box, Anycubic ACE, Elegoo Canvas, FlashForge IFS.
- In a series, the purge tower has to leave the bed too.

## See also

[Settings](settings-multi.md) · [Layers of two colors in turn](mix_filaments.md) · [Interlocking of two materials](interlock.md)
