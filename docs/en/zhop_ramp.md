<!-- words: z hop slope lift travel blobs -->
[Documentation](index.md) › Quality of the print

# Sloped Z hop

The nozzle goes up while it moves instead of rising on the spot: fewer blobs, and less time lost with a slow Z axis. In the retraction settings of the printer.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

*A plugin: off until you turn it on in the Plugins page.*

## How to use it

In the printer settings, group **Retraction**, set **Shape of the Z hop** to sloped: the nozzle goes up at the start of the travel, and straight down at its end.

## Settings

<!-- settings -->
| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="z_hop_type"></a>**Shape of the Z hop**<br>`z_hop_type` | Sloped: up during the start of the travel, straight down at its end. Straight as well when the travel is too short for the speed of the Z axis. | Straight up | Straight up, Sloped |
<!-- /settings -->

## Limits

- When the travel is too short for the speed of the Z axis, the hop stays straight.

## See also

<!-- see: restart_extra coast -->
[Extra length after a retraction](restart_extra.md) · [Early stop at the end of the lines](coast.md)
