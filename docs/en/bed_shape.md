<!-- words: delta round bed origin center FlashForge -->
[Documentation](index.md) › Printers and everyday use

# Round beds and other origins

Deltas, and machines whose 0, 0 is not in the front left corner of the bed, such as the FlashForge printers. In the settings of the printer, group Machine; read by itself in a file made for your printer.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

*Always there.*

## How to use it

In the settings of the printer, group **Machine**:

- **Delta:** turn **Round bed** on. The bed sizes are then its diameter.
- **0, 0 in the middle of the bed** (deltas, FlashForge): give minus half the bed for its left and front edges.

These values are read by themselves in a file made for your printer.

## Settings

<!-- settings -->
| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="bed_round"></a>**Round bed**<br>`bed_round` | Bed X and Bed Y are its diameter. | turned off |  |
| <a id="bed_left"></a>**X of the left edge of the bed**<br>`bed_left` | In the coordinates of the printer. 0 for most of them; minus half the bed when 0, 0 is in the middle. | 0 mm | -5000 – 5000 |
| <a id="bed_front"></a>**Y of the front edge of the bed**<br>`bed_front` | In the coordinates of the printer. 0 for most of them; minus half the bed when 0, 0 is in the middle. | 0 mm | -5000 – 5000 |
<!-- /settings -->

## Limits

- A wrong origin prints half a bed away: check the first moves in the preview, then with the nozzle high.

## See also

<!-- see: printer connect -->
[Describe your printer](printer.md) · [Connect a printer](connect.md)
