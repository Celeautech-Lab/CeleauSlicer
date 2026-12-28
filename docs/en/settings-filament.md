[Documentation](index.md) › Every setting

# Settings: Filament

Every setting of this tab: what it does, its usual value, its limits.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

## Material

| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="filament_type"></a>**Type**<br>`filament_type` | Written in the G-code, and used by the advice and the warnings. | — |  |
| <a id="filament_diameter"></a>**Diameter**<br>`filament_diameter` | Measure it in several places with a caliper: 1 % of error is 2 % of plastic. | 1.75 mm | 0.5 – 20 |
| <a id="filament_density"></a>**Density**<br>`filament_density` | Used for the mass and the cost. It is on the data sheet of the filament. | 1.24 g/cm³ | 0.1 – 20 |
| <a id="flow_ratio"></a>**Flow ratio**<br>`flow_ratio` | Calibrate it for each filament. For one object too. | 1 | 0.5 – 1.5 |
| <a id="pressure_advance"></a>**Pressure advance**<br>`pressure_advance` | 0 = the value of the printer is kept. | 0 | 0 – 5 |
| <a id="max_volumetric_speed"></a>**Max volumetric speed**<br>`max_volumetric_speed` | Every speed is lowered to stay under this flow. 0 = no limit. | 11 mm³/s | 0 – 5000 |

## Temperatures

| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="nozzle_temperature_first"></a>**Nozzle, first layer**<br>`nozzle_temperature_first` | Often a little hotter, to stick better. | 215 °C | 0 – 500 |
| <a id="nozzle_temperature"></a>**Nozzle**<br>`nozzle_temperature` | Within the range written on the spool. The temperature bench finds the best. | 210 °C | 0 – 500 |
| <a id="bed_temperature_first"></a>**Bed, first layer**<br>`bed_temperature_first` | The first layer sticks better on a warm bed. | 60 °C | 0 – 200 |
| <a id="bed_temperature"></a>**Bed**<br>`bed_temperature` | For the other layers. | 60 °C | 0 – 200 |
| <a id="release_temperature"></a>**Release temperature**<br>`release_temperature` | Bed temperature at which the part comes off. Written by the {RELEASE_TEMP} variable of the transition. For one object too. | 30 °C | 0 – 150 |

## Cooling

| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="fan_min"></a>**Fan, normal layers**<br>`fan_min` | For the layers that have time to cool. | 60 % | 0 – 100 |
| <a id="fan_max"></a>**Fan, short layers**<br>`fan_max` | For the layers that are over too quickly. | 100 % | 0 – 100 |
| <a id="fan_bridge"></a>**Fan, bridges and overhangs**<br>`fan_bridge` | What hangs in the air has to set quickly. Low for ABS and ASA. | 100 % | 0 – 100 |
| <a id="fan_off_layers"></a>**Layers without fan**<br>`fan_off_layers` | The first ones stick better without wind. | 1 | 0 – 1000 |
| <a id="fan_layer_time"></a>**Full fan range below**<br>`fan_layer_time` | A layer shorter than this gets more fan, up to the value of the short layers. | 30 s | 0 – 1000 |
| <a id="slow_layer_time"></a>**Minimum layer time**<br>`slow_layer_time` | Shorter layers are slowed down. | 8 s | 0 – 1000 |
| <a id="min_print_speed"></a>**Minimum speed**<br>`min_print_speed` | A layer slowed down to cool never goes under this speed. | 10 mm/s | 0.1 – 200 |

## Filament

| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="shrink_xy"></a>**Shrinkage in X and Y**<br>`shrink_xy` | What is missing on a bar of 100 mm, in mm. The bar must be long: a wall that is too thick or a hole that is too small is not shrinkage. 0 = not corrected. | 0 % | -5 – 10 |
| <a id="shrink_z"></a>**Shrinkage in Z**<br>`shrink_z` | Often smaller than in X and Y: measure it as well. | 0 % | -5 – 10 |
