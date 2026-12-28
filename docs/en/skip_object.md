<!-- words: exclude object cancel one part klipper -->
[Documentation](index.md) › Production in series

# Drop one object during a print

One object came off the bed? Drop it alone: the others are finished as planned. For Klipper, with [exclude_object] in printer.cfg and the object labels turned on in the printer settings. A button on the Printer page.

> **Not tested on a real printer.** Only tried with simulated printers.

*A plugin: off until you turn it on in the Plugins page.*

## How to use it

1. Add `[exclude_object]` to `printer.cfg`, and turn the object labels on in the printer settings.
2. During the print, press the button of the **Printer** page and choose the object that came off.

The others are finished as planned. In a series, the object comes back at the next part.

## Limits

- Klipper only.

## See also

<!-- see: bed_check resume_print -->
[Empty bed check](bed_check.md) · [Resume a failed print](resume_print.md)
