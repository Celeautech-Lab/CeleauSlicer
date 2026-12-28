<!-- words: paint supports seam color modifier negative blocker enforcer -->
[Documentation](index.md) › Prepare a plate

# Brush and volumes

Say by hand where the supports, the seam, the colors or another infill go.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

## Brush

Button of the toolbar, or `P`. Choose what you paint, then the size of the brush:

- **Support** and **No support:** force or forbid the supports there;
- **Seam:** where the start of each wall goes;
- **Color:** one of the filaments of the series, with the brush, on a whole face, or on a height band;
- **Erase.**

## Volumes

A cube, a cylinder or a sphere that is **not printed**, and changes what it crosses:

| Volume | What it does |
| --- | --- |
| **Negative volume** | takes matter away |
| **Support blocker**, **Support enforcer** | no support there, or always |
| **Infill zone** | another infill density |
| **Settings zone** | almost any setting: see [Settings zone](settings_zone.md) |

## Limits

- The paint follows the part, but not a new mesh: cutting or simplifying removes it.
