<!-- words: scale weight flow ratio drift under extrusion -->
[Documentation](index.md) › Production in series

# Weigh the parts

Compares the mass of printed parts with the predicted one: corrects the flow ratio, and shows a drift or a bad part in a series. Menu More.

> **Not tested with printed parts.** The calculation is checked by automatic tests. No printed part was measured.

*A plugin: off until you turn it on in the Plugins page.*

## How to use it

1. Print one or several parts of the plate, then open **More** → **Weigh the parts…**.
2. Type the masses in grams, in the order of printing.
3. One part gives the flow ratio; several show a drift along the series, or the part that is off.

## With a scale on the printer

When the [Scales](scales.md) plugin is connected, **Read from the scale** fills in the masses of the last series.

## Limits

- The density of the filament must be right: 1 % of error on it is 1 % on the flow ratio.
- Weigh solid parts of 20 g or more, on a scale of 0.01 g.

## See also

<!-- see: shrinkage benches series -->
[Shrinkage of the material](shrinkage.md) · [Test benches](benches.md) · [Print in series](series.md)
