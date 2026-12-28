<!-- words: sequential printing complete objects individually collision gantry -->
[Documentation](index.md) › Production in series

# Objects one after the other

Finishes each object of the plate before the next one: a failure only loses the object under way, and no strings between the parts. The clearance of your print head must be measured first. In the special modes.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

*Always there.*

## How to use it

1. Measure your print head, and type it in the printer settings: **Clearance around the nozzle** and **Clearance under the gantry**.
2. Turn **Print the objects one after the other** on, tab **Special**.
3. **More** → **Arrange to print one by one** spaces the objects as these measures ask.

**First layers of all the objects first** lets you watch every first layer at the start.

## Settings

<!-- settings -->
| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="one_by_one"></a>**Print the objects one after the other**<br>`one_by_one` | The lowest ones first. Not with several filaments. | turned off |  |
| <a id="first_layers_first"></a>**First layers of all the objects first**<br>`first_layers_first` | You watch every first layer at the start, then each object is finished in turn. | turned off |  |
| <a id="head_radius"></a>**Clearance around the nozzle**<br>`head_radius` | Largest distance between the nozzle and the edge of the print head, fans included: to measure on your machine. Used to print objects one after the other. | 0 mm | 0 – 1000 |
| <a id="head_height"></a>**Clearance under the gantry**<br>`head_height` | Height between the tip of the nozzle and the lowest part of the axis that carries the head: to measure on your machine. | 0 mm | 0 – 5000 |
<!-- /settings -->

## Limits

- The lowest objects are printed first. Not with several filaments.
- A wrong measure can send the head into a finished part: make the first print beside the emergency stop.

## See also

<!-- see: resume_print skip_object safety -->
[Resume a failed print](resume_print.md) · [Drop one object during a print](skip_object.md) · [Safety](safety.md)
