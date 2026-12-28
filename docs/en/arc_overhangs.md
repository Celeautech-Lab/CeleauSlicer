<!-- words: arc overhang no support air -->
[Documentation](index.md) › Strength, supports and adhesion

# Overhangs in arcs, without support

Prints a flat overhang held on one side only without any support: each thread is an arc that leans on the previous one. Experimental: slow, cold and with all the ventilation, and never tried yet with this software. In the support settings.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

*A plugin: off until you turn it on in the Plugins page.*

## How to use it

Tab **Support**: turn **Overhangs in arcs, without support** on. Each thread is an arc that leans on the previous one.

Try it on a small part first, with a material that likes the fan, as cold as it still flows.

## Settings

<!-- settings -->
| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="arc_overhangs"></a>**Overhangs in arcs, without support**<br>`arc_overhangs` | Experimental. Only flat overhangs wider than the walls; what is held at both ends stays a bridge. The arcs are printed before the walls. Try it on a small part first, with a material that likes the fan, as cold as it still flows. For one object too. | turned off |  |
| <a id="arc_speed"></a>**Speed of the arcs**<br>`arc_speed` | 5 mm/s is what the author of the method used with PLA. Slower when the arcs sag. For one object too. | 5 mm/s | 0.5 – 100 |
| <a id="arc_spacing"></a>**Distance between the arcs**<br>`arc_spacing` | In percent of the nozzle diameter: under 100, each thread presses against the previous one. For one object too. | 90 % | 40 – 120 |
| <a id="arc_reach"></a>**Longest reach of the arcs**<br>`arc_reach` | Farther from the supported edge, the usual supports are used if they are on. 0 = no limit. For one object too. | 0 mm | 0 – 1000 |
<!-- /settings -->

## Limits

- Only flat overhangs, held on one side and wider than the walls. What is held at both ends stays a bridge.
- Slow: 5 mm/s is the speed published by the author of the method, for PLA.

## See also

<!-- see: bare_bridges overhang_steps -->
[No support under the bridges](bare_bridges.md) · [Gradual slow-down on overhangs](overhang_steps.md)
