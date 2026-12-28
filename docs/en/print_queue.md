<!-- words: queue farm schedule several printers night -->
[Documentation](index.md) › Production in series

# Print queue

Files that start one after the other, on one or several printers, now or from a given time. Nothing starts before you confirm that the bed is empty, except on a printer that empties it by itself.

> **Not tested on a real printer.** Only tried with simulated printers.

*A plugin: off until you turn it on in the Plugins page.*

## How to use it

1. Connect the printers on the **Printer** page.
2. Open the **Queue** page, add the files in order, choose the printers and, if you wish, a start time.
3. After each print, confirm that the bed is empty. A printer declared as emptying its bed by itself goes on alone, and only after a print that went to its end.

## Limits

- The queue only runs while the application is open and the computer awake. It is stopped at every start.
- It starts prints while nobody is there: see [Safety](safety.md).

## See also

<!-- see: bed_check push_off print_log connect -->
[Empty bed check](bed_check.md) · [Ejection by the print head](push_off.md) · [Print log](print_log.md) · [Connect a printer](connect.md)
