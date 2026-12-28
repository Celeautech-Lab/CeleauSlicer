<!-- words: combine infill every layers faster -->
[Documentation](index.md) › Strength, supports and adhesion

# Infill every few layers

Thin layers for the walls, thick ones for the infill: it is printed once for two layers or more, with as much plastic. Saves time with fine layers or a large nozzle. In the infill settings.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

*A plugin: off until you turn it on in the Plugins page.*

## How to use it

Tab **Strength**, group **Infill**: choose how many layers of wall go with one layer of infill. The infill is then printed once, thicker, with as much plastic.

## Settings

<!-- settings -->
| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="infill_every"></a>**Printed every**<br>`infill_every` | 2: the infill of two layers in one pass, twice as thick. Walls, tops and bottoms keep their layers. For one object too. | 1 layers | 1 – 10 |
| <a id="infill_thickest"></a>**Thickest infill line**<br>`infill_thickest` | Above 80 %, a line is hardly pressed on the one below and holds less. The number of layers is reduced to stay under it. For one object too. | 80 % of the nozzle | 30 – 100 |
<!-- /settings -->

## Limits

- Above 80 % of the nozzle, a thick line holds less on the one below: the number of layers is reduced to stay under it.

## See also

<!-- see: dense_skin tree_infill what_if -->
[Denser infill near the surfaces](dense_skin.md) · [Infill only under the ceilings](tree_infill.md) · [Save time and material](what_if.md)
