<!-- words: brick layers staggered interlayer strength -->
[Documentation](index.md) › Strength, supports and adhesion

# Brick layers

Every other inner wall is shifted up by half a layer, like bricks: the joints between the layers no longer line up. Needs two walls at least. In the wall settings.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

*A plugin: off until you turn it on in the Plugins page.*

![Cut of the walls, without and with](../../media/bricks.png)

## How to use it

Tab **Strength**, group **Walls**: turn **Walls laid like bricks** on, with two walls at least. Every other inner wall is shifted up by half a layer: the joints between the layers no longer line up.

Print two test bars, with and without, before you count on it: the [engineer mode](engineer.md) makes them.

## Settings

<!-- settings -->
| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="brick_layers"></a>**Walls laid like bricks**<br>`brick_layers` | Made to resist better between the layers: measure it on your own machine, with and without. Walls are printed in two passes, a little slower. Patents are discussed around this pattern, mostly in the United States: check before you sell parts made this way there. For one object too. | turned off |  |
<!-- /settings -->

## Limits

- What it brings on your machine is not known: only a test tells.
- Walls are printed in two passes, a little slower.
- Patents are discussed around this pattern in some countries: check before you sell parts made with it.

## See also

<!-- see: engineer dense_skin -->
[Engineer mode](engineer.md) · [Denser infill near the surfaces](dense_skin.md)
