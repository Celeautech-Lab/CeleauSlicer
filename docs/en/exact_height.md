<!-- words: z height precise layers rounding -->
[Documentation](index.md) › Quality of the print

# Exact height

A 10.1 mm part comes out at 10.1 mm, not 10.0 or 10.2: the last four layers share the difference. For the tallest object of the plate. In the layer settings.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

*A plugin: off until you turn it on in the Plugins page.*

## How to use it

Tab **Quality**, group **Layers**: turn **Exact height of the part** on. The last four layers become a little thinner or thicker, 12 % at most, so that a part of 10.1 mm comes out at 10.1 mm.

## Settings

<!-- settings -->
| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="exact_height"></a>**Exact height of the part**<br>`exact_height` | The last four layers become a little thinner or thicker, 12 % at most. When all the objects have the same layers, the tallest one decides. With one filament. For one object too. | turned off |  |
<!-- /settings -->

## Limits

- When all the objects have the same layers, the tallest one decides. With one filament.
- It cannot correct a first layer that is crushed or a Z axis that is wrong.

## See also

<!-- see: drawn_layers shrinkage -->
[Layer height drawn by hand](drawn_layers.md) · [Shrinkage of the material](shrinkage.md)
