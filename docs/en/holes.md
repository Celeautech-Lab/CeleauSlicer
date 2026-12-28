<!-- words: hole compensation tolerance fit diameter too small -->
[Documentation](index.md) › Quality of the print

# Size of the holes

Widens the holes alone, without touching the outside of the part, and only up to a diameter you choose. Print a plate with holes, measure them, enter what is missing. In the precision settings.

> **Not tested with printed parts.** The calculation is checked by automatic tests. No printed part was measured.

*Always there.*

## How to use it

1. Print a plate with holes of several diameters, and measure them.
2. Tab **Quality**, group **Precision**: type what is missing on the diameter in **Widen the holes by**.
3. If only the small ones are wrong, give the largest diameter to correct.

## Settings

<!-- settings -->
| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="hole_compensation"></a>**Widen the holes by**<br>`hole_compensation` | On the diameter. Vertical holes only: what is missing between the model and the calliper. For one object too. | 0 mm | -1 – 1 |
| <a id="hole_max"></a>**Holes up to**<br>`hole_max` | Diameter of the largest hole that is widened. 0 = all of them. For one object too. | 0 mm | 0 – 1000 |
<!-- /settings -->

## Limits

- Vertical holes only. The outside of the part is not touched.

## See also

<!-- see: small_walls shrinkage measure -->
[Small contours slower](small_walls.md) · [Shrinkage of the material](shrinkage.md) · [Measure](measure.md)
