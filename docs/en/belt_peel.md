<!-- words: belt conveyor release thickness flexible peel -->
[Documentation](index.md) › Production in series

# Thinnest part for the belt

On a belt, a part that is too thin and too flexible goes round the roller instead of coming off. Prints flat pads thicker and thicker, keeps in the printer the thinnest one that came off, then checks every part. Menu More.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

*A plugin: off until you turn it on in the Plugins page.*

![How many pads of each thickness came off](../../media/belt-pads.png)

## How to use it

1. Describe a printer with an ejection by belt, then open **More** → **Test pads for the belt…**.
2. Print the plate of pads, thicker and thicker, and eject them **as in a real series**.
3. Open the same window again and type how many of each thickness came off by themselves.
4. **Keep in the printer** writes the thinnest reliable thickness for this material, with one step of margin.

Every part is then checked before a series. A part that is not flat is compared by its bending stiffness: ribs along the belt count, ribs across it do not.

## Settings

<!-- settings -->
| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="belt_axis"></a>**The belt moves along**<br>`belt_axis` | Direction in which the belt carries the parts away. | Y | Y, X |
| <a id="belt_min_thickness"></a>**Thinnest part that comes off**<br>`belt_min_thickness` | In mm, one value for each material, for example PLA 1.2 PETG 1.6. A single number is for all of them. Measured with the test pads: menu More of the plate. Empty = not checked. | — |  |
<!-- /settings -->

## Limits

- The adhesion itself is not calculated. Test again when you change the belt, its surface or the release temperature.
- Three pads out of three do not prove a series of a hundred: keep the margin.
- The infill is counted for its density.

## See also

<!-- see: bed_check push_off series -->
[Empty bed check](bed_check.md) · [Ejection by the print head](push_off.md) · [Print in series](series.md)
