<!-- words: raft bed not flat adhesion -->
[Documentation](index.md) › Strength, supports and adhesion

# Raft

Prints a few wide layers under the parts and their supports, that come off afterwards: for a bed that is not flat, a small foot, or a material that lifts. Costs time and material, and the underside is less smooth. In the adhesion settings.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

*Always there.*

## How to use it

Tab **Support**, group **Adhesion**: give a number of **Raft layers**. 3 suits most cases. For a bed that is not flat, a small foot, or a material that lifts.

## Settings

<!-- settings -->
| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="raft_layers"></a>**Raft layers**<br>`raft_layers` | 0 = no raft. The last one is closed, the others are open. 3 suits most cases. | 0 | 0 – 20 |
| <a id="raft_expansion"></a>**Raft around the part**<br>`raft_expansion` | How far the raft goes beyond the part. Larger: holds better, costs more. | 3 mm | 0 – 50 |
| <a id="raft_gap"></a>**Gap above the raft**<br>`raft_gap` | Empty space left between the raft and the part. Larger: comes off more easily, with a rougher underside. | 0.2 mm | 0 – 5 |
<!-- /settings -->

## Limits

- It costs time and material, and the underside of the part is less smooth.
- If the raft does not come off, raise the gap above it.

## See also

<!-- see: brim_ears draft_shield -->
[Brim at the corners only](brim_ears.md) · [Draft shield](draft_shield.md)
