[Documentation](index.md) › Every setting

# Settings: Printer

Every setting of this tab: what it does, its usual value, its limits.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

## Machine

| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="bed_x"></a>**Bed X**<br>`bed_x` | Size that the nozzle can really print, from left to right. | 220 mm | 10 – 5000 |
| <a id="bed_y"></a>**Bed Y**<br>`bed_y` | Size that the nozzle can really print, from front to back. | 220 mm | 10 – 5000 |
| <a id="bed_z"></a>**Height**<br>`bed_z` | Highest part that fits. | 250 mm | 10 – 5000 |
| <a id="eject_enable"></a>**Parts are ejected automatically**<br>`eject_enable` | Belt or other automatic ejection: turns on the ejection checks. | turned off |  |
| <a id="eject_height"></a>**Max part height for the ejection**<br>`eject_height` | 0 = not checked. | 0 mm | 0 – 5000 |
| <a id="nozzle_diameter"></a>**Nozzle diameter**<br>`nozzle_diameter` | Diameter of the hole. The layers and the line widths follow from it. | 0.4 mm | 0.1 – 25 |
| <a id="gcode_flavor"></a>**Firmware**<br>`gcode_flavor` | Changes the commands of the acceleration, of the pressure advance and of the pause. For Smoothieware and Repetier, the pressure advance of the filament is not written. | Klipper | Klipper, Marlin, RepRapFirmware (Duet), Smoothieware, Repetier |
| <a id="square_corner_velocity"></a>**Square corner velocity**<br>`square_corner_velocity` | Used by the time estimate only. | 5 mm/s | 0.1 – 100 |
| <a id="object_labels"></a>**Object labels (M486)**<br>`object_labels` | To cancel one object during a print, with a firmware that has it: Prusa, Marlin with CANCEL_OBJECTS, RepRapFirmware. Not for Klipper. | turned off |  |
| <a id="exclude_objects"></a>**Klipper object labels**<br>`exclude_objects` | EXCLUDE_OBJECT commands: cancel one object during a print. Needs [exclude_object] in printer.cfg. | turned on |  |
| <a id="head_radius"></a>**Clearance around the nozzle**<br>`head_radius` | Largest distance between the nozzle and the edge of the print head, fans included: to measure on your machine. Used to print objects one after the other. | 0 mm | 0 – 1000 |
| <a id="head_height"></a>**Clearance under the gantry**<br>`head_height` | Height between the tip of the nozzle and the lowest part of the axis that carries the head: to measure on your machine. | 0 mm | 0 – 5000 |
| <a id="bed_round"></a>**Round bed**<br>`bed_round` | Bed X and Bed Y are its diameter. | turned off |  |
| <a id="bed_left"></a>**X of the left edge of the bed**<br>`bed_left` | In the coordinates of the printer. 0 for most of them; minus half the bed when 0, 0 is in the middle. | 0 mm | -5000 – 5000 |
| <a id="bed_front"></a>**Y of the front edge of the bed**<br>`bed_front` | In the coordinates of the printer. 0 for most of them; minus half the bed when 0, 0 is in the middle. | 0 mm | -5000 – 5000 |
| <a id="nozzle_angle"></a>**Free angle around the nozzle**<br>`nozzle_angle` | Angle between the bed and a ruler that touches the tip of the nozzle and the first thing above it: heating block, silicone sock, fan duct. The smallest one, all around. 0 = not measured, curved surfaces stay in steps. | 0 ° | 0 – 80 |
| <a id="nozzle_reach"></a>**Free height around the nozzle**<br>`nozzle_reach` | Height between the tip of the nozzle and the lowest wide part of the head: fan duct, bed probe, carriage. 0 = not measured. | 0 mm | 0 – 200 |
| <a id="nozzle_flat"></a>**Flat end of the nozzle**<br>`nozzle_flat` | Diameter of the flat ring around the hole, to measure on your nozzle: it decides how close to a wall and how steep the curved sheets may go. | 1 mm | 0.1 – 20 |
| <a id="z_acceleration"></a>**Acceleration of Z**<br>`z_acceleration` | Limit of the vertical axis in the firmware: max_z_accel in Klipper, M201 Z in Marlin. Used on the curved surfaces, where Z moves with the line. | 100 mm/s² | 1 – 50000 |

## Filament changes

| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="filament_system"></a>**Who purges**<br>`filament_system` | The purge volumes are printed on the tower, or given to the machine as {flush_length}. | The purge tower | The purge tower, The machine (chute, bucket), Nobody: one nozzle per filament |
| <a id="change_time"></a>**Time of a change**<br>`change_time` | Used by the time estimate only: measure it on your machine. | 90 s | 0 – 3600 |
| <a id="standby_drop"></a>**Idle nozzles, cooler by**<br>`standby_drop` | With one nozzle per filament. 0 = they stay hot. | 0 °C | 0 – 300 |

## Retraction

| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="retraction_length"></a>**Length**<br>`retraction_length` | Filament pulled back before a travel, against the threads. Short with a direct extruder, longer with a tube. | 0.8 mm | 0 – 100 |
| <a id="retraction_speed"></a>**Retraction speed**<br>`retraction_speed` | Speed of the pull. Too fast grinds the filament. | 35 mm/s | 1 – 200 |
| <a id="deretraction_speed"></a>**Prime speed**<br>`deretraction_speed` | Speed of the push that gives the filament back. | 30 mm/s | 1 – 200 |
| <a id="retraction_min_travel"></a>**Minimum travel**<br>`retraction_min_travel` | A shorter travel does not pull the filament back. | 1.5 mm | 0 – 50 |
| <a id="z_hop"></a>**Z hop**<br>`z_hop` | The nozzle goes up during the travels, not to hit what is printed. 0 = never. | 0.2 mm | 0 – 30 |
| <a id="wipe_distance"></a>**Wipe distance**<br>`wipe_distance` | The nozzle goes back along its line while it pulls the filament, and leaves its drop there. | 1 mm | 0 – 100 |
| <a id="z_hop_type"></a>**Shape of the Z hop**<br>`z_hop_type` | Sloped: up during the start of the travel, straight down at its end. Straight as well when the travel is too short for the speed of the Z axis. | Straight up | Straight up, Sloped |
| <a id="restart_extra"></a>**Extra length on restart**<br>`restart_extra` | Filament added at the end of a travel with a retraction. Raise it when the lines start with a hole, lower it (even under 0) when they start with a blob. Set the temperature, the retraction and the pressure advance first. | 0 mm | -50 – 50 |
| <a id="restart_extra_from"></a>**Whole from a travel of**<br>`restart_extra_from` | A shorter travel gets its share only: half the distance, half the extra length. 0 = always whole. | 0 mm | 0 – 500 |
| <a id="coast_volume"></a>**Stop pushing before the end**<br>`coast_volume` | Volume left to the pressure at the end of a line, before a travel out of the part. Never more than a quarter of the line. Too much leaves a hole at the end of the lines. 0 = none. Often not needed with the pressure advance. | 0 mm³ | 0 – 5000 |

## G-code

| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="start_gcode"></a>**Start G-code**<br>`start_gcode` | Settings can be used between braces, e.g. {nozzle_temperature_first}. | — |  |
| <a id="end_gcode"></a>**End G-code**<br>`end_gcode` | After the last part: fan and heaters off, head moved away. Read it before the first print. | — |  |
| <a id="layer_gcode"></a>**Before each layer**<br>`layer_gcode` | Variables: {layer_num} (from 1) and {layer_z}. | — |  |
| <a id="change_gcode"></a>**Filament change**<br>`change_gcode` | Several filaments only. Variables: {next_slot} (from 0), {next_number} (from 1), {next_temperature}, {flush_length}, {flush_volume}, {layer_z}, {lift_z}, and the same with previous_. | — |  |
| <a id="initial_gcode"></a>**First filament of a part**<br>`initial_gcode` | Several filaments only: at the start of every part. | — |  |
| <a id="pause_gcode"></a>**Pause**<br>`pause_gcode` | Empty = PAUSE for Klipper, M226 for RepRapFirmware, M600 for Smoothieware, M0 for the others. | — |  |
| <a id="gcode_language"></a>**Language of these G-codes**<br>`gcode_language` | Chosen by itself when the printer is read in a file of another slicer: {if …}, [name] and their variables then work. | CeleauSlicer | CeleauSlicer, Bambu Studio, OrcaSlicer, PrusaSlicer |
| <a id="macro_values"></a>**Values used by these G-codes**<br>`macro_values` | JSON: values of the other slicer that these G-codes ask for and that do not exist here. | — |  |
| <a id="progress_report"></a>**Progress sent to the printer**<br>`progress_report` | For screens that do not compute it. In a series, it covers all the parts of the file. | Nothing | Nothing, Percent and time left (M73), Percent, time left and layer |
| <a id="gcode_replace"></a>**Replacements**<br>`gcode_replace` | One on each line: what to find --> what to write. Between slashes, it is a regular expression: /^M106 S(\d+)$/ --> M106 P1 S\1. Applied to the whole file of each plate. | — |  |
| <a id="arc_fitting"></a>**Write arcs (G2, G3)**<br>`arc_fitting` | Your firmware must know them: ARC_SUPPORT for Marlin, a [gcode_arcs] section for Klipper. Klipper cuts them into pieces of 1 mm when “resolution” is not written there: rougher than without arcs. Not used on a spiral vase. | turned off |  |
| <a id="arc_tolerance"></a>**Distance to the real path**<br>`arc_tolerance` | Largest distance between an arc and the lines that it replaces. | 0.02 mm | 0.002 – 0.5 |

## Identity

| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="bed_exclude"></a>**Zone where nothing is printed**<br>`bed_exclude` | Corners in mm, for example 0x0,18x0,18x28,0x28. Empty = none. | — |  |
| <a id="plate_type"></a>**Name of the bed plate**<br>`plate_type` | Read by the start G-code of some printers, for example Textured PEI Plate. | — |  |
| <a id="printer_model"></a>**Model**<br>`printer_model` | Written in the file: a printer of another model is then refused before the print. | — |  |
| <a id="printer_model_id"></a>**Code of the model**<br>`printer_model_id` | Bambu Lab only. | — |  |

## Feed

| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="feed"></a>**The head takes**<br>`feed` | A screw is counted in mm³ for each unit of E. | Filament | Filament, Pellets, pushed by a screw |
| <a id="feed_diameter"></a>**Filament diameter**<br>`feed_diameter` | Size the head was made for: 1.75, 2.85… A filament keeps its own measured diameter when it is within 10 % of it; otherwise this one is used. 0 = always the one of the filament. | 0 mm | 0 – 20 |
| <a id="feed_volume"></a>**Material per unit of E**<br>`feed_volume` | Pellets only: what the screw pushes when the firmware is told to extrude 1 mm. To measure with “Weigh what the head pushes…”. 2.405 = like a filament of 1.75 mm. 1 = the firmware counts in mm³. | 2.405 mm³ | 0.01 – 1000 |
