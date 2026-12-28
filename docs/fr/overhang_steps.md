<!-- words: surplomb vitesse ventilateur progressif -->
[Documentation](index.md) › Qualité d'impression

# Ralentissement progressif des surplombs

Vitesse et ventilation suivent la part de la ligne qui dépasse, par quarts, entre celles de la paroi et celles d'un surplomb. Sans cette option, une ligne ne ralentit que lorsque son milieu est dans le vide. Dans les réglages des parois.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

*Toujours présent.*

## Comment faire

Onglet **Solidité**, groupe **Parois** : allumez **Surplombs : ralentissement progressif**. La vitesse et le ventilateur suivent alors la part de la ligne qui pend, par quarts, entre ceux de la paroi et ceux d'un surplomb.

## Réglages

<!-- settings -->
| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="overhang_gradual"></a>**Surplombs : ralentissement progressif**<br>`overhang_gradual` | Un quart de la ligne dans le vide : un tiers du chemin vers la vitesse et la ventilation des surplombs. La moitié : deux tiers. Plus : tout le chemin. Aussi pour un seul objet. | éteint |  |
<!-- /settings -->

## Limites

- Les deux extrêmes sont les vitesses et le ventilateur que vous avez réglés pour les parois et pour les surplombs : réglez-les d'abord.

## Voir aussi

<!-- see: bare_bridges arc_overhangs small_walls -->
[Pas de support sous les ponts](bare_bridges.md) · [Surplombs en arcs, sans support](arc_overhangs.md) · [Petits contours plus lents](small_walls.md)
