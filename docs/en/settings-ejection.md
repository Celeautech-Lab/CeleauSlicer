[Documentation](index.md) › Every setting

# Settings: Ejection

Every setting of this tab: what it does, its usual value, its limits.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

## Checks

| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="eject_slenderness"></a>**Max height / base width**<br>`eject_slenderness` | Above it, the part may tip over. Starting value, to set from your tests. 0 = not checked. | 3 | 0 – 50 |
| <a id="eject_max_contact"></a>**Max contact area**<br>`eject_max_contact` | Largest area that comes off reliably, to measure on your machine. 0 = not checked. | 0 cm² | 0 – 10000 |

## Sequence

| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="eject_lift"></a>**Lift before the ejection**<br>`eject_lift` | Never goes above the top of the machine. | 10 mm | 0 – 500 |
| <a id="eject_standby"></a>**Nozzle while waiting**<br>`eject_standby` | Limits oozing during the cooling. | 150 °C | 0 – 300 |
| <a id="eject_floor"></a>**Lowest release temperature**<br>`eject_floor` | Safety floor: below the room temperature, the printer would wait for ever. | 30 °C | 0 – 100 |

## Belt

| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="belt_stepper"></a>**Stepper name**<br>`belt_stepper` | Name of the [manual_stepper] section in printer.cfg. | — |  |
| <a id="belt_speed"></a>**Speed**<br>`belt_speed` | Speed of the belt during the ejection. | 20 mm/s | 0.1 – 500 |
| <a id="belt_exit"></a>**Distance to leave a hole**<br>`belt_exit` | How far the belt moves to leave its hole, before it looks for the next one. | 8 mm | 0.1 – 500 |
| <a id="belt_travel"></a>**Longest advance to the next hole**<br>`belt_travel` | Klipper stops the print when no hole is found within this distance. | 400 mm | 1 – 10000 |
| <a id="belt_steps"></a>**Holes per ejection**<br>`belt_steps` | More than one for parts longer than the distance between two holes. | 1 | 1 – 50 |
| <a id="belt_axis"></a>**The belt moves along**<br>`belt_axis` | Direction in which the belt carries the parts away. | Y | Y, X |
| <a id="belt_min_thickness"></a>**Thinnest part that comes off**<br>`belt_min_thickness` | In mm, one value for each material, for example PLA 1.2 PETG 1.6. A single number is for all of them. Measured with the test pads: menu More of the plate. Empty = not checked. | — |  |
