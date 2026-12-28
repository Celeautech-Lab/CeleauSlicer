<!-- words: pellet screw 2.85 3 mm extruder diameter rotation_distance -->
[Documentation](index.md) › Printers and everyday use

# Other filament diameters and pellet heads

Filament of 1.75 mm, 2.85 mm or any other diameter, or a screw fed with pellets, whose flow is counted in mm³ per unit of E. In the settings of the printer, with a calibration by weighing.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

*Always there.*

## How to use it

1. In the settings of the printer, group **Feed**, choose what the head takes: a filament and its diameter, or pellets.
2. For a screw, keep 2.405 mm³ per unit of E if your firmware is set like a filament of 1.75 mm, or 1 if it counts in mm³.
3. **More** → **Weigh what the head pushes…** writes a test file and corrects the value from the weight of what came out. For a filament of another diameter, it gives the correction of `rotation_distance`, or of the steps per mm.
4. Raise the flow limit of the material to what your head melts, or the print takes days.

**Klipper, `[extruder]` section:** `filament_diameter` must be the value given in the preview. With a lot of E per mm of line, also look at `instantaneous_corner_velocity` (1 mm/s when it is not written), which slows the head between lines of different widths, and at `max_extrude_only_distance` (50 mm), which limits the retractions and the purges.

## Settings

<!-- settings -->
| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="feed"></a>**The head takes**<br>`feed` | A screw is counted in mm³ for each unit of E. | Filament | Filament, Pellets, pushed by a screw |
| <a id="feed_diameter"></a>**Filament diameter**<br>`feed_diameter` | Size the head was made for: 1.75, 2.85… A filament keeps its own measured diameter when it is within 10 % of it; otherwise this one is used. 0 = always the one of the filament. | 0 mm | 0 – 20 |
| <a id="feed_volume"></a>**Material per unit of E**<br>`feed_volume` | Pellets only: what the screw pushes when the firmware is told to extrude 1 mm. To measure with “Weigh what the head pushes…”. 2.405 = like a filament of 1.75 mm. 1 = the firmware counts in mm³. | 2.405 mm³ | 0.01 – 1000 |
<!-- /settings -->

## Limits

- Nozzles up to 25 mm. When a printer is described, a process profile that suits its nozzle is chosen.
- A screw whose flow does not follow its speed is not handled: its real curve has to be measured first.
- A filament keeps its own measured diameter when it is within 10 % of the one of the head.

## See also

<!-- see: printer coast restart_extra weigh_parts -->
[Describe your printer](printer.md) · [Early stop at the end of the lines](coast.md) · [Extra length after a retraction](restart_extra.md) · [Weigh the parts](weigh_parts.md)
