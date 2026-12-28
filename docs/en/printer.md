<!-- words: machine bed size firmware start gcode end gcode import klipper marlin new printer -->
[Documentation](index.md) › Printers

# Describe your printer

No machine is preset. Yours is read in a file made for it, or typed.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

## Read a file made for it (best)

1. Slice anything with the slicer that you already use for this printer: Bambu Studio, OrcaSlicer, Creality Print or PrusaSlicer.
2. Open the G-code, the `.gcode.3mf` or the 3MF project in the window **Your printer**.

The sizes, the nozzle, the retraction and the start, end, layer and filament change G-codes come from *your* file. Their `{if …}` macros work here. If they ask for a value that is not known, the slicing stops and names it.

## Type the values

Name, firmware, extruder, size of the bed, height, nozzle, and what the head takes: filament of 1.75 mm, 2.85 mm or any other diameter, or pellets. **Read the start and end G-code that is proposed** before the first print.

## Firmware

Klipper, Marlin, RepRapFirmware (Duet), Smoothieware, Repetier.

## Special machines

- Deltas and printers whose 0, 0 is in the middle of the bed (FlashForge): [Round beds and other origins](bed_shape.md).
- Nozzles up to 25 mm, other diameters, pellet heads: [Other filament diameters and pellet heads](feed.md).
- Printers that take their parts off: [Ejection settings](settings-ejection.md).

## See also

[Every setting of the printer](settings-printer.md) · [Connect a printer](connect.md)
