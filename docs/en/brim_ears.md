<!-- words: mouse ears corners warping adhesion -->
[Documentation](index.md) › Strength, supports and adhesion

# Brim at the corners only

A part lifts by its corners: a disc on each of them holds almost as well as a whole brim, and is quicker to clean. Set a brim width, then turn it on (Support tab).

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

*Always there.*

## How to use it

Tab **Support**, group **Adhesion**: give a brim width, then turn **Brim at the corners only** on. Discs hold the sharp corners, where a part lifts first, and there is less to cut afterwards.

## Settings

<!-- settings -->
| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="brim_ears"></a>**Brim at the corners only**<br>`brim_ears` | The brim width is the radius of the discs. A round part has no corner, so no brim. For one object too. | turned off |  |
| <a id="brim_ears_angle"></a>**Corners sharper than**<br>`brim_ears_angle` | Only the corners sharper than this get a disc. For one object too. | 125 ° | 20 – 175 |
<!-- /settings -->

## Limits

- A round part has no corner, so it gets no brim.

## See also

<!-- see: raft draft_shield -->
[Raft](raft.md) · [Draft shield](draft_shield.md)
