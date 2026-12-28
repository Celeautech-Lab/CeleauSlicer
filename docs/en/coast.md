<!-- words: coasting ooze pellet screw pressure -->
[Documentation](index.md) › Quality of the print

# Early stop at the end of the lines

Stops the extruder a little before the end of a line when the head then leaves: the pressure left in the nozzle finishes the line instead of leaking during the travel. For pellet heads, which cannot really retract, and large nozzles. In the retraction settings of the printer, with its test bench.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

*A plugin: off until you turn it on in the Plugins page.*

## How to use it

1. Print the bench **early stop at the end of the lines**.
2. In the printer settings, group **Retraction**, give **Stop pushing before the end** the volume of the best tile.

## Settings

<!-- settings -->
| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="coast_volume"></a>**Stop pushing before the end**<br>`coast_volume` | Volume left to the pressure at the end of a line, before a travel out of the part. Never more than a quarter of the line. Too much leaves a hole at the end of the lines. 0 = none. Often not needed with the pressure advance. | 0 mm³ | 0 – 5000 |
<!-- /settings -->

## Limits

- Never more than a quarter of the line. Too much leaves a hole at the end of the lines.
- Often not needed with the pressure advance.

## See also

<!-- see: feed restart_extra benches -->
[Other filament diameters and pellet heads](feed.md) · [Extra length after a retraction](restart_extra.md) · [Test benches](benches.md)
