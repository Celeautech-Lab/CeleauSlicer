[Documentation](index.md) › Every setting

# Settings: Several filaments

Every setting of this tab: what it does, its usual value, its limits.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

## Filament of each function

| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="wall_filament"></a>**Walls**<br>`wall_filament` | Number of a filament. 0 = the one of the object. For one object too. | 0 | 0 – 16 |
| <a id="infill_filament"></a>**Sparse infill**<br>`infill_filament` | Number of a filament. 0 = the one of the object. For one object too. | 0 | 0 – 16 |
| <a id="support_filament"></a>**Support**<br>`support_filament` | Number of a filament. 0 = one already used in the layer, without an extra change. For one object too. | 0 | 0 – 16 |
| <a id="support_interface_filament"></a>**Support interface**<br>`support_interface_filament` | Number of a filament, for example a soluble one. 0 = like the support. For one object too. | 0 | 0 – 16 |
| <a id="paint_depth"></a>**Depth of the painted colors**<br>`paint_depth` | 0 = as deep as the walls, 0.8 mm at least. Deeper hides the color behind a translucent filament. For one object too. | 0 mm | 0 – 20 |

## Purge

| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="tower_enable"></a>**Purge tower**<br>`tower_enable` | Every filament change is purged and primed on it. Without it, the first lines after a change are of mixed colors. | turned on |  |
| <a id="tower_width"></a>**Tower width**<br>`tower_width` | Width of the purge tower. Its depth follows from the volume to purge. | 35 mm | 10 – 200 |
| <a id="tower_brim"></a>**Tower brim**<br>`tower_brim` | Border that holds the tower on the bed. | 3 mm | 0 – 30 |
| <a id="tower_speed"></a>**Tower speed**<br>`tower_speed` | The flow limit of each filament may lower it. | 80 mm/s | 1 – 1000 |
| <a id="prime_volume"></a>**Prime volume**<br>`prime_volume` | Least amount printed on the tower after every change. | 20 mm³ | 0 – 1000 |
| <a id="flush_multiplier"></a>**Purge volumes**<br>`flush_multiplier` | Scales every volume of the purge table. | 100 % | 0 – 400 |
| <a id="flush_into_infill"></a>**Purge into the infill**<br>`flush_into_infill` | Hides a part of the purge in the infill: less waste, but the mixed color may show through thin walls. Only between filaments of the same type. | turned off |  |
| <a id="flush_into_support"></a>**Purge into the supports**<br>`flush_into_support` | Only between filaments of the same type. | turned off |  |

## Between two materials

| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="interlock"></a>**Interlock the materials**<br>`interlock` | For two filaments that do not weld together, TPU and PLA for example. Nothing is visible: the walls, the top and the bottom stay as they are, so a part thinner than its walls gets none. Every layer near the border then needs both filaments. For one object too. | turned off |  |
| <a id="interlock_width"></a>**Width of the bars**<br>`interlock_width` | Their height as well. Two lines at least. For one object too. | 0.8 mm | 0.2 – 50 |
| <a id="interlock_depth"></a>**Depth on each side of the border**<br>`interlock_depth` | Twice the width at least, so that the bars cross. For one object too. | 1.6 mm | 0.2 – 100 |

## Layers in turn

| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="mix_filament"></a>**Alternate with**<br>`mix_filament` | Number of the filament that takes turns with the one of the object. 0 = none. One filament change per turn: purge and duration grow a lot, look at them before printing. For one object too. | 0 | 0 – 16 |
| <a id="mix_own_layers"></a>**Layers of the object's filament**<br>`mix_own_layers` | Before the other filament takes its turn. For one object too. | 1 | 1 – 100 |
| <a id="mix_other_layers"></a>**Layers of the other one**<br>`mix_other_layers` | Before the filament of the object comes back. For one object too. | 1 | 1 – 100 |
