<!-- words: stacking tower batch flat parts -->
[Documentation](index.md) › Production in series

# Stacked copies

Prints flat parts on top of each other, with one empty layer between them, to be pulled apart afterwards: a whole batch without ejection. The underside is rougher than on the bed. Menu More.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

*A plugin: off until you turn it on in the Plugins page.*

## How to use it

1. Keep a flat part on the plate, then open **More** → **Stack copies…**.
2. Choose the number of copies and of empty layers between them. One layer is the usual start.
3. **Try with two copies first:** whether they come apart depends on the material, the layer height and the fan.

## Limits

- The underside must lie flat on the top of the copy below: a part that would hang is refused, with the share that hangs.
- Turn the adaptive layers off first.
- The underside is rougher than on the bed.

## See also

<!-- see: nest one_by_one -->
[Tight arrangement](nest.md) · [Objects one after the other](one_by_one.md)
