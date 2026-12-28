[Documentation](index.md) › Every setting

# Settings: Speed

Every setting of this tab: what it does, its usual value, its limits.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

## Speeds

| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="first_layer_speed"></a>**First layer**<br>`first_layer_speed` | Slow: the first layer has to stick. | 25 mm/s | 1 – 1000 |
| <a id="outer_wall_speed"></a>**Outer wall**<br>`outer_wall_speed` | The one that is seen: slower is cleaner. For one object too. | 50 mm/s | 1 – 1000 |
| <a id="inner_wall_speed"></a>**Inner walls**<br>`inner_wall_speed` | Walls that are not seen. For one object too. | 80 mm/s | 1 – 1000 |
| <a id="infill_speed"></a>**Sparse infill**<br>`infill_speed` | Infill between the walls. The flow limit of the filament may lower it. For one object too. | 100 mm/s | 1 – 1000 |
| <a id="solid_infill_speed"></a>**Solid infill**<br>`solid_infill_speed` | Closed layers inside the part. For one object too. | 80 mm/s | 1 – 1000 |
| <a id="top_surface_speed"></a>**Top surface**<br>`top_surface_speed` | Last layer of the flat tops. For one object too. | 45 mm/s | 1 – 1000 |
| <a id="bridge_speed"></a>**Bridges**<br>`bridge_speed` | Threads stretched between two supports. For one object too. | 25 mm/s | 1 – 1000 |
| <a id="overhang_speed"></a>**Overhanging walls**<br>`overhang_speed` | Walls that hang in the air. For one object too. | 20 mm/s | 1 – 1000 |
| <a id="gap_fill_speed"></a>**Gap fill**<br>`gap_fill_speed` | Thin lines between two walls. For one object too. | 35 mm/s | 1 – 1000 |
| <a id="support_speed"></a>**Support**<br>`support_speed` | Supports, except their denser layers. For one object too. | 80 mm/s | 1 – 1000 |
| <a id="support_interface_speed"></a>**Support interface**<br>`support_interface_speed` | Denser layers just under the part. For one object too. | 50 mm/s | 1 – 1000 |
| <a id="ironing_speed"></a>**Ironing**<br>`ironing_speed` | Passes that smooth the flat tops. For one object too. | 20 mm/s | 1 – 1000 |
| <a id="travel_speed"></a>**Travel**<br>`travel_speed` | Moves without printing. | 150 mm/s | 1 – 2000 |
| <a id="travel_speed_z"></a>**Vertical travel**<br>`travel_speed_z` | Moves of the Z axis. Never above what your screw accepts. | 10 mm/s | 0.5 – 200 |
| <a id="small_speed"></a>**Small contours**<br>`small_speed` | Share of the speed of the walls kept on small contours. 100 = not slowed; 50 is a good start. For one object too. | 100 % | 5 – 100 |
| <a id="small_radius"></a>**Small contours up to a radius of**<br>`small_radius` | Holes and pins under this radius are printed slower. For one object too. | 6.5 mm | 0 – 100 |

## Acceleration

| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="default_acceleration"></a>**Default**<br>`default_acceleration` | Used where no other one is given. Too high, the walls ripple after the corners. | 1500 mm/s² | 10 – 100000 |
| <a id="outer_wall_acceleration"></a>**Outer wall**<br>`outer_wall_acceleration` | 0 = default acceleration. | 1000 mm/s² | 0 – 100000 |
| <a id="top_surface_acceleration"></a>**Top surface**<br>`top_surface_acceleration` | 0 = default acceleration. | 1000 mm/s² | 0 – 100000 |
| <a id="bridge_acceleration"></a>**Bridges**<br>`bridge_acceleration` | 0 = default acceleration. | 1000 mm/s² | 0 – 100000 |
| <a id="first_layer_acceleration"></a>**First layer**<br>`first_layer_acceleration` | 0 = default acceleration. | 500 mm/s² | 0 – 100000 |
| <a id="travel_acceleration"></a>**Travel**<br>`travel_acceleration` | For the moves without printing. | 2000 mm/s² | 10 – 100000 |

## Flow

| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="flow_change"></a>**Largest change of flow**<br>`flow_change` | 0 = no limit. The lower, the longer the slow-down: start high and lower it until the blob after the corners disappears. With the pressure advance, leave it at 0. | 0 mm³/s² | 0 – 10000 |

## Tall parts

| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="tall_from"></a>**Slow down from**<br>`tall_from` | 0 = never. Speeds and accelerations go down from this height. | 0 mm | 0 – 5000 |
| <a id="tall_full"></a>**Slowest at**<br>`tall_full` | Height where the lowest speed is reached. | 250 mm | 0 – 5000 |
| <a id="tall_percent"></a>**Lowest speed**<br>`tall_percent` | Share of the normal speeds and accelerations kept at that height. | 50 % | 5 – 100 |
