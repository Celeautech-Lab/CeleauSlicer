<!-- words: scarf seam hidden seam joint -->
[Documentation](index.md) › Quality of the print

# Bevelled seam

On round and smooth walls, the line starts by rising from nothing and ends by thinning over its own start: no more vertical line to feel. Sharp corners keep the usual seam, better hidden there. In the seam settings.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

*Always there.*

## How to use it

Tab **Quality**, group **Seam**: turn **Bevelled seam on smooth walls** on. The outer wall starts by rising from nothing and ends by thinning over its own start.

Set the flow and the pressure advance first: without them, the slope shows more than the seam it replaces.

## Settings

<!-- settings -->
| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="scarf_seam"></a>**Bevelled seam on smooth walls**<br>`scarf_seam` | Needs a well set pressure advance and flow: otherwise the slope shows more than the seam it replaces. For one object too. | turned off |  |
| <a id="scarf_length"></a>**Length of the bevel**<br>`scarf_length` | Longer: a gentler slope, less visible. For one object too. | 12 mm | 2 – 100 |
| <a id="scarf_angle"></a>**Sharp corner from**<br>`scarf_angle` | Above this angle at the seam, the usual seam is kept. For one object too. | 35 ° | 5 – 180 |
<!-- /settings -->

## Limits

- Sharp corners keep the usual seam, better hidden there.

## See also

<!-- see: small_walls benches -->
[Small contours slower](small_walls.md) · [Test benches](benches.md)
