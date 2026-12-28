<!-- words: retrait ABS ASA nylon cote trop petite -->
[Documentation](index.md) › Qualité d'impression

# Retrait de la matière

Imprime la pièce plus grande de ce que la matière perd en refroidissant. Dans les réglages du filament : imprimez une barre de 100 mm, mesurez-la, tapez ce qui manque.

> **Pas testé avec des pièces imprimées.** Le calcul est vérifié par des tests automatiques. Aucune pièce imprimée n'a été mesurée.

*Toujours présent.*

## Comment faire

1. Imprimez une barre de 100 mm, laissez-la refroidir, mesurez-la.
2. Dans les réglages du filament, tapez ce qui manque, en mm.
3. Mesurez aussi la hauteur : elle se rétracte souvent moins que X et Y.

## Réglages

<!-- settings -->
| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="shrink_xy"></a>**Retrait en X et Y**<br>`shrink_xy` | Ce qui manque sur une barre de 100 mm, en mm. La barre doit être longue : une paroi trop épaisse ou un trou trop petit n'est pas du retrait. 0 = non corrigé. | 0 % | -5 – 10 |
| <a id="shrink_z"></a>**Retrait en Z**<br>`shrink_z` | Souvent plus faible qu'en X et Y : mesurez-le aussi. | 0 % | -5 – 10 |
<!-- /settings -->

## Limites

- La barre doit être longue. Une paroi trop épaisse ou un trou trop petit n'est pas du retrait.

## Voir aussi

<!-- see: holes exact_height weigh_parts -->
[Trous à la cote](holes.md) · [Hauteur exacte](exact_height.md) · [Peser les pièces](weigh_parts.md)
