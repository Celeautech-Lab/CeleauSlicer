<!-- words: pont sans support portée -->
[Documentation](index.md) › Solidité, supports et adhérence

# Pas de support sous les ponts

Laisse sans support les portées tenues aux deux bouts, jusqu'à une longueur choisie. Ce qui ne tient que d'un côté reste supporté. Dans les réglages des supports.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

*Toujours présent.*

## Comment faire

Onglet **Support** : allumez **Laisser les ponts sans support**, et donnez la plus longue portée que votre imprimante réussit. Ce qui ne tient que d'un côté est toujours supporté.

## Réglages

<!-- settings -->
| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="support_skip_bridges"></a>**Laisser les ponts sans support**<br>`support_skip_bridges` | Moins de support à enlever, mais le dessous d'un pont s'affaisse un peu : essayez avec une pièce de test. Aussi pour un seul objet. | éteint |  |
| <a id="support_bridge_max"></a>**Plus long pont sans support**<br>`support_bridge_max` | Trouvez la vôtre avec le banc des ponts. Aussi pour un seul objet. | 15 mm | 0 – 200 |
<!-- /settings -->

## Limites

- Le dessous d'un pont s'affaisse un peu : trouvez votre plus longue portée avec le [banc d'essai](benches.md) des ponts.

## Voir aussi

<!-- see: arc_overhangs overhang_steps print_check -->
[Surplombs en arcs, sans support](arc_overhangs.md) · [Ralentissement progressif des surplombs](overhang_steps.md) · [Contrôle avant impression](print_check.md)
