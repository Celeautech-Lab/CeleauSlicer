<!-- words: lightning infill hollow light save plastic -->
[Documentation](index.md) › Strength, supports and adhesion

# Infill only under the ceilings

Branches grow from the walls, only where a top face needs something under it; the rest stays hollow. For decorative parts and prototypes: it adds almost no strength. In the infill settings.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

*Always there.*

## How to use it

Tab **Strength**, group **Infill**: turn **Only under the ceilings** on. Branches grow from the walls where a top face needs something under it; the rest stays hollow. The density then sets the distance between the branches.

## Settings

<!-- settings -->
| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="tree_infill"></a>**Only under the ceilings**<br>`tree_infill` | The density then sets the distance between the branches under a top face. The part is almost hollow: do not use it for a part that carries a load. For one object too. | turned off |  |
| <a id="tree_infill_angle"></a>**Slope of the branches**<br>`tree_infill_angle` | How far each layer may hang out over the one below. Higher saves more, lower is safer. For one object too. | 40 ° | 5 – 60 |
<!-- /settings -->

## Limits

- It adds almost no strength: for decoration and prototypes, not for a part that carries a load.

## See also

<!-- see: dense_skin thick_infill what_if -->
[Denser infill near the surfaces](dense_skin.md) · [Infill every few layers](thick_infill.md) · [Save time and material](what_if.md)
