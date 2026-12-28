<!-- words: couture biseautée cachée raccord -->
[Documentation](index.md) › Qualité d'impression

# Couture en biseau

Sur les parois rondes et lisses, la ligne commence en montant depuis rien et finit en s'amincissant sur son propre début : plus de trait vertical au toucher. Les angles vifs gardent la couture habituelle, mieux cachée là. Dans les réglages de couture.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

*Toujours présent.*

## Comment faire

Onglet **Qualité**, groupe **Couture** : allumez **Couture en biseau sur les parois lisses**. La paroi externe commence en montant de rien et finit en s'amincissant sur son propre début.

Réglez d'abord le débit et l'avance de pression : sans eux, la pente se voit plus que la couture qu'elle remplace.

## Réglages

<!-- settings -->
| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="scarf_seam"></a>**Couture en biseau sur les parois lisses**<br>`scarf_seam` | Demande un pressure advance et un débit bien réglés : sinon la pente se voit plus que la couture qu'elle remplace. Aussi pour un seul objet. | éteint |  |
| <a id="scarf_length"></a>**Longueur du biseau**<br>`scarf_length` | Plus long : une pente plus douce, moins visible. Aussi pour un seul objet. | 12 mm | 2 – 100 |
| <a id="scarf_angle"></a>**Angle vif à partir de**<br>`scarf_angle` | Au-dessus de cet angle à la couture, la couture habituelle est gardée. Aussi pour un seul objet. | 35 ° | 5 – 180 |
<!-- /settings -->

## Limites

- Les angles vifs gardent la couture habituelle, mieux cachée là.

## Voir aussi

<!-- see: small_walls benches -->
[Petits contours plus lents](small_walls.md) · [Bancs d'essai](benches.md)
