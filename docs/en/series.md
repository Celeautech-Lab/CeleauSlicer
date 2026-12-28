<!-- words: series batch cycles quantity number remake cost farm production -->
[Documentation](index.md) › Several prints in a row

# Print in series

A list of plates printed one after the other from a single G-code, with something that takes the parts off in between.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

![The Series page](../../media/series.png)

1. Turn it on: **Settings** → **Production in series**, or when you describe a printer that takes its parts off by itself. Three pages appear: **Series**, **Planning**, **Transition**.
2. **{Prepare}:** each plate is one body of the series, with its own quantity.
3. **{Transition}:** the G-code between the parts. The default one is an example: a series is refused until you complete it. See [Transition](transition.md).
4. **{Series}:** order, quantities, cycles. Plates that changed are sliced again by themselves.
5. **Generate G-code** (`Ctrl+G`), or send the series to one or several printers.

## Functions

- **Print again:** type the parts to make (`37-`, `3, 12, 40-45`): only those are generated, with their original numbers. When the **Printer** page followed the print, the list is proposed after a stop. The printer reads a little ahead of the nozzle: check the last part.
- **Numbers and checks:** a different number on every piece, in relief on a flat top, and a pause every N parts. The number cannot be engraved: every print of a plate shares the same body.
- **Fastest quantity:** for a given quantity, each number of copies that fits is really sliced and compared, transitions included. In the menu of the plates.
- **Cost per piece:** material, machine, electricity, labour, failures, then a selling price. A value that you did not enter is listed as missing, never guessed. No tax is included.
- **Ejection risks:** parts that are tall and narrow, that hold by a brim, carry supports, or touch the bed over a large area. The limits are starting values: set them from your own tests.

## How the plates follow each other

- Every body sets its own modes and temperatures, and starts and ends retracted: any order is valid.
- With the object labels of Klipper, an object cancelled on one part is not cancelled on the next.

## Limits

- **Try a transition cold and without a part first.** The software does not simulate your machine.
- A series that runs alone can break a machine if one part stays on the bed: see [Safety](safety.md).

## See also

[Planning and costs](planning.md) · [The .celeau file](celeau-file.md) · [Print queue](print_queue.md) · [Thinnest part for the belt](belt_peel.md)
