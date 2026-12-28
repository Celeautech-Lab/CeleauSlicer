<!-- words: small perimeter speed holes round -->
[Documentation](index.md) › Quality of the print

# Small contours slower

On a small circle the plastic is pulled inwards and has no time to cool: holes come out too small and oval. Slows the walls of the holes and pins under a radius that you choose. Speed tab.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

*Always there.*

## How to use it

Tab **Speed**: lower **Small contours** (50 % is a good start), and choose up to which radius it applies. The walls of small holes and pins are then printed slower.

## Settings

<!-- settings -->
| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="small_speed"></a>**Small contours**<br>`small_speed` | Share of the speed of the walls kept on small contours. 100 = not slowed; 50 is a good start. For one object too. | 100 % | 5 – 100 |
| <a id="small_radius"></a>**Small contours up to a radius of**<br>`small_radius` | Holes and pins under this radius are printed slower. For one object too. | 6.5 mm | 0 – 100 |
<!-- /settings -->

## Limits

- It takes a little time on parts with many holes.
- For the diameter itself, see [Size of the holes](holes.md).

## See also

<!-- see: holes overhang_steps -->
[Size of the holes](holes.md) · [Gradual slow-down on overhangs](overhang_steps.md)
