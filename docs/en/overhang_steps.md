<!-- words: overhang speed fan gradual -->
[Documentation](index.md) › Quality of the print

# Gradual slow-down on overhangs

Speed and fan follow the share of the line that hangs, by quarters, between those of the wall and those of an overhang. Without it, a line slows down only once its middle is over nothing. In the wall settings.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

*Always there.*

## How to use it

Tab **Strength**, group **Walls**: turn **Overhangs: gradual slow-down** on. Speed and fan then follow the share of the line that hangs, by quarters, between those of the wall and those of an overhang.

## Settings

<!-- settings -->
| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="overhang_gradual"></a>**Overhangs: gradual slow-down**<br>`overhang_gradual` | A quarter of the line in the air: a third of the way to the overhang speed and fan. Half: two thirds. More: all the way. For one object too. | turned off |  |
<!-- /settings -->

## Limits

- The two ends are the speeds and the fan that you set for the walls and for the overhangs: set them first.

## See also

<!-- see: bare_bridges arc_overhangs small_walls -->
[No support under the bridges](bare_bridges.md) · [Overhangs in arcs, without support](arc_overhangs.md) · [Small contours slower](small_walls.md)
