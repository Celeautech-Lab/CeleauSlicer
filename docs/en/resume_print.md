<!-- words: power failure run out continue height -->
[Documentation](index.md) › Production in series

# Resume a failed print

From the height already printed, measured with a caliper: makes a G-code that goes on in place, or a plate with only the missing top, to glue. Menu More.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

*Always there.*

## How to use it

1. Measure with a caliper the height really printed.
2. Open **More** → **Resume a failed print…** and type it.
3. Choose **only the missing top**, to print on its own then to glue (proposed first), or **go on in place**.

## Limits

- Going on in place moves the nozzle over a part that is already there. Read the G-code, and stay beside the machine.
- In place: only if the motors were never released nor the printer restarted since, and if the part still holds firmly.
- The seam between both halves is a weak point.

## See also

<!-- see: one_by_one skip_object safety -->
[Objects one after the other](one_by_one.md) · [Drop one object during a print](skip_object.md) · [Safety](safety.md)
