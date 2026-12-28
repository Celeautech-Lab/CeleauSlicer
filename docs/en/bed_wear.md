<!-- words: PEI coating adhesion worn place -->
[Documentation](index.md) › Production in series

# Wear of the bed

Map of the places of the bed already used by your prints. Moves the plate to the least used one, or each part of a series to a different one, so that the coating lasts longer. Menu More.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

*A plugin: off until you turn it on in the Plugins page.*

## How to use it

1. Print from this application: the map counts the parts whose first layer touched each square of 5 mm, for each printer profile.
2. Open **More** → **Wear of the bed…** to see it, move the plate to the least used place, or give each part of a series a different one.

## Limits

- Only the prints started from here are counted.
- Moving the parts of a series only works for the G-code made here, and inside the bed.

## See also

<!-- see: nest belt_peel -->
[Tight arrangement](nest.md) · [Thinnest part for the belt](belt_peel.md)
