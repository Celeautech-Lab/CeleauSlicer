<!-- words: hauteur Z précise couches arrondi -->
[Documentation](index.md) › Qualité d'impression

# Hauteur exacte

Une pièce de 10,1 mm sort à 10,1 mm, pas 10,0 ni 10,2 : les quatre dernières couches se partagent l'écart. Pour l'objet le plus haut du plateau. Dans les réglages des couches.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

*Un plugin : éteint tant que vous ne l'allumez pas dans la page Plugins.*

## Comment faire

Onglet **Qualité**, groupe **Couches** : allumez **Hauteur exacte de la pièce**. Les quatre dernières couches deviennent un peu plus fines ou plus épaisses, de 12 % au plus, pour qu'une pièce de 10,1 mm sorte à 10,1 mm.

## Réglages

<!-- settings -->
| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="exact_height"></a>**Hauteur exacte de la pièce**<br>`exact_height` | Les quatre dernières couches deviennent un peu plus fines ou plus épaisses, 12 % au plus. Quand tous les objets ont les mêmes couches, c'est le plus haut qui décide. Avec un seul filament. Aussi pour un seul objet. | éteint |  |
<!-- /settings -->

## Limites

- Quand tous les objets ont les mêmes couches, le plus haut décide. Avec un seul filament.
- Cela ne corrige ni une première couche écrasée, ni un axe Z faux.

## Voir aussi

<!-- see: drawn_layers shrinkage -->
[Hauteur de couche dessinée à la main](drawn_layers.md) · [Retrait de la matière](shrinkage.md)
