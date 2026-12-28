[Documentation](index.md) › Every setting

# Settings: Quality

Every setting of this tab: what it does, its usual value, its limits.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

## Layers

| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="layer_height"></a>**Layer height**<br>`layer_height` | Usual range: 25 % to 75 % of the nozzle diameter. With one filament, each object may have its own. For one object too. | 0.2 mm | 0.03 – 15 |
| <a id="first_layer_height"></a>**First layer height**<br>`first_layer_height` | A thick first layer forgives a bed that is not quite flat. Usually 50 % to 75 % of the nozzle diameter. | 0.2 mm | 0.05 – 15 |
| <a id="adaptive_layers"></a>**Adaptive layers**<br>`adaptive_layers` | Thinner layers on gentle slopes, thicker ones on vertical walls. For one object too. | turned off |  |
| <a id="adaptive_quality"></a>**Adaptive step**<br>`adaptive_quality` | Highest stair step accepted on a slope. For one object too. | 0.08 mm | 0.01 – 5 |
| <a id="adaptive_min_height"></a>**Adaptive minimum**<br>`adaptive_min_height` | Thinnest layer that the adaptive layers may use. For one object too. | 0.08 mm | 0.03 – 15 |
| <a id="adaptive_max_height"></a>**Adaptive maximum**<br>`adaptive_max_height` | Thickest layer that the adaptive layers may use: 75 % of the nozzle diameter at most. For one object too. | 0.28 mm | 0.05 – 15 |
| <a id="exact_height"></a>**Exact height of the part**<br>`exact_height` | The last four layers become a little thinner or thicker, 12 % at most. When all the objects have the same layers, the tallest one decides. With one filament. For one object too. | turned off |  |

## Line width

| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="first_layer_width"></a>**First layer**<br>`first_layer_width` | 0 = automatic, from the nozzle diameter. | auto | 0 – 40 |
| <a id="outer_wall_width"></a>**Outer wall**<br>`outer_wall_width` | 0 = automatic, from the nozzle diameter. For one object too. | auto | 0 – 40 |
| <a id="inner_wall_width"></a>**Inner walls**<br>`inner_wall_width` | 0 = automatic, from the nozzle diameter. For one object too. | auto | 0 – 40 |
| <a id="infill_width"></a>**Sparse infill**<br>`infill_width` | 0 = automatic, from the nozzle diameter. For one object too. | auto | 0 – 40 |
| <a id="solid_infill_width"></a>**Solid infill**<br>`solid_infill_width` | 0 = automatic, from the nozzle diameter. For one object too. | auto | 0 – 40 |
| <a id="top_surface_width"></a>**Top surface**<br>`top_surface_width` | 0 = automatic, from the nozzle diameter. For one object too. | auto | 0 – 40 |
| <a id="support_width"></a>**Support**<br>`support_width` | 0 = automatic, from the nozzle diameter. For one object too. | auto | 0 – 40 |

## Seam

| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="seam_position"></a>**Seam position**<br>`seam_position` | Where each wall starts and ends. Aligned: one line, easy to hide or sand. Rear: at the back. Nearest: faster. Random: no line, but dots everywhere. For one object too. | Aligned | Aligned, Nearest, Rear, Random |
| <a id="scarf_seam"></a>**Bevelled seam on smooth walls**<br>`scarf_seam` | Needs a well set pressure advance and flow: otherwise the slope shows more than the seam it replaces. For one object too. | turned off |  |
| <a id="scarf_length"></a>**Length of the bevel**<br>`scarf_length` | Longer: a gentler slope, less visible. For one object too. | 12 mm | 2 – 100 |
| <a id="scarf_angle"></a>**Sharp corner from**<br>`scarf_angle` | Above this angle at the seam, the usual seam is kept. For one object too. | 35 ° | 5 – 180 |

## Precision

| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="xy_compensation"></a>**XY compensation**<br>`xy_compensation` | Grows (+) or shrinks (-) every contour. For one object too. | 0 mm | -1 – 1 |
| <a id="elephant_foot"></a>**Elephant foot compensation**<br>`elephant_foot` | Shrinks the first layer, squashed on the plate. For one object too. | 0.1 mm | 0 – 5 |
| <a id="bridge_flow"></a>**Bridge flow**<br>`bridge_flow` | Plastic pushed over nothing. A little less stretches the threads and makes them sag less. For one object too. | 100 % | 50 – 150 |
| <a id="hole_compensation"></a>**Widen the holes by**<br>`hole_compensation` | On the diameter. Vertical holes only: what is missing between the model and the calliper. For one object too. | 0 mm | -1 – 1 |
| <a id="hole_max"></a>**Holes up to**<br>`hole_max` | Diameter of the largest hole that is widened. 0 = all of them. For one object too. | 0 mm | 0 – 1000 |

## Ironing

| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="ironing"></a>**Iron the top surfaces**<br>`ironing` | The nozzle passes again over the flat tops, almost without plastic, to smooth them. Slow. For one object too. | turned off |  |
| <a id="ironing_spacing"></a>**Ironing spacing**<br>`ironing_spacing` | Distance between two passes. Smaller: smoother and longer. For one object too. | 0.1 mm | 0.03 – 5 |
| <a id="ironing_flow"></a>**Ironing flow**<br>`ironing_flow` | Plastic pushed during the ironing. Too much leaves ridges, too little leaves holes. For one object too. | 12 % | 0 – 50 |
