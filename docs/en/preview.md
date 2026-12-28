<!-- words: layers toolpath speed flow time pause insert gcode -->
[Documentation](index.md) › Prepare a plate

# Preview

What the printer will really do, layer by layer.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

![Preview](../../media/preview.png)

- **Color by:** line type, speed, volumetric flow, layer time, fan, line width, layer height, filament.
- **Two sliders:** the layers on the right, the moves inside the layer at the bottom. Arrows and `Page up`, `Page down` go through the layers.
- **Pause here:** a pause, a filament change or your own G-code before a layer, or inside it.
- **Below:** height, contact with the bed, release temperature, cost, then what may fail, with its height.

## What to look at

1. The first layer: is everything on the bed?
2. Lines that start in the air.
3. Travels over what is already high.
4. The layer time of thin tips: under a few seconds, the plastic has no time to cool.

## Limits

- The time is calculated with the speeds and accelerations of your profile. The firmware may do otherwise: [Real print times](true_times.md) corrects it from your own prints.
- It does not show what the start and end G-code of your printer do.
