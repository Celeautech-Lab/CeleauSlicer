[Documentation](index.md) › Every setting

# Settings: Special

Every setting of this tab: what it does, its usual value, its limits.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

## Special modes

| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="spiral_vase"></a>**Spiral vase**<br>`spiral_vase` | One continuous rising wall, without top or infill. One object only. For one object too. | turned off |  |
| <a id="fuzzy_skin"></a>**Fuzzy skin**<br>`fuzzy_skin` | The outer wall trembles: a rough skin that hides the layers. For one object too. | turned off |  |
| <a id="fuzzy_skin_thickness"></a>**Fuzzy skin thickness**<br>`fuzzy_skin_thickness` | How far the wall moves away from the model. For one object too. | 0.3 mm | 0 – 2 |
| <a id="part_numbers"></a>**Number every piece**<br>`part_numbers` | Prints a different number in relief on the flat top of every piece of the series. | turned off |  |
| <a id="part_number_size"></a>**Height of the digits**<br>`part_number_size` | Height of the number printed on each part of a series. | 5 mm | 2 – 50 |
| <a id="fuzzy_skin_distance"></a>**Fuzzy skin point distance**<br>`fuzzy_skin_distance` | Average distance between two shakes. For one object too. | 0.6 mm | 0.1 – 5 |
| <a id="pause_heights"></a>**Pause at these heights**<br>`pause_heights` | In mm, separated by spaces, for example 12.4 20. The printer stops before the first layer above. In a series, every part stops there. | — |  |
| <a id="one_by_one"></a>**Print the objects one after the other**<br>`one_by_one` | The lowest ones first. Not with several filaments. | turned off |  |
| <a id="first_layers_first"></a>**First layers of all the objects first**<br>`first_layers_first` | You watch every first layer at the start, then each object is finished in turn. | turned off |  |

## Curved top surfaces

| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="curved_tops"></a>**Follow the slope of the top surfaces**<br>`curved_tops` | Not for every printer: enter the clearance of your nozzle in the printer settings first. The nozzle goes down between things already printed: stay beside the first prints. | turned off |  |
| <a id="curved_sheets"></a>**Curved sheets**<br>`curved_sheets` | How many sheets follow the surface. They count among the top layers; two flat ones at least hold them. | 2 | 1 – 8 |
| <a id="curved_slope"></a>**Steepest slope followed**<br>`curved_slope` | Never more than the angle of the nozzle. Above about 25°, the steps are already narrower than a line: little to gain, and the flat end of the nozzle scrapes the lines above it. | 20 ° | 1 – 60 |
| <a id="curved_speed"></a>**Speed on the slopes**<br>`curved_speed` | Lowered further where Z would go faster than the vertical travel speed. | 30 mm/s | 1 – 500 |
