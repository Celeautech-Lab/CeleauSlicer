<!-- words: ABS ASA nylon warp size too small scale -->
[Documentation](index.md) › Quality of the print

# Shrinkage of the material

Prints the part larger by what the material loses when it cools down. In the settings of the filament: print a bar of 100 mm, measure it, type what is missing.

> **Not tested with printed parts.** The calculation is checked by automatic tests. No printed part was measured.

*Always there.*

## How to use it

1. Print a bar of 100 mm, let it cool, measure it.
2. In the settings of the filament, type what is missing, in mm.
3. Measure the height as well: it often shrinks less than X and Y.

## Settings

<!-- settings -->
| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="shrink_xy"></a>**Shrinkage in X and Y**<br>`shrink_xy` | What is missing on a bar of 100 mm, in mm. The bar must be long: a wall that is too thick or a hole that is too small is not shrinkage. 0 = not corrected. | 0 % | -5 – 10 |
| <a id="shrink_z"></a>**Shrinkage in Z**<br>`shrink_z` | Often smaller than in X and Y: measure it as well. | 0 % | -5 – 10 |
<!-- /settings -->

## Limits

- The bar must be long. A wall that is too thick or a hole that is too small is not shrinkage.

## See also

<!-- see: holes exact_height weigh_parts -->
[Size of the holes](holes.md) · [Exact height](exact_height.md) · [Weigh the parts](weigh_parts.md)
