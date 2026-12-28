<!-- words: tower wobble bed slinger shake -->
[Documentation](index.md) › Quality of the print

# Slower as the part gets taller

Above a height you choose, speeds and accelerations go down little by little. For towers and thin parts on a bed that moves. In the speed settings.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

*A plugin: off until you turn it on in the Plugins page.*

## How to use it

Tab **Speed**, group **Tall parts**: choose the height where the slow-down starts, the one where it is complete, and the share of the speed kept there.

## Settings

<!-- settings -->
| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="tall_from"></a>**Slow down from**<br>`tall_from` | 0 = never. Speeds and accelerations go down from this height. | 0 mm | 0 – 5000 |
| <a id="tall_full"></a>**Slowest at**<br>`tall_full` | Height where the lowest speed is reached. | 250 mm | 0 – 5000 |
| <a id="tall_percent"></a>**Lowest speed**<br>`tall_percent` | Share of the normal speeds and accelerations kept at that height. | 50 % | 5 – 100 |
<!-- /settings -->

## Limits

- It slows the whole plate, not one object: see [Settings by height](height_ranges.md) for a single one.

## See also

<!-- see: height_ranges print_check -->
[Settings by height](height_ranges.md) · [Check before printing](print_check.md)
