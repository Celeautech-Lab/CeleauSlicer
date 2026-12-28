<!-- words: extra length on restart prime gap under extrusion -->
[Documentation](index.md) › Quality of the print

# Extra length after a retraction

Pushes a little more filament than was pulled back, to refill what leaked during the travel: lines that start with a hole, mostly with a large nozzle. It can be less after a short travel. In the retraction settings of the printer, with its test bench.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

*A plugin: off until you turn it on in the Plugins page.*

## How to use it

1. Set the temperature, the retraction and the pressure advance first.
2. Print the bench **restart after a travel**: it shows several values side by side.
3. In the printer settings, group **Retraction**, raise **Extra length on restart** when the lines start with a hole; lower it, even under 0, when they start with a blob.

## Settings

<!-- settings -->
| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="restart_extra"></a>**Extra length on restart**<br>`restart_extra` | Filament added at the end of a travel with a retraction. Raise it when the lines start with a hole, lower it (even under 0) when they start with a blob. Set the temperature, the retraction and the pressure advance first. | 0 mm | -50 – 50 |
| <a id="restart_extra_from"></a>**Whole from a travel of**<br>`restart_extra_from` | A shorter travel gets its share only: half the distance, half the extra length. 0 = always whole. | 0 mm | 0 – 500 |
<!-- /settings -->

## Limits

- Mostly useful with a large nozzle.

## See also

<!-- see: coast benches zhop_ramp -->
[Early stop at the end of the lines](coast.md) · [Test benches](benches.md) · [Sloped Z hop](zhop_ramp.md)
