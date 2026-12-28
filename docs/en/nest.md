<!-- words: nesting packing pack more parts plate outline -->
[Documentation](index.md) › Production in series

# Tight arrangement

Puts the parts into the hollows of each other and turns them, from their real outline instead of a rectangle: more parts on each plate. Also fills the bed with copies, and helps the search of the fastest quantity. Menu More.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

*A plugin: off until you turn it on in the Plugins page.*

![Tight arrangement: 9 and 26 L-shaped parts, 9 and 18 C-shaped parts on the same bed, 3 mm apart](../../media/nest.png)

## How to use it

1. Put the parts on the plate, then open **More** → **Tight arrangement…**.
2. Choose the distance between the parts, and whether the bed is filled with copies.

It also serves the search of the fastest quantity, in the menu of the plates.

## Limits

- To fill the bed, keep a single part on the plate.
- A plate with volumes (negative, infill zone…) is arranged without turning the parts, and is not filled.
- A part inside a hollow of another one is harder to take off by hand.

## See also

<!-- see: stack bed_wear series -->
[Stacked copies](stack.md) · [Wear of the bed](bed_wear.md) · [Print in series](series.md)
