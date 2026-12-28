<!-- words: island floating overhang warning tall -->
[Documentation](index.md) › Quality of the print

# Check before printing

After the slicing, lists what often fails with its height: an island that starts in the air, a large overhang without support, a tall part on a small base. A click shows the layer.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

*Always there.*

## How to use it

After the slicing, the preview lists what often fails, with its height. Click a line to see the layer.

It looks for islands that start in the air, large overhangs without support, and tall parts on a small base.

## Settings

<!-- settings -->
| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="print_check"></a>**Look for what may fail**<br>`print_check` | Shown in the preview. Changes nothing in the G-code. | turned on |  |
<!-- /settings -->

## Limits

- An empty list does not promise a good print: it only knows these three causes.
- It changes nothing in the G-code.

## See also

<!-- see: preview bare_bridges raft -->
[Preview](preview.md) · [No support under the bridges](bare_bridges.md) · [Raft](raft.md)
