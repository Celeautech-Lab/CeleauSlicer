[Documentation](index.md) › Every setting

# Settings: Support

Every setting of this tab: what it does, its usual value, its limits.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

## Support

| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="support_enable"></a>**Generate supports**<br>`support_enable` | Something is printed under what hangs in the air, to be taken off afterwards. For one object too. | turned off |  |
| <a id="support_type"></a>**Type**<br>`support_type` | Tree: less plastic, comes off easily. Normal: steadier under a large flat ceiling. For one object too. | Tree | Tree, Normal |
| <a id="support_threshold"></a>**Overhang angle**<br>`support_threshold` | Slopes closer to horizontal than this angle are supported. For one object too. | 40 ° | 1 – 89 |
| <a id="support_plate_only"></a>**On build plate only**<br>`support_plate_only` | No support stands on the part itself: cleaner, but some places may be left without any. For one object too. | turned off |  |
| <a id="support_density"></a>**Density (normal)**<br>`support_density` | Share of plastic in the normal supports. For one object too. | 15 % | 2 – 100 |
| <a id="support_z_gap"></a>**Vertical gap**<br>`support_z_gap` | Rounded up to whole layers. For one object too. | 0.2 mm | 0 – 15 |
| <a id="support_xy_gap"></a>**Horizontal gap**<br>`support_xy_gap` | Space between the supports and the sides of the part. Larger: comes off more easily. For one object too. | 0.6 mm | 0 – 30 |
| <a id="support_interface_layers"></a>**Interface layers**<br>`support_interface_layers` | Denser layers just under the part: a smoother underside. For one object too. | 2 | 0 – 20 |
| <a id="support_interface_density"></a>**Interface density**<br>`support_interface_density` | Share of plastic in these layers. For one object too. | 80 % | 5 – 100 |
| <a id="support_tip_distance"></a>**Tree tip distance**<br>`support_tip_distance` | Distance between the points where the branches hold the part. For one object too. | 3 mm | 0.5 – 20 |
| <a id="support_branch_diameter"></a>**Tree branch max diameter**<br>`support_branch_diameter` | Largest diameter of a branch, near the bed. For one object too. | 5 mm | 1 – 100 |
| <a id="support_skip_bridges"></a>**Leave the bridges without support**<br>`support_skip_bridges` | Less support to remove, but the underside of a bridge sags a little: try yours with a test piece. For one object too. | turned off |  |
| <a id="support_bridge_max"></a>**Longest bridge without support**<br>`support_bridge_max` | Find yours with the bridge bench. For one object too. | 15 mm | 0 – 200 |
| <a id="arc_overhangs"></a>**Overhangs in arcs, without support**<br>`arc_overhangs` | Experimental. Only flat overhangs wider than the walls; what is held at both ends stays a bridge. The arcs are printed before the walls. Try it on a small part first, with a material that likes the fan, as cold as it still flows. For one object too. | turned off |  |
| <a id="arc_speed"></a>**Speed of the arcs**<br>`arc_speed` | 5 mm/s is what the author of the method used with PLA. Slower when the arcs sag. For one object too. | 5 mm/s | 0.5 – 100 |
| <a id="arc_spacing"></a>**Distance between the arcs**<br>`arc_spacing` | In percent of the nozzle diameter: under 100, each thread presses against the previous one. For one object too. | 90 % | 40 – 120 |
| <a id="arc_reach"></a>**Longest reach of the arcs**<br>`arc_reach` | Farther from the supported edge, the usual supports are used if they are on. 0 = no limit. For one object too. | 0 mm | 0 – 1000 |

## Adhesion

| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="skirt_loops"></a>**Skirt loops**<br>`skirt_loops` | Lines around the plate, before the parts: they start the flow of the plastic. 0 = none. | 1 | 0 – 50 |
| <a id="skirt_distance"></a>**Skirt distance**<br>`skirt_distance` | Distance between the skirt and the parts. | 4 mm | 0 – 100 |
| <a id="brim_width"></a>**Brim width**<br>`brim_width` | A brim holds better but is harder to eject and to clean. For one object too. | 0 mm | 0 – 100 |
| <a id="brim_gap"></a>**Brim gap**<br>`brim_gap` | Space left between the brim and the part: it comes off more easily. For one object too. | 0.1 mm | 0 – 2 |
| <a id="brim_ears"></a>**Brim at the corners only**<br>`brim_ears` | The brim width is the radius of the discs. A round part has no corner, so no brim. For one object too. | turned off |  |
| <a id="brim_ears_angle"></a>**Corners sharper than**<br>`brim_ears_angle` | Only the corners sharper than this get a disc. For one object too. | 125 ° | 20 – 175 |
| <a id="draft_shield"></a>**Draft shield**<br>`draft_shield` | One line, at the distance of the skirt. With one filament, and not with objects printed one after the other. | turned off |  |
| <a id="draft_shield_height"></a>**Height of the shield**<br>`draft_shield_height` | 0 = as high as the parts. | 0 mm | 0 – 5000 |
| <a id="raft_layers"></a>**Raft layers**<br>`raft_layers` | 0 = no raft. The last one is closed, the others are open. 3 suits most cases. | 0 | 0 – 20 |
| <a id="raft_expansion"></a>**Raft around the part**<br>`raft_expansion` | How far the raft goes beyond the part. Larger: holds better, costs more. | 3 mm | 0 – 50 |
| <a id="raft_gap"></a>**Gap above the raft**<br>`raft_gap` | Empty space left between the raft and the part. Larger: comes off more easily, with a rougher underside. | 0.2 mm | 0 – 5 |

## Check before printing

| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="print_check"></a>**Look for what may fail**<br>`print_check` | Shown in the preview. Changes nothing in the G-code. | turned on |  |
