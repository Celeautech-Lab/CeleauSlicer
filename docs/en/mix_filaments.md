<!-- words: dithering mixed color alternate -->
[Documentation](index.md) › Quality of the print

# Layers of two colors in turn

Alternates the layers of two filaments in an object: from a distance, the eye sees a color between both. In the settings of the filaments.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

*A plugin: off until you turn it on in the Plugins page.*

## How to use it

1. Add a second filament.
2. In the settings of the filaments, choose the one that takes turns with the one of the object, and how many layers each prints.

## Settings

<!-- settings -->
| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="mix_filament"></a>**Alternate with**<br>`mix_filament` | Number of the filament that takes turns with the one of the object. 0 = none. One filament change per turn: purge and duration grow a lot, look at them before printing. For one object too. | 0 | 0 – 16 |
| <a id="mix_own_layers"></a>**Layers of the object's filament**<br>`mix_own_layers` | Before the other filament takes its turn. For one object too. | 1 | 1 – 100 |
| <a id="mix_other_layers"></a>**Layers of the other one**<br>`mix_other_layers` | Before the filament of the object comes back. For one object too. | 1 | 1 – 100 |
<!-- /settings -->

## Limits

- One filament change per turn: the purge and the time grow a lot. Look at them in the preview before printing.

## See also

<!-- see: filaments interlock -->
[Several filaments in one part](filaments.md) · [Interlocking of two materials](interlock.md)
