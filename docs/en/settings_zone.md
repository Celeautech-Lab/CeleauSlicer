<!-- words: modifier mesh volume local settings -->
[Documentation](index.md) › Strength, supports and adhesion

# Settings zone

A cube, cylinder or sphere that gives other settings to the part it crosses: more walls around a screw, a slower corner. The zone gets walls of its own all around it. Menu Volume, then its settings.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

*Always there.*

![More walls and a denser infill in a cylinder only](../../media/settings-zone.png)

## How to use it

1. Select a part, press the volume button of the toolbar, and choose a settings zone: cube, cylinder or sphere.
2. Place it and size it over the part: it is not printed.
3. With the zone selected, change its settings in the **Object** tab: more walls around a screw, a slower corner.

The zone gets walls of its own all around it.

## Limits

- Only the settings that make sense inside a part can change there.

## See also

<!-- see: height_ranges brush dense_skin -->
[Settings by height](height_ranges.md) · [Brush and volumes](brush.md) · [Denser infill near the surfaces](dense_skin.md)
