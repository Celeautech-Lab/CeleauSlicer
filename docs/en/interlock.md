<!-- words: interlocking two materials TPU PLA beams -->
[Documentation](index.md) › Strength, supports and adhesion

# Interlocking of two materials

Two materials that do not stick to each other hold by their shape: around their border, bars of one cross bars of the other, inside the part. In the settings of the filaments, with several filaments.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

*A plugin: off until you turn it on in the Plugins page.*

## How to use it

With several filaments, in the settings of the filaments: turn **Interlock the materials** on. Around the border, bars of one material cross bars of the other, inside the part. Nothing shows outside.

## Settings

<!-- settings -->
| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="interlock"></a>**Interlock the materials**<br>`interlock` | For two filaments that do not weld together, TPU and PLA for example. Nothing is visible: the walls, the top and the bottom stay as they are, so a part thinner than its walls gets none. Every layer near the border then needs both filaments. For one object too. | turned off |  |
| <a id="interlock_width"></a>**Width of the bars**<br>`interlock_width` | Their height as well. Two lines at least. For one object too. | 0.8 mm | 0.2 – 50 |
| <a id="interlock_depth"></a>**Depth on each side of the border**<br>`interlock_depth` | Twice the width at least, so that the bars cross. For one object too. | 1.6 mm | 0.2 – 100 |
<!-- /settings -->

## Limits

- A part thinner than its walls gets none.
- Every layer near the border needs both filaments: more changes, more purge.

## See also

<!-- see: filaments mix_filaments -->
[Several filaments in one part](filaments.md) · [Layers of two colors in turn](mix_filaments.md)
