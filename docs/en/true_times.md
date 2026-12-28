<!-- words: estimate duration wrong correction time -->
[Documentation](index.md) › Production in series

# Real print times

Compares each finished print with its estimate, then corrects the durations of this printer: preview, planning, expected end. Prints with a pause are left out.

> **Not tested on a real printer.** Only tried with simulated printers.

*Always there.*

## How to use it

Nothing to do: each print followed to its end on the **Printer** page is compared with its estimate. The median of the last ones corrects the durations of this printer profile, in the preview, the planning and the expected end.

**Settings** → **Real print times** shows the correction, turns it off, or forgets it.

## Limits

- Prints with a pause are left out.
- One odd print does not move the correction.

## See also

<!-- see: planning print_log what_if -->
[Planning and costs](planning.md) · [Print log](print_log.md) · [Save time and material](what_if.md)
