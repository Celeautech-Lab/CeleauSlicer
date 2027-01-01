<!-- words: scale weight load cell hx711 pellets hopper purge bin celeauguard mass ejected part check -->
[Documentation](index.md) › Production in series

# Scales

As many scales as you want on a Klipper printer: ejected parts, pellets, purge waste, spool or anything else, each with its description, its warning and error limits, its curve. A series goes on only when the part is on the scale. Needs CeleauGuard on the printer. Adds the Scales page.

> **Not tested on a real printer.** Only tried with simulated printers.

*A plugin: off until you turn it on in the Plugins page.*

## What you need

- A Klipper printer with one `[load_cell name]` section in `printer.cfg` for each scale: a load cell and its amplifier (HX711 for example).
- **CeleauGuard**, a service that runs on the printer. **It is not published yet.** Without it, this page shows nothing.

## How to use it

1. Type the key shown by the installer of CeleauGuard.
2. **Add a scale:** name, description, sensor, and what it is for.
3. **Calibrate…** with a known mass. Klipper restarts at the end.
4. **Tare** with the empty bin or hopper, the fans turning as during a print. The trembling measured then sets what the scale can tell.
5. **Try…** with a real part. Until then, the scale can neither pause a print nor let a series go on.

## What each use adds

| Use | What it does |
| --- | --- |
| Ejected parts | compares the mass of each part with its G-code, counts the good ones, and stops the series when a part is missing, too light or too heavy |
| Pellets | parts left before the hopper is empty, warning before a series that is too long, alert when it no longer goes down although the screw turns |
| Purge waste | grams and price lost for each part, alert when the bin is full |
| Spool, something else | limits and curve |

## Limits of mass

Two warnings and two errors, low and high. An empty box means no limit. Each one must last a given time before anything is said, and can show, notify or pause the print. After a pause, you may go on: the same alarm does not stop the print again until it has gone back to normal.

## A series that waits for the scale

1. On the **Transition** page, after the ejection, insert the block **Wait for the part on the scale**.
2. After each part the print pauses. It goes on when the mass is right.
3. Otherwise it stays paused. Go and look, then choose **Weigh again** or **The bed is empty, go on**.

With **The camera must agree too**, the [empty bed check](bed_check.md) must also see an empty bed. This application must then stay open.

## Limits

- The mass says nothing of warping, of the surface nor of the dimensions.
- A small piece left on the bed, lighter than the tolerance, is not seen: add the camera.
- A part close to the trembling of the scale is not judged: the printer stays paused.
- The mass expected is the one of the slicer: the density of the filament must be right.
- It is not a safety device.

## See also

<!-- see: weigh_parts bed_check transition klipper_control feed -->
[Weigh the parts](weigh_parts.md) · [Empty bed check](bed_check.md) · [Transition](transition.md) · [Klipper control](klipper_control.md) · [Other filament diameters and pellet heads](feed.md)
