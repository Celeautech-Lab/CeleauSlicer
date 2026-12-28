<!-- words: gradual infill variable density skin -->
[Documentation](index.md) › Strength, supports and adhesion

# Denser infill near the surfaces

A light infill in the middle, a denser one along the walls or under the top surfaces: a part that bends works mostly near its skin, and a roof needs support close under it. In the infill settings.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

*A plugin: off until you turn it on in the Plugins page.*

## How to use it

Tab **Strength**, group **Denser infill near the surfaces**: give a width along the walls, a height under the top surfaces, or both, then the density there.

A part that bends works mostly near its skin, and a roof needs support close under it.

## Settings

<!-- settings -->
| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="dense_walls"></a>**Along the walls, over**<br>`dense_walls` | Width of the denser band. 0 = none. For one object too. | 0 mm | 0 – 500 |
| <a id="dense_top"></a>**Under the top surfaces, over**<br>`dense_top` | Height of the denser zone. 0 = none. For one object too. | 0 mm | 0 – 500 |
| <a id="dense_density"></a>**Density there**<br>`dense_density` | Twice or three times the normal density keeps the lines aligned, except with the gyroid. For one object too. | 30 % | 1 – 100 |
<!-- /settings -->

## Limits

- Twice or three times the normal density keeps the lines aligned, except with the gyroid.

## See also

<!-- see: tree_infill thick_infill brick -->
[Infill only under the ceilings](tree_infill.md) · [Infill every few layers](thick_infill.md) · [Brick layers](brick.md)
