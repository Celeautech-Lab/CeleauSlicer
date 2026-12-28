<!-- words: pause nut magnet bearing embed -->
[Documentation](index.md) › Making and changing parts

# Pause to put something inside

Finds the pockets that the print will close and pauses just before: put a nut, a magnet or a bearing, then resume. Also pauses at any height. Menu More.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

*A plugin: off until you turn it on in the Plugins page.*

## How to use it

1. Open **More** → **Pause for an insert…**: the pockets that the print will close are listed.
2. Tick those where you put something: the printer pauses just before the roof.
3. For a pause anywhere else, type the heights in **Pause at these heights**, tab **Special**, or use the button of the preview.

## Settings

<!-- settings -->
| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="pause_heights"></a>**Pause at these heights**<br>`pause_heights` | In mm, separated by spaces, for example 12.4 20. The printer stops before the first layer above. In a series, every part stops there. | — |  |
<!-- /settings -->

## Limits

- What you put in must stay under the edge of the pocket: the nozzle passes just above it.
- A magnet must be glued, or it jumps to the nozzle.
- In a series, every part stops there.

## See also

<!-- see: preview filaments -->
[Preview](preview.md) · [Several filaments in one part](filaments.md)
