<!-- words: non planar nonplanar curved smooth top slope -->
[Documentation](index.md) › Quality of the print

# Curved top surfaces (non-planar)

On gentle slopes, the last sheets follow the shape of the part instead of being cut in steps. Needs a slender nozzle, whose clearance must be measured first: many print heads cannot do it. In the special modes.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

*A plugin: off until you turn it on in the Plugins page.*

![Toolpaths of the same part, lit from the side](../../media/curved.png)

## How to use it

1. Measure your nozzle, and type it in the printer settings, group **Machine**: **Free angle around the nozzle**, **Free height around the nozzle**, **Flat end of the nozzle**.
2. Tab **Special**: turn **Follow the slope of the top surfaces** on.
3. Slice, and look at the preview: the last sheets follow the shape. The preview says why when they do not.
4. **Make the first prints beside the emergency stop.**

The path is planned to keep the nozzle away from what is higher, then the finished path is checked again with the cone of the nozzle. If they would meet, the whole plate stays flat.

## Settings

<!-- settings -->
| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="curved_tops"></a>**Follow the slope of the top surfaces**<br>`curved_tops` | Not for every printer: enter the clearance of your nozzle in the printer settings first. The nozzle goes down between things already printed: stay beside the first prints. | turned off |  |
| <a id="curved_sheets"></a>**Curved sheets**<br>`curved_sheets` | How many sheets follow the surface. They count among the top layers; two flat ones at least hold them. | 2 | 1 – 8 |
| <a id="curved_slope"></a>**Steepest slope followed**<br>`curved_slope` | Never more than the angle of the nozzle. Above about 25°, the steps are already narrower than a line: little to gain, and the flat end of the nozzle scrapes the lines above it. | 20 ° | 1 – 60 |
| <a id="curved_speed"></a>**Speed on the slopes**<br>`curved_speed` | Lowered further where Z would go faster than the vertical travel speed. | 30 mm/s | 1 – 500 |
| <a id="nozzle_angle"></a>**Free angle around the nozzle**<br>`nozzle_angle` | Angle between the bed and a ruler that touches the tip of the nozzle and the first thing above it: heating block, silicone sock, fan duct. The smallest one, all around. 0 = not measured, curved surfaces stay in steps. | 0 ° | 0 – 80 |
| <a id="nozzle_reach"></a>**Free height around the nozzle**<br>`nozzle_reach` | Height between the tip of the nozzle and the lowest wide part of the head: fan duct, bed probe, carriage. 0 = not measured. | 0 mm | 0 – 200 |
| <a id="nozzle_flat"></a>**Flat end of the nozzle**<br>`nozzle_flat` | Diameter of the flat ring around the hole, to measure on your nozzle: it decides how close to a wall and how steep the curved sheets may go. | 1 mm | 0.1 – 20 |
| <a id="z_acceleration"></a>**Acceleration of Z**<br>`z_acceleration` | Limit of the vertical axis in the firmware: max_z_accel in Klipper, M201 Z in Marlin. Used on the curved surfaces, where Z moves with the line. | 100 mm/s² | 1 – 50000 |
<!-- /settings -->

## Limits

- Many print heads have too little room: a slender nozzle that stands out is needed.
- The check cannot know about a crooked nozzle, a warped part or a wrong measure.
- Not with several filaments.

## See also

<!-- see: drawn_layers safety settings-levels -->
[Layer height drawn by hand](drawn_layers.md) · [Safety](safety.md) · [Where a setting applies](settings-levels.md)
