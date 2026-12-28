<!-- words: draft shield ABS ASA warping enclosure -->
[Documentation](index.md) › Strength, supports and adhesion

# Draft shield

The skirt goes up with the parts and keeps the warm air around them: less warping and fewer cracks with ABS or ASA on an open printer. Support tab.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

*A plugin: off until you turn it on in the Plugins page.*

## How to use it

Tab **Support**, group **Adhesion**: turn **Draft shield** on. The skirt goes up with the parts and keeps the warm air around them.

## Settings

<!-- settings -->
| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="draft_shield"></a>**Draft shield**<br>`draft_shield` | One line, at the distance of the skirt. With one filament, and not with objects printed one after the other. | turned off |  |
| <a id="draft_shield_height"></a>**Height of the shield**<br>`draft_shield_height` | 0 = as high as the parts. | 0 mm | 0 – 5000 |
<!-- /settings -->

## Limits

- It does not replace an enclosure for large parts.
- With one filament, and not with objects printed one after the other.

## See also

<!-- see: brim_ears raft -->
[Brim at the corners only](brim_ears.md) · [Raft](raft.md)
