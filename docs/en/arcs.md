<!-- words: arc welder G2 G3 file size -->
[Documentation](index.md) › Printers and everyday use

# Arcs in the G-code (G2, G3)

Writes the curves as arcs: a much smaller file, that a slow connection or an old board follows without stopping. Useless with Klipper, which cuts them again. In the G-code settings of the printer.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

*Always there.*

## How to use it

In the settings of the printer, group **G-code**: turn **Write arcs (G2, G3)** on. The file gets much smaller, which helps a slow connection or an old board.

## Settings

<!-- settings -->
| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="arc_fitting"></a>**Write arcs (G2, G3)**<br>`arc_fitting` | Your firmware must know them: ARC_SUPPORT for Marlin, a [gcode_arcs] section for Klipper. Klipper cuts them into pieces of 1 mm when “resolution” is not written there: rougher than without arcs. Not used on a spiral vase. | turned off |  |
| <a id="arc_tolerance"></a>**Distance to the real path**<br>`arc_tolerance` | Largest distance between an arc and the lines that it replaces. | 0.02 mm | 0.002 – 0.5 |
<!-- /settings -->

## Limits

- Your firmware must know them: `ARC_SUPPORT` for Marlin, a `[gcode_arcs]` section for Klipper.
- Useless with Klipper, which cuts them again.
- Not used on a spiral vase.

## See also

<!-- see: printer binary_gcode -->
[Describe your printer](printer.md) · [Binary G-code (.bgcode)](binary_gcode.md)
